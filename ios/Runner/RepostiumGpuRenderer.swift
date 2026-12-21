import Foundation
import UIKit
import AVFoundation
import CoreImage
import Metal
import Photos

final class RepostiumClipInstruction: NSObject, AVVideoCompositionInstructionProtocol {
    var timeRange: CMTimeRange
    var enablePostProcessing: Bool { false }
    var containsTweening: Bool { false }
    var requiredSourceTrackIDs: [NSValue]?
    var passthroughTrackID: CMPersistentTrackID { kCMPersistentTrackID_Invalid }

    let trackID: CMPersistentTrackID
    let preferredTransform: CGAffineTransform
    let fitMode: String
    let videoZoom: Double
    let panX: Double
    let panY: Double
    let bgBlur: Double

    init(
        timeRange: CMTimeRange,
        trackID: CMPersistentTrackID,
        preferredTransform: CGAffineTransform,
        fitMode: String = "fill",
        videoZoom: Double = 1.0,
        panX: Double = 0.0,
        panY: Double = 0.0,
        bgBlur: Double = 65.0
    ) {
        self.timeRange = timeRange
        self.trackID = trackID
        self.preferredTransform = preferredTransform
        self.fitMode = fitMode
        self.videoZoom = videoZoom
        self.panX = panX
        self.panY = panY
        self.bgBlur = bgBlur
        self.requiredSourceTrackIDs = [NSNumber(value: trackID)]
        super.init()
    }
}

struct ScheduledCardCI {
    let startSec: Double
    let endSec: Double
    let image: CIImage
}

struct ScheduledOverlayCI {
    let startSec: Double
    let endSec: Double
    let image: CIImage
    let x: Double
    let y: Double
    let scale: Double
    let opacity: Double
    let rotation: Double
    let cropLeft: Double
    let cropTop: Double
    let cropRight: Double
    let cropBottom: Double
}

struct CompositorConfig {
    let schedule: [ScheduledCardCI]
    let overlays: [ScheduledOverlayCI]
    let totalDurSec: Double
    let boxX: Double
    let boxY: Double
    let boxScale: Double
}

private enum RepostiumCompositorStore {
    static let lock = NSLock()
    static var current: CompositorConfig?
}

final class RepostiumMetalCompositor: NSObject, AVVideoCompositing {

    private static let outW: CGFloat = 1080
    private static let outH: CGFloat = 1920
    private static let outRect = CGRect(x: 0, y: 0, width: outW, height: outH)

    private static let sharedCIContext: CIContext = {
        if let mtl = MTLCreateSystemDefaultDevice() {
            return CIContext(mtlDevice: mtl, options: [.cacheIntermediates: true])
        }
        return CIContext(options: [.useSoftwareRenderer: false])
    }()

    private static let colorSpace = CGColorSpaceCreateDeviceRGB()

    private static let vignetteOverlay: CIImage = {
        let topGrad = CIFilter(name: "CILinearGradient", parameters: [
            "inputPoint0": CIVector(x: 0, y: outH),
            "inputColor0": CIColor(red: 0.70, green: 0.70, blue: 0.70, alpha: 1),
            "inputPoint1": CIVector(x: 0, y: outH * (1.0 - 0.14)),
            "inputColor1": CIColor(red: 1, green: 1, blue: 1, alpha: 1)
        ])?.outputImage?.cropped(to: outRect)

        let botGrad = CIFilter(name: "CILinearGradient", parameters: [
            "inputPoint0": CIVector(x: 0, y: 0),
            "inputColor0": CIColor(red: 0.65, green: 0.65, blue: 0.65, alpha: 1),
            "inputPoint1": CIVector(x: 0, y: outH * 0.28),
            "inputColor1": CIColor(red: 1, green: 1, blue: 1, alpha: 1)
        ])?.outputImage?.cropped(to: outRect)

        if let t = topGrad, let b = botGrad,
           let mult = CIFilter(name: "CIMultiplyCompositing", parameters: [
               kCIInputImageKey: t,
               kCIInputBackgroundImageKey: b
           ])?.outputImage?.cropped(to: outRect) {
            return mult
        }
        return CIImage(color: .white).cropped(to: outRect)
    }()

    var sourcePixelBufferAttributes: [String: Any]? {
        [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA]
    }

    var requiredPixelBufferAttributesForRenderContext: [String: Any] {
        [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA]
    }

    func renderContextChanged(_ newRenderContext: AVVideoCompositionRenderContext) {}

    func cancelAllPendingVideoCompositionRequests() {}

    func startRequest(_ request: AVAsynchronousVideoCompositionRequest) {
        guard let instr = request.videoCompositionInstruction as? RepostiumClipInstruction,
              let srcBuf = request.sourceFrame(byTrackID: instr.trackID),
              let dstBuf = request.renderContext.newPixelBuffer() else {
            request.finish(with: NSError(domain: "RepostiumMetalCompositor", code: -1))
            return
        }

        let rawImg = CIImage(cvPixelBuffer: srcBuf)
        var frame = renderCanvasFrame(rawImg, instr: instr)

        // Contrast 1.06 + subtle brightness lift + top/bottom dark vignette on Metal GPU
        if let graded = CIFilter(name: "CIColorControls", parameters: [
            kCIInputImageKey: frame,
            kCIInputContrastKey: 1.06,
            kCIInputBrightnessKey: 0.011
        ])?.outputImage?.cropped(to: Self.outRect) {
            frame = graded
        }
        if let vig = CIFilter(name: "CIMultiplyCompositing", parameters: [
            kCIInputImageKey: Self.vignetteOverlay,
            kCIInputBackgroundImageKey: frame
        ])?.outputImage?.cropped(to: Self.outRect) {
            frame = vig
        }

        RepostiumCompositorStore.lock.lock()
        let cfg = RepostiumCompositorStore.current
        RepostiumCompositorStore.lock.unlock()

        if let cfg = cfg {
            let t = CMTimeGetSeconds(request.compositionTime)
            // Composite timed O1 PiP overlays beneath the news banner
            for ov in cfg.overlays where t >= ov.startSec && t <= ov.endSec {
                var img = ov.image
                let fullExt = img.extent
                let cl = CGFloat(max(0.0, min(0.85, ov.cropLeft)))
                let ct = CGFloat(max(0.0, min(0.85, ov.cropTop)))
                let cr = CGFloat(max(cl + 0.15, min(1.0, ov.cropRight)))
                let cb = CGFloat(max(ct + 0.15, min(1.0, ov.cropBottom)))
                if cl > 0.005 || ct > 0.005 || cr < 0.995 || cb < 0.995 {
                    let cropRect = CGRect(
                        x: fullExt.minX + fullExt.width * cl,
                        y: fullExt.minY + fullExt.height * (1.0 - cb),
                        width: fullExt.width * (cr - cl),
                        height: fullExt.height * (cb - ct)
                    )
                    img = img.cropped(to: cropRect)
                }

                let op = CGFloat(max(0.05, min(1.0, ov.opacity)))
                if op < 0.999, let faded = CIFilter(name: "CIColorMatrix", parameters: [
                    kCIInputImageKey: img,
                    "inputAVector": CIVector(x: 0, y: 0, z: 0, w: op)
                ])?.outputImage {
                    img = faded
                }
                let ext = img.extent
                guard ext.width > 1, ext.height > 1 else { continue }
                let targetW = Self.outW * CGFloat(max(0.10, min(0.95, ov.scale)))
                let sc = targetW / ext.width
                let cx = Self.outW * CGFloat(max(0.05, min(0.95, ov.x)))
                let cy = Self.outH * CGFloat(1.0 - max(0.05, min(0.95, ov.y)))
                let angleRad = -CGFloat(ov.rotation) * .pi / 180.0
                let tx = CGAffineTransform(translationX: -ext.midX, y: -ext.midY)
                    .scaledBy(x: sc, y: sc)
                    .rotated(by: angleRad)
                    .translatedBy(x: cx, y: cy)
                // Note: CoreImage applies concat order left-to-right; translate-to-origin -> scale -> rotate -> translate-to-dest
                // Using explicit concatenation so translation is in final pixel space:
                let tCenter = CGAffineTransform(translationX: -ext.midX, y: -ext.midY)
                let tScale = CGAffineTransform(scaleX: sc, y: sc)
                let tRot = CGAffineTransform(rotationAngle: angleRad)
                let tDest = CGAffineTransform(translationX: cx, y: cy)
                let finalTx = tCenter.concatenating(tScale).concatenating(tRot).concatenating(tDest)
                _ = tx
                frame = img.transformed(by: finalTx).composited(over: frame).cropped(to: Self.outRect)
            }
        }

        if let cfg = cfg, !cfg.schedule.isEmpty {
            let t = CMTimeGetSeconds(request.compositionTime)
            let cardImg = cfg.schedule.first(where: { t >= $0.startSec && t < $0.endSec })?.image
                ?? cfg.schedule.last!.image

            let fadeIn = 0.25
            let fadeOut = 0.50
            var alpha: CGFloat = 1.0
            if t < fadeIn {
                alpha = CGFloat(max(0.0, min(1.0, t / fadeIn)))
            } else if cfg.totalDurSec > fadeOut && t > (cfg.totalDurSec - fadeOut) {
                alpha = CGFloat(max(0.0, min(1.0, (cfg.totalDurSec - t) / fadeOut)))
            }

            var overlay = cardImg
            if alpha < 0.999 {
                if let faded = CIFilter(name: "CIColorMatrix", parameters: [
                    kCIInputImageKey: overlay,
                    "inputAVector": CIVector(x: 0, y: 0, z: 0, w: alpha)
                ])?.outputImage {
                    overlay = faded
                }
            }

            let ext = overlay.extent
            let isFullFrame = ext.height > 1000
            let scale = isFullFrame ? CGFloat(1.0) : CGFloat(max(0.60, min(1.15, cfg.boxScale)))
            let cx = isFullFrame ? (Self.outW * 0.5) : (Self.outW * CGFloat(0.5 + max(-0.35, min(0.35, cfg.boxX))))
            let cy = isFullFrame ? (Self.outH * 0.5) : (Self.outH * CGFloat(1.0 - max(0.10, min(0.90, cfg.boxY))))

            let tx = CGAffineTransform(translationX: -ext.midX, y: -ext.midY)
                .scaledBy(x: scale, y: scale)
                .translatedBy(x: cx / scale, y: cy / scale)
            let placed = overlay.transformed(by: tx)
            frame = placed.composited(over: frame).cropped(to: Self.outRect)
        }

        Self.sharedCIContext.render(frame, to: dstBuf, bounds: Self.outRect, colorSpace: Self.colorSpace)
        request.finish(withComposedVideoFrame: dstBuf)
    }

    private func renderCanvasFrame(_ raw: CIImage, instr: RepostiumClipInstruction) -> CIImage {
        let ext = raw.extent
        let w = ext.width
        let h = ext.height
        guard w > 1, h > 1 else {
            return raw.cropped(to: Self.outRect)
        }

        // Convert bottom-up CIImage -> QuickTime top-down -> apply rotation-only preferredTransform -> convert back to CIImage
        let normOrigin = CGAffineTransform(translationX: -ext.minX, y: -ext.minY)
        let toTopDown = CGAffineTransform(a: 1, b: 0, c: 0, d: -1, tx: 0, ty: h)
        let rotOnly = CGAffineTransform(
            a: instr.preferredTransform.a, b: instr.preferredTransform.b,
            c: instr.preferredTransform.c, d: instr.preferredTransform.d,
            tx: 0, ty: 0
        )
        let rotRect = CGRect(x: 0, y: 0, width: w, height: h).applying(rotOnly)
        let shiftRot = CGAffineTransform(translationX: -rotRect.minX, y: -rotRect.minY)
        let outW = max(1, rotRect.width)
        let outH = max(1, rotRect.height)
        let fromTopDown = CGAffineTransform(a: 1, b: 0, c: 0, d: -1, tx: 0, ty: outH)

        let fullOrient = normOrigin
            .concatenating(toTopDown)
            .concatenating(rotOnly)
            .concatenating(shiftRot)
            .concatenating(fromTopDown)

        let oriented = raw.transformed(by: fullOrient)
        let isFit = instr.fitMode.trimmingCharacters(in: .whitespacesAndNewlines).lowercased() == "fit"
        let zoom = CGFloat(max(0.35, min(3.0, instr.videoZoom)))
        let px = CGFloat(max(-0.55, min(0.55, instr.panX)))
        let py = CGFloat(max(-0.55, min(0.55, instr.panY)))
        let blurPct = max(0.0, min(100.0, instr.bgBlur))

        let coverScale = max(Self.outW / outW, Self.outH / outH)
        let containScale = min(Self.outW / outW, Self.outH / outH)
        let baseScale = isFit ? containScale : coverScale
        let fgScale = baseScale * zoom

        // Fast path when fill mode is zoomed >= 1.0 and centered
        if !isFit && zoom >= 0.999 && abs(px) < 0.0005 && abs(py) < 0.0005 {
            let scaledW = outW * fgScale
            let scaledH = outH * fgScale
            let cropTx = CGAffineTransform(scaleX: fgScale, y: fgScale)
                .translatedBy(x: ((Self.outW - scaledW) / 2.0) / fgScale, y: ((Self.outH - scaledH) / 2.0) / fgScale)
            return oriented.transformed(by: cropTx).cropped(to: Self.outRect)
        }

        // Background layer (blurred cover or solid black)
        var bg: CIImage = CIImage(color: .black).cropped(to: Self.outRect)
        if blurPct > 0.5 {
            let bgScaledW = outW * coverScale
            let bgScaledH = outH * coverScale
            let bgTx = CGAffineTransform(scaleX: coverScale, y: coverScale)
                .translatedBy(x: ((Self.outW - bgScaledW) / 2.0) / coverScale, y: ((Self.outH - bgScaledH) / 2.0) / coverScale)
            let cover = oriented.transformed(by: bgTx).cropped(to: Self.outRect)
            let radius = CGFloat(blurPct * 0.45)
            if let blurred = cover.clampedToExtent().applyingGaussianBlur(sigma: radius)
                .cropped(to: Self.outRect)
                .applyingFilter("CIColorMatrix", parameters: [
                    "inputRVector": CIVector(x: 0.85, y: 0, z: 0, w: 0),
                    "inputGVector": CIVector(x: 0, y: 0.85, z: 0, w: 0),
                    "inputBVector": CIVector(x: 0, y: 0, z: 0.85, w: 0),
                    "inputAVector": CIVector(x: 0, y: 0, z: 0, w: 1)
                ]) as CIImage? {
                bg = blurred
            }
        }

        let cx = Self.outW * (0.5 + px)
        let cy = Self.outH * (0.5 - py)
        let fgTx = CGAffineTransform(translationX: -outW / 2.0, y: -outH / 2.0)
            .scaledBy(x: fgScale, y: fgScale)
            .translatedBy(x: cx / fgScale, y: cy / fgScale)
        let fg = oriented.transformed(by: fgTx)
        return fg.composited(over: bg).cropped(to: Self.outRect)
    }
}

final class RepostiumGpuRenderer {

    private let cardRenderer = RepostiumCardRenderer()
    private var activeExport: AVAssetExportSession?
    private var progressTimer: Timer?
    private var isCancelled = false

    func cancelCurrent() {
        DispatchQueue.main.async {
            self.isCancelled = true
            self.progressTimer?.invalidate()
            self.progressTimer = nil
            self.activeExport?.cancelExport()
            self.activeExport = nil
        }
    }

    func startRender(
        req: RenderRequest,
        onLog: @escaping (String) -> Void,
        onProgress: @escaping (Int) -> Void,
        onSuccess: @escaping (_ outURL: URL, _ savedToPhotos: Bool, _ durationSec: Double) -> Void,
        onError: @escaping (String) -> Void,
        onCanceled: @escaping () -> Void
    ) {
        if req.clips.isEmpty {
            onError("Tambahkan minimal 1 klip video/foto terlebih dahulu.")
            return
        }
        if req.cards.isEmpty {
            onError("Tambahkan minimal 1 kartu teks berita.")
            return
        }
        isCancelled = false

        DispatchQueue.global(qos: .userInitiated).async {
            do {
                try self.runRenderPipeline(
                    req: req,
                    onLog: onLog,
                    onProgress: onProgress,
                    onSuccess: onSuccess,
                    onError: onError,
                    onCanceled: onCanceled
                )
            } catch {
                DispatchQueue.main.async {
                    onError(error.localizedDescription)
                }
            }
        }
    }

    private func runRenderPipeline(
        req: RenderRequest,
        onLog: @escaping (String) -> Void,
        onProgress: @escaping (Int) -> Void,
        onSuccess: @escaping (_ outURL: URL, _ savedToPhotos: Bool, _ durationSec: Double) -> Void,
        onError: @escaping (String) -> Void,
        onCanceled: @escaping () -> Void
    ) throws {
        var plan = req.clips.map {
            ClipItem(
                name: $0.name, path: $0.path, isImage: $0.isImage,
                t0: max(0, $0.t0), t1: max(0.3, $0.t1), dur: max(0.5, $0.dur), muteAudio: $0.muteAudio,
                fitMode: $0.fitMode, videoZoom: $0.videoZoom, panX: $0.panX, panY: $0.panY, bgBlur: $0.bgBlur
            )
        }
        var totalDurSec = plan.reduce(0.0) { $0 + $1.dur }
        if !req.allowOver60 && totalDurSec > 59.8 {
            let scale = 59.5 / totalDurSec
            plan = plan.map { c in
                let nd = max(0.5, c.dur * scale)
                return ClipItem(
                    name: c.name, path: c.path, isImage: c.isImage,
                    t0: c.t0, t1: c.t0 + nd, dur: nd, muteAudio: c.muteAudio,
                    fitMode: c.fitMode, videoZoom: c.videoZoom, panX: c.panX, panY: c.panY, bgBlur: c.bgBlur
                )
            }
            totalDurSec = plan.reduce(0.0) { $0 + $1.dur }
        }

        let log: (String) -> Void = { msg in DispatchQueue.main.async { onLog(msg) } }
        let prog: (Int) -> Void = { p in DispatchQueue.main.async { onProgress(p) } }

        log("=== Repostium GPU Render (iOS Metal + VideoToolbox H.264): \(req.slug) ===")
        log(String(format: "Target: %.2fs%@ | Klip: %d | Kartu: %d | Posisi Box: Y=%d%% Skala=%d%%",
                   totalDurSec, req.allowOver60 ? " (bebas >60s)" : "", plan.count, req.cards.count, Int(req.boxY * 100), Int(req.boxScale * 100)))
        log("[1/3] Menyusun timeline AVComposition & Metal GPU compositor...")

        let comp = AVMutableComposition()
        guard let videoCompTrack = comp.addMutableTrack(withMediaType: .video, preferredTrackID: kCMPersistentTrackID_Invalid) else {
            throw NSError(domain: "RepostiumGPU", code: -10, userInfo: [NSLocalizedDescriptionKey: "Gagal membuat track video komposisi."])
        }
        let audioOrigTrack = comp.addMutableTrack(withMediaType: .audio, preferredTrackID: kCMPersistentTrackID_Invalid)

        let tmpWork = FileManager.default.temporaryDirectory.appendingPathComponent("repostium_tmp", isDirectory: true)
        try? FileManager.default.removeItem(at: tmpWork)
        try FileManager.default.createDirectory(at: tmpWork, withIntermediateDirectories: true)

        var instructions: [RepostiumClipInstruction] = []
        var cursor = CMTime.zero
        var hasOriginalAudio = false

        for (idx, clip) in plan.enumerated() {
            if isCancelled {
                DispatchQueue.main.async { onCanceled() }
                return
            }
            let clipAsset: AVAsset
            if clip.isImage {
                let movURL = tmpWork.appendingPathComponent("photo_\(idx).mov")
                try convertPhotoToVideo(imageURL: URL(fileURLWithPath: clip.path), duration: max(0.5, clip.dur), outURL: movURL)
                clipAsset = AVURLAsset(url: movURL)
            } else {
                clipAsset = AVURLAsset(url: URL(fileURLWithPath: clip.path))
            }

            guard let srcVTrack = clipAsset.tracks(withMediaType: .video).first else {
                continue
            }
            let assetDur = CMTimeGetSeconds(clipAsset.duration)
            if !assetDur.isFinite || assetDur <= 0.1 {
                continue
            }
            let startSec = clip.isImage ? 0.0 : min(max(0.0, clip.t0), max(0.0, assetDur - 0.25))
            let maxAvail = max(0.20, assetDur - startSec)
            let reqDur = clip.isImage ? min(clip.dur, maxAvail) : min(max(0.25, clip.dur), maxAvail)
            let segRange = CMTimeRange(
                start: CMTime(seconds: startSec, preferredTimescale: 600),
                duration: CMTime(seconds: reqDur, preferredTimescale: 600)
            )
            try videoCompTrack.insertTimeRange(segRange, of: srcVTrack, at: cursor)

            if !clip.isImage && !clip.muteAudio, let srcATrack = clipAsset.tracks(withMediaType: .audio).first {
                let aTrackDur = CMTimeGetSeconds(srcATrack.timeRange.duration)
                if aTrackDur.isFinite && aTrackDur > startSec + 0.05 {
                    let aDur = min(reqDur, max(0.05, aTrackDur - startSec))
                    let aRange = CMTimeRange(
                        start: CMTime(seconds: startSec, preferredTimescale: 600),
                        duration: CMTime(seconds: aDur, preferredTimescale: 600)
                    )
                    if (try? audioOrigTrack?.insertTimeRange(aRange, of: srcATrack, at: cursor)) != nil {
                        hasOriginalAudio = true
                    }
                }
            }

            let outSegRange = CMTimeRange(start: cursor, duration: segRange.duration)
            instructions.append(
                RepostiumClipInstruction(
                    timeRange: outSegRange,
                    trackID: videoCompTrack.trackID,
                    preferredTransform: srcVTrack.preferredTransform,
                    fitMode: clip.fitMode,
                    videoZoom: clip.videoZoom,
                    panX: clip.panX,
                    panY: clip.panY,
                    bgBlur: clip.bgBlur
                )
            )
            cursor = CMTimeAdd(cursor, segRange.duration)
        }

        if instructions.isEmpty {
            throw NSError(domain: "RepostiumGPU", code: -11, userInfo: [NSLocalizedDescriptionKey: "Tidak ada track video/foto yang valid untuk dirender."])
        }

        let actualTimelineSec = max(0.5, CMTimeGetSeconds(cursor))
        log(String(format: "[2/3] Menyiapkan overlay banner (mode: %@, durasi aktual %.2fs)...", req.banner.mode, actualTimelineSec))

        let schedule = buildCardSchedule(cards: req.cards, sourceLabel: req.source, totalDurSec: actualTimelineSec, banner: req.banner)
        let overlayCIs: [ScheduledOverlayCI] = req.overlays.compactMap { ov in
            let b64: String = {
                if let comma = ov.dataUrl.firstIndex(of: ",") {
                    return String(ov.dataUrl[ov.dataUrl.index(after: comma)...])
                }
                return ov.dataUrl
            }()
            guard let data = Data(base64Encoded: b64, options: .ignoreUnknownCharacters),
                  let uiImg = UIImage(data: data),
                  let cgImg = uiImg.cgImage else { return nil }
            return ScheduledOverlayCI(
                startSec: max(0.0, ov.start),
                endSec: max(ov.start + 0.1, ov.end),
                image: CIImage(cgImage: cgImg),
                x: ov.x,
                y: ov.y,
                scale: ov.scale,
                opacity: ov.opacity,
                rotation: ov.rotation,
                cropLeft: ov.cropLeft,
                cropTop: ov.cropTop,
                cropRight: ov.cropRight,
                cropBottom: ov.cropBottom
            )
        }
        RepostiumCompositorStore.lock.lock()
        RepostiumCompositorStore.current = CompositorConfig(
            schedule: schedule,
            overlays: overlayCIs,
            totalDurSec: actualTimelineSec,
            boxX: req.boxX,
            boxY: req.boxY,
            boxScale: req.boxScale
        )
        RepostiumCompositorStore.lock.unlock()

        let videoComp = AVMutableVideoComposition()
        videoComp.renderSize = CGSize(width: 1080, height: 1920)
        videoComp.frameDuration = CMTime(value: 1, timescale: 30)
        videoComp.customVideoCompositorClass = RepostiumMetalCompositor.self
        videoComp.instructions = instructions

        // Optional BGM (mood asset or custom user audio file)
        var audioParams: [AVMutableAudioMixInputParameters] = []
        if hasOriginalAudio, let aOrig = audioOrigTrack {
            let pOrig = AVMutableAudioMixInputParameters(track: aOrig)
            pOrig.setVolume(1.0, at: .zero)
            audioParams.append(pOrig)
        }

        let mood = req.bgmMood.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        let bgmURL: URL? = {
            if mood == "custom" && !req.bgmPath.isEmpty {
                return URL(fileURLWithPath: req.bgmPath)
            }
            if !mood.isEmpty && mood != "none" && mood != "custom" {
                return Bundle.main.url(forResource: "repostium_\(mood)", withExtension: "m4a", subdirectory: "sounds")
                    ?? Bundle.main.url(forResource: "repostium_\(mood)", withExtension: "m4a")
                    ?? RepostiumNativePlugin.findFlutterAsset("sounds/repostium_\(mood).m4a")
            }
            return nil
        }()

        if let bURL = bgmURL, req.bgmVolume > 0.005 {
            let bgmAsset = AVURLAsset(url: bURL)
            if let bgmSrcAudio = bgmAsset.tracks(withMediaType: .audio).first,
               let bgmCompTrack = comp.addMutableTrack(withMediaType: .audio, preferredTrackID: kCMPersistentTrackID_Invalid) {
                let bgmAssetDur = max(0.25, CMTimeGetSeconds(bgmAsset.duration))
                var bgmCursor = CMTime.zero
                while CMTimeGetSeconds(bgmCursor) < actualTimelineSec - 0.02 {
                    let rem = actualTimelineSec - CMTimeGetSeconds(bgmCursor)
                    let chunk = min(bgmAssetDur, rem)
                    let r = CMTimeRange(start: .zero, duration: CMTime(seconds: chunk, preferredTimescale: 600))
                    try? bgmCompTrack.insertTimeRange(r, of: bgmSrcAudio, at: bgmCursor)
                    bgmCursor = CMTimeAdd(bgmCursor, r.duration)
                }
                let vol = min(1.0, max(0.02, req.bgmVolume))
                let pBgm = AVMutableAudioMixInputParameters(track: bgmCompTrack)
                let fadeIn = min(0.30, actualTimelineSec * 0.25)
                let fadeOut = min(0.80, actualTimelineSec * 0.35)
                pBgm.setVolumeRamp(fromStartVolume: 0.0, toEndVolume: vol, timeRange: CMTimeRange(start: .zero, duration: CMTime(seconds: fadeIn, preferredTimescale: 600)))
                let fadeOutStart = max(fadeIn, actualTimelineSec - fadeOut)
                pBgm.setVolumeRamp(fromStartVolume: vol, toEndVolume: 0.0, timeRange: CMTimeRange(start: CMTime(seconds: fadeOutStart, preferredTimescale: 600), duration: CMTime(seconds: fadeOut, preferredTimescale: 600)))
                audioParams.append(pBgm)
                log("Backsound aktif: \(mood == "custom" ? "Audio Custom" : mood) (\(Int(vol * 100))%)")
            } else {
                log("Peringatan: file backsound tidak memiliki track audio yang didukung iOS, lanjut tanpa BGM.")
            }
        }

        if !hasOriginalAudio && audioParams.isEmpty, let ao = audioOrigTrack {
            comp.removeTrack(ao)
        }

        let rendersDir = FileManager.default.temporaryDirectory.appendingPathComponent("repostium_renders", isDirectory: true)
        try? FileManager.default.removeItem(at: rendersDir)
        try FileManager.default.createDirectory(at: rendersDir, withIntermediateDirectories: true)

        let safeSlug = req.slug.replacingOccurrences(of: #"[^a-zA-Z0-9_-]"#, with: "_", options: .regularExpression)
        let outName = "repostium_\(safeSlug.isEmpty ? "berita_repostium" : safeSlug)_final.mp4"
        let outURL = rendersDir.appendingPathComponent(outName)

        guard let export = AVAssetExportSession(asset: comp, presetName: AVAssetExportPresetHighestQuality) else {
            throw NSError(domain: "RepostiumGPU", code: -12, userInfo: [NSLocalizedDescriptionKey: "Gagal menginisialisasi AVAssetExportSession."])
        }
        export.outputURL = outURL
        export.outputFileType = .mp4
        export.shouldOptimizeForNetworkUse = true
        export.videoComposition = videoComp
        if !audioParams.isEmpty {
            let mix = AVMutableAudioMix()
            mix.inputParameters = audioParams
            export.audioMix = mix
        }

        log("[3/3] Merender H.264 Hardware VideoToolbox (1080x1920)...")

        DispatchQueue.main.async {
            self.activeExport = export
            self.progressTimer?.invalidate()
            self.progressTimer = Timer.scheduledTimer(withTimeInterval: 0.2, repeats: true) { _ in
                guard let ex = self.activeExport else { return }
                prog(min(99, max(0, Int(ex.progress * 100))))
            }
        }

        export.exportAsynchronously {
            DispatchQueue.main.async {
                self.progressTimer?.invalidate()
                self.progressTimer = nil
                self.activeExport = nil
            }
            try? FileManager.default.removeItem(at: tmpWork)

            switch export.status {
            case .completed:
                let finalDur = CMTimeGetSeconds(AVURLAsset(url: outURL).duration)
                let durVal = finalDur.isFinite && finalDur > 0 ? finalDur : actualTimelineSec
                self.saveToPhotos(videoURL: outURL) { saved in
                    DispatchQueue.main.async {
                        onProgress(100)
                        onLog(String(format: "SELESAI GPU Render (%.2fs) -> %@", durVal, saved ? "Foto iPhone" : outName))
                        onSuccess(outURL, saved, durVal)
                    }
                }
            case .cancelled:
                try? FileManager.default.removeItem(at: outURL)
                DispatchQueue.main.async { onCanceled() }
            default:
                let msg = export.error?.localizedDescription ?? "Unknown export error"
                try? FileManager.default.removeItem(at: outURL)
                DispatchQueue.main.async { onError("GPU Export gagal: \(msg)") }
            }
        }
    }

    private func buildCardSchedule(cards: [CardItem], sourceLabel: String, totalDurSec: Double, banner: BannerStyle) -> [ScheduledCardCI] {
        if cards.count == 1 {
            let img = cardRenderer.renderCardStripCI(text: cards[0].text, sourceLabel: sourceLabel, banner: banner)
            return [ScheduledCardCI(startSec: 0, endSec: totalDurSec + 2.0, image: img)]
        }

        let safeTotal = max(0.5, totalDurSec)
        let allRawSum = max(0.5, cards.reduce(0.0) { $0 + max(0.5, $1.dur) })
        let c1Raw = max(0.5, cards[0].dur)
        let c1Dur = min(
            max(0.2, safeTotal - 0.2),
            safeTotal > (c1Raw + 1.0) ? c1Raw : min(c1Raw, max(0.3, safeTotal * (c1Raw / allRawSum)))
        )
        var result: [ScheduledCardCI] = []
        result.append(ScheduledCardCI(startSec: 0, endSec: c1Dur, image: cardRenderer.renderCardStripCI(text: cards[0].text, sourceLabel: sourceLabel, banner: banner)))

        let rest = Array(cards.dropFirst())
        let remSec = max(0.2, safeTotal - c1Dur)
        let restRawSum = max(0.001, rest.reduce(0.0) { $0 + max(0.5, $1.dur) })
        let scale = remSec / restRawSum

        var cur = c1Dur
        for (idx, card) in rest.enumerated() {
            let seg = max(0.1, max(0.5, card.dur) * scale)
            let end = (idx == rest.count - 1) ? max(cur + 0.1, safeTotal + 2.0) : (cur + seg)
            result.append(ScheduledCardCI(startSec: cur, endSec: end, image: cardRenderer.renderCardStripCI(text: card.text, sourceLabel: sourceLabel, banner: banner)))
            cur = end
        }
        return result
    }

    private func convertPhotoToVideo(imageURL: URL, duration: Double, outURL: URL) throws {
        guard let rawImg = UIImage(contentsOfFile: imageURL.path) else {
            throw NSError(domain: "RepostiumGPU", code: -20, userInfo: [NSLocalizedDescriptionKey: "Gagal memuat foto: \(imageURL.lastPathComponent)"])
        }
        let size = CGSize(width: 1080, height: 1920)
        let format = UIGraphicsImageRendererFormat()
        format.scale = 1.0
        format.opaque = true
        let fitted = UIGraphicsImageRenderer(size: size, format: format).image { ctx in
            UIColor.black.setFill()
            ctx.fill(CGRect(origin: .zero, size: size))
            let iw = max(1, rawImg.size.width)
            let ih = max(1, rawImg.size.height)
            let scale = max(size.width / iw, size.height / ih)
            let dw = iw * scale
            let dh = ih * scale
            rawImg.draw(in: CGRect(x: (size.width - dw) / 2, y: (size.height - dh) / 2, width: dw, height: dh))
        }

        let writer = try AVAssetWriter(outputURL: outURL, fileType: .mov)
        let settings: [String: Any] = [
            AVVideoCodecKey: AVVideoCodecType.h264,
            AVVideoWidthKey: 1080,
            AVVideoHeightKey: 1920
        ]
        let input = AVAssetWriterInput(mediaType: .video, outputSettings: settings)
        let adaptor = AVAssetWriterInputPixelBufferAdaptor(
            assetWriterInput: input,
            sourcePixelBufferAttributes: [
                kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32ARGB,
                kCVPixelBufferWidthKey as String: 1080,
                kCVPixelBufferHeightKey as String: 1920
            ]
        )
        writer.add(input)
        writer.startWriting()
        writer.startSession(atSourceTime: .zero)

        let pb = try makePixelBuffer(from: fitted)
        let steps = max(2, Int(ceil(duration)))
        for s in 0..<steps {
            while !input.isReadyForMoreMediaData { Thread.sleep(forTimeInterval: 0.01) }
            let t = min(duration - 0.03, Double(s))
            adaptor.append(pb, withPresentationTime: CMTime(seconds: max(0, t), preferredTimescale: 600))
        }
        while !input.isReadyForMoreMediaData { Thread.sleep(forTimeInterval: 0.01) }
        adaptor.append(pb, withPresentationTime: CMTime(seconds: max(0.1, duration), preferredTimescale: 600))
        input.markAsFinished()

        let sem = DispatchSemaphore(value: 0)
        writer.finishWriting { sem.signal() }
        sem.wait()
        if writer.status == .failed {
            throw writer.error ?? NSError(domain: "RepostiumGPU", code: -21, userInfo: [NSLocalizedDescriptionKey: "Gagal mengonversi foto ke video."])
        }
    }

    private func makePixelBuffer(from image: UIImage) throws -> CVPixelBuffer {
        var pixelBuffer: CVPixelBuffer?
        let attrs: [String: Any] = [
            kCVPixelBufferCGImageCompatibilityKey as String: true,
            kCVPixelBufferCGBitmapContextCompatibilityKey as String: true
        ]
        let status = CVPixelBufferCreate(
            kCFAllocatorDefault, 1080, 1920, kCVPixelFormatType_32ARGB, attrs as CFDictionary, &pixelBuffer
        )
        guard status == kCVReturnSuccess, let pb = pixelBuffer, let cg = image.cgImage else {
            throw NSError(domain: "RepostiumGPU", code: -22, userInfo: [NSLocalizedDescriptionKey: "Gagal membuat CVPixelBuffer."])
        }
        CVPixelBufferLockBaseAddress(pb, [])
        defer { CVPixelBufferUnlockBaseAddress(pb, []) }
        if let ctx = CGContext(
            data: CVPixelBufferGetBaseAddress(pb),
            width: 1080,
            height: 1920,
            bitsPerComponent: 8,
            bytesPerRow: CVPixelBufferGetBytesPerRow(pb),
            space: CGColorSpaceCreateDeviceRGB(),
            bitmapInfo: CGImageAlphaInfo.noneSkipFirst.rawValue
        ) {
            ctx.draw(cg, in: CGRect(x: 0, y: 0, width: 1080, height: 1920))
        }
        return pb
    }

    private func saveToPhotos(videoURL: URL, completion: @escaping (Bool) -> Void) {
        let saveBlock: () -> Void = {
            PHPhotoLibrary.shared().performChanges({
                PHAssetChangeRequest.creationRequestForAssetFromVideo(atFileURL: videoURL)
            }) { success, _ in
                completion(success)
            }
        }
        if #available(iOS 14, *) {
            PHPhotoLibrary.requestAuthorization(for: .addOnly) { status in
                if status == .authorized || status == .limited {
                    saveBlock()
                } else {
                    completion(false)
                }
            }
        } else {
            PHPhotoLibrary.requestAuthorization { status in
                if status == .authorized {
                    saveBlock()
                } else {
                    completion(false)
                }
            }
        }
    }
}
