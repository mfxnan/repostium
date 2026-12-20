import UIKit
import WebKit
import PhotosUI
import AVFoundation
import AVKit
import UniformTypeIdentifiers

final class RepostiumMediaSchemeHandler: NSObject, WKURLSchemeHandler {
    private let lock = NSLock()
    private var stoppedTasks = Set<ObjectIdentifier>()

    func webView(_ webView: WKWebView, start urlSchemeTask: WKURLSchemeTask) {
        let taskID = ObjectIdentifier(urlSchemeTask)
        guard let reqURL = urlSchemeTask.request.url,
              let comps = URLComponents(url: reqURL, resolvingAgainstBaseURL: false),
              let rawPath = comps.queryItems?.first(where: { $0.name == "path" })?.value,
              FileManager.default.fileExists(atPath: rawPath),
              let attrs = try? FileManager.default.attributesOfItem(atPath: rawPath),
              let totalSize = (attrs[.size] as? NSNumber)?.uint64Value,
              totalSize > 0,
              let handle = FileHandle(forReadingAtPath: rawPath) else {
            urlSchemeTask.didFailWithError(NSError(domain: "RepostiumMedia", code: 404, userInfo: nil))
            return
        }

        let ext = (rawPath as NSString).pathExtension.lowercased()
        let mime: String = {
            switch ext {
            case "mov": return "video/quicktime"
            case "m4v": return "video/x-m4v"
            case "webm": return "video/webm"
            case "png": return "image/png"
            case "jpg", "jpeg": return "image/jpeg"
            case "webp": return "image/webp"
            default: return "video/mp4"
            }
        }()

        let rangeHeader = urlSchemeTask.request.value(forHTTPHeaderField: "Range")
        var start: UInt64 = 0
        var end: UInt64 = totalSize - 1
        var isRange = false
        if let rh = rangeHeader, rh.hasPrefix("bytes=") {
            let spec = rh.dropFirst(6).split(separator: ",").first.map(String.init) ?? ""
            let parts = spec.split(separator: "-", maxSplits: 1, omittingEmptySubsequences: false)
            if parts.count == 2 {
                if let s = UInt64(parts[0]) { start = min(s, totalSize - 1) }
                if !parts[1].isEmpty, let e = UInt64(parts[1]) { end = min(max(start, e), totalSize - 1) }
                else { end = min(totalSize - 1, start + 2 * 1024 * 1024 - 1) }
                isRange = true
            }
        }
        let length = (end - start) + 1
        var headers: [String: String] = [
            "Content-Type": mime,
            "Accept-Ranges": "bytes",
            "Content-Length": "\(length)",
            "Cache-Control": "no-store"
        ]
        if isRange {
            headers["Content-Range"] = "bytes \(start)-\(end)/\(totalSize)"
        }
        let statusCode = isRange ? 206 : 200
        guard let resp = HTTPURLResponse(url: reqURL, statusCode: statusCode, httpVersion: "HTTP/1.1", headerFields: headers) else {
            try? handle.close()
            urlSchemeTask.didFailWithError(NSError(domain: "RepostiumMedia", code: 500, userInfo: nil))
            return
        }

        DispatchQueue.global(qos: .userInitiated).async {
            defer { try? handle.close() }
            try? handle.seek(toOffset: start)
            let data = handle.readData(ofLength: Int(min(length, UInt64(Int.max))))
            DispatchQueue.main.async {
                self.lock.lock()
                let wasStopped = self.stoppedTasks.remove(taskID) != nil
                self.lock.unlock()
                if wasStopped { return }
                urlSchemeTask.didReceive(resp)
                urlSchemeTask.didReceive(data)
                urlSchemeTask.didFinish()
            }
        }
    }

    func webView(_ webView: WKWebView, stop urlSchemeTask: WKURLSchemeTask) {
        lock.lock()
        stoppedTasks.insert(ObjectIdentifier(urlSchemeTask))
        lock.unlock()
    }
}

final class ViewController: UIViewController,
    WKScriptMessageHandler,
    WKUIDelegate,
    PHPickerViewControllerDelegate,
    UIDocumentPickerDelegate,
    AVAudioPlayerDelegate {

    private var webView: WKWebView!
    private let mediaSchemeHandler = RepostiumMediaSchemeHandler()
    private let gpuRenderer = RepostiumGpuRenderer()
    private var lastRenderedURL: URL?
    private var audioPlayer: AVAudioPlayer?
    private var audioPlayingPath: String?
    private var docPickerMode: String = "media"
    private var phPickerMode: String = "media"

    private lazy var pickedMediaDir: URL = {
        let dir = FileManager.default.temporaryDirectory.appendingPathComponent("repostium_picked", isDirectory: true)
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir
    }()

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = UIColor(red: 11/255, green: 13/255, blue: 18/255, alpha: 1)

        let cfg = WKWebViewConfiguration()
        cfg.allowsInlineMediaPlayback = true
        cfg.mediaTypesRequiringUserActionForPlayback = []
        cfg.setURLSchemeHandler(mediaSchemeHandler, forURLScheme: "repostium-media")
        cfg.userContentController.add(self, name: "repostium")

        webView = WKWebView(frame: .zero, configuration: cfg)
        webView.translatesAutoresizingMaskIntoConstraints = false
        webView.isOpaque = false
        webView.backgroundColor = UIColor(red: 11/255, green: 13/255, blue: 18/255, alpha: 1)
        webView.scrollView.contentInsetAdjustmentBehavior = .automatic
        webView.uiDelegate = self
        view.addSubview(webView)

        NSLayoutConstraint.activate([
            webView.topAnchor.constraint(equalTo: view.safeAreaLayoutGuide.topAnchor),
            webView.bottomAnchor.constraint(equalTo: view.bottomAnchor),
            webView.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            webView.trailingAnchor.constraint(equalTo: view.trailingAnchor)
        ])

        if let htmlURL = Bundle.main.url(forResource: "studio", withExtension: "html"),
           let resDir = Bundle.main.resourceURL {
            webView.loadFileURL(htmlURL, allowingReadAccessTo: resDir)
        }
    }

    // MARK: - WKUIDelegate (alert & confirm)
    func webView(
        _ webView: WKWebView,
        runJavaScriptAlertPanelWithMessage message: String,
        initiatedByFrame frame: WKFrameInfo,
        completionHandler: @escaping () -> Void
    ) {
        let ac = UIAlertController(title: "Repostium Studio", message: message, preferredStyle: .alert)
        ac.addAction(UIAlertAction(title: "OK", style: .default) { _ in completionHandler() })
        present(ac, animated: true)
    }

    func webView(
        _ webView: WKWebView,
        runJavaScriptConfirmPanelWithMessage message: String,
        initiatedByFrame frame: WKFrameInfo,
        completionHandler: @escaping (Bool) -> Void
    ) {
        let ac = UIAlertController(title: "Repostium Studio", message: message, preferredStyle: .alert)
        ac.addAction(UIAlertAction(title: "Batal", style: .cancel) { _ in completionHandler(false) })
        ac.addAction(UIAlertAction(title: "OK", style: .default) { _ in completionHandler(true) })
        present(ac, animated: true)
    }

    // MARK: - WKScriptMessageHandler
    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) {
        guard let body = message.body as? [String: Any],
              let action = body["action"] as? String else { return }

        switch action {
        case "pickGallery":
            phPickerMode = "media"
            var config = PHPickerConfiguration(photoLibrary: .shared())
            config.selectionLimit = 20
            config.filter = .any(of: [.videos, .images])
            let picker = PHPickerViewController(configuration: config)
            picker.delegate = self
            present(picker, animated: true)

        case "pickFiles":
            docPickerMode = "media"
            let types: [UTType] = [.movie, .video, .mpeg4Movie, .quickTimeMovie, .image, .jpeg, .png]
            let dp = UIDocumentPickerViewController(forOpeningContentTypes: types, asCopy: true)
            dp.allowsMultipleSelection = true
            dp.delegate = self
            present(dp, animated: true)

        case "pickAudio":
            docPickerMode = "audio"
            let types: [UTType] = [.audio, .mp3, .wav, .mpeg4Audio, .aiff, .data]
            let dp = UIDocumentPickerViewController(forOpeningContentTypes: types, asCopy: true)
            dp.allowsMultipleSelection = false
            dp.delegate = self
            present(dp, animated: true)

        case "pickBannerImage":
            let kind = (body["kind"] as? String) == "logo" ? "logo" : "template"
            let source = (body["source"] as? String) ?? "files"
            if source == "photos" {
                phPickerMode = "banner_\(kind)"
                var config = PHPickerConfiguration(photoLibrary: .shared())
                config.selectionLimit = 1
                config.filter = .images
                let picker = PHPickerViewController(configuration: config)
                picker.delegate = self
                present(picker, animated: true)
            } else {
                docPickerMode = "banner_\(kind)"
                let types: [UTType] = [.png, .jpeg, .image]
                let dp = UIDocumentPickerViewController(forOpeningContentTypes: types, asCopy: true)
                dp.allowsMultipleSelection = false
                dp.delegate = self
                present(dp, animated: true)
            }

        case "toggleAudioPreview":
            let path = body["path"] as? String ?? ""
            let vol = (body["vol"] as? NSNumber)?.floatValue ?? 0.22
            toggleAudioPreview(path: path, vol: vol)

        case "setAudioPreviewVolume":
            let vol = (body["vol"] as? NSNumber)?.floatValue ?? 0.22
            audioPlayer?.volume = min(1.0, max(0.02, vol))

        case "stopAudioPreview":
            stopAudioPreviewInternal()

        case "requestFramePreview":
            let path = body["path"] as? String ?? ""
            let timeSec = (body["timeSec"] as? NSNumber)?.doubleValue ?? 0.0
            let isImage = body["isImage"] as? Bool ?? false
            generateFramePreview(path: path, timeSec: timeSec, isImage: isImage)

        case "startGpuRender":
            stopAudioPreviewInternal()
            if let payload = body["payload"] as? [String: Any] {
                startRenderFromJS(payload)
            }

        case "cancelRender":
            gpuRenderer.cancelCurrent()

        case "readClipboard":
            let txt = UIPasteboard.general.string ?? ""
            callJS("window.onNativeClipboardText", rawString: txt)

        case "openLastVideo":
            guard let url = lastRenderedURL, FileManager.default.fileExists(atPath: url.path) else { return }
            let playerVC = AVPlayerViewController()
            playerVC.player = AVPlayer(url: url)
            present(playerVC, animated: true) {
                playerVC.player?.play()
            }

        case "shareLastVideo":
            guard let url = lastRenderedURL, FileManager.default.fileExists(atPath: url.path) else { return }
            let ac = UIActivityViewController(activityItems: [url], applicationActivities: nil)
            if let pop = ac.popoverPresentationController {
                pop.sourceView = view
                pop.sourceRect = CGRect(x: view.bounds.midX, y: view.bounds.midY, width: 1, height: 1)
            }
            present(ac, animated: true)

        default:
            break
        }
    }

    private func handlePickedBannerImageURL(_ srcURL: URL, kind: String) {
        DispatchQueue.global(qos: .userInitiated).async {
            guard let localURL = self.copyToPickedDir(srcURL),
                  let rawImg = UIImage(contentsOfFile: localURL.path) else {
                return
            }
            let maxDim: CGFloat = (kind == "logo") ? 256 : 1080
            let iw = max(1, rawImg.size.width)
            let ih = max(1, rawImg.size.height)
            let scale = min(1.0, maxDim / max(iw, ih))
            let scaledImg: UIImage
            if scale < 0.99 {
                let sz = CGSize(width: max(1, round(iw * scale)), height: max(1, round(ih * scale)))
                let fmt = UIGraphicsImageRendererFormat()
                fmt.scale = 1.0
                fmt.opaque = false
                scaledImg = UIGraphicsImageRenderer(size: sz, format: fmt).image { _ in
                    rawImg.draw(in: CGRect(origin: .zero, size: sz))
                }
            } else {
                scaledImg = rawImg
            }
            let dataUrl: String
            if let pngData = scaledImg.pngData() {
                dataUrl = "data:image/png;base64," + pngData.base64EncodedString()
            } else {
                dataUrl = ""
            }
            let cleanName = localURL.lastPathComponent.replacingOccurrences(of: #"^[A-Za-z0-9]{8}_"#, with: "", options: .regularExpression)
            let obj: [String: Any] = [
                "kind": kind,
                "path": localURL.path,
                "name": cleanName,
                "dataUrl": dataUrl
            ]
            DispatchQueue.main.async {
                self.callJS("window.onNativeBannerImagePicked", obj: obj)
            }
        }
    }

    // MARK: - PHPickerViewControllerDelegate
    func picker(_ picker: PHPickerViewController, didFinishPicking results: [PHPickerResult]) {
        picker.dismiss(animated: true)
        guard !results.isEmpty else { return }

        if phPickerMode.hasPrefix("banner_"), let first = results.first {
            let kind = phPickerMode == "banner_logo" ? "logo" : "template"
            phPickerMode = "media"
            let provider = first.itemProvider
            let typeId = provider.hasItemConformingToTypeIdentifier(UTType.png.identifier) ? UTType.png.identifier : UTType.image.identifier
            provider.loadFileRepresentation(forTypeIdentifier: typeId) { url, _ in
                if let srcURL = url {
                    self.handlePickedBannerImageURL(srcURL, kind: kind)
                }
            }
            return
        }

        let group = DispatchGroup()
        let lock = NSLock()
        var pickedInfos: [[String: Any]] = []

        for res in results {
            let provider = res.itemProvider
            let isMovie = provider.hasItemConformingToTypeIdentifier(UTType.movie.identifier)
            let isImage = !isMovie && provider.hasItemConformingToTypeIdentifier(UTType.image.identifier)
            let typeId = isMovie ? UTType.movie.identifier : (isImage ? UTType.image.identifier : UTType.item.identifier)

            group.enter()
            provider.loadFileRepresentation(forTypeIdentifier: typeId) { url, _ in
                defer { group.leave() }
                guard let srcURL = url else { return }
                let dest = self.copyToPickedDir(srcURL)
                if let destURL = dest, let info = self.probeMedia(url: destURL, forceImage: isImage) {
                    lock.lock()
                    pickedInfos.append(info)
                    lock.unlock()
                }
            }
        }

        group.notify(queue: .main) {
            if !pickedInfos.isEmpty {
                self.callJS("window.onNativeMediaPicked", obj: pickedInfos)
            }
        }
    }

    // MARK: - UIDocumentPickerDelegate
    func documentPicker(_ controller: UIDocumentPickerViewController, didPickDocumentsAt urls: [URL]) {
        guard !urls.isEmpty else { return }

        if docPickerMode.hasPrefix("banner_"), let first = urls.first {
            let kind = docPickerMode == "banner_logo" ? "logo" : "template"
            docPickerMode = "media"
            handlePickedBannerImageURL(first, kind: kind)
            return
        }

        if docPickerMode == "audio" {
            guard let first = urls.first else { return }
            DispatchQueue.global(qos: .userInitiated).async {
                guard let localURL = self.copyToPickedDir(first) else {
                    DispatchQueue.main.async {
                        self.callJS("window.onNativeAudioError", rawString: "Gagal membaca file audio dari Files/iCloud.")
                    }
                    return
                }
                let asset = AVURLAsset(url: localURL)
                let hasAudio = !asset.tracks(withMediaType: .audio).isEmpty
                let durSec = CMTimeGetSeconds(asset.duration)
                if !hasAudio || !durSec.isFinite || durSec <= 0.05 {
                    try? FileManager.default.removeItem(at: localURL)
                    DispatchQueue.main.async {
                        self.callJS("window.onNativeAudioError", rawString: "File '\(first.lastPathComponent)' tidak memiliki stream audio yang didukung iOS (MP3/M4A/AAC/WAV/FLAC/AIFF).")
                    }
                    return
                }
                let info: [String: Any] = [
                    "name": first.lastPathComponent,
                    "path": localURL.path,
                    "dur": round(durSec * 100.0) / 100.0
                ]
                DispatchQueue.main.async {
                    self.callJS("window.onNativeAudioPicked", obj: info)
                }
            }
            return
        }

        DispatchQueue.global(qos: .userInitiated).async {
            var list: [[String: Any]] = []
            for url in urls {
                if let localURL = self.copyToPickedDir(url),
                   let info = self.probeMedia(url: localURL, forceImage: false) {
                    list.append(info)
                }
            }
            DispatchQueue.main.async {
                if !list.isEmpty {
                    self.callJS("window.onNativeMediaPicked", obj: list)
                }
            }
        }
    }

    private func copyToPickedDir(_ srcURL: URL) -> URL? {
        let accessed = srcURL.startAccessingSecurityScopedResource()
        defer { if accessed { srcURL.stopAccessingSecurityScopedResource() } }
        let safeName = "\(UUID().uuidString.prefix(8))_\(srcURL.lastPathComponent)"
        let dstURL = pickedMediaDir.appendingPathComponent(safeName)
        do {
            if FileManager.default.fileExists(atPath: dstURL.path) {
                try FileManager.default.removeItem(at: dstURL)
            }
            try FileManager.default.copyItem(at: srcURL, to: dstURL)
            return dstURL
        } catch {
            return nil
        }
    }

    private func probeMedia(url: URL, forceImage: Bool) -> [String: Any]? {
        let ext = url.pathExtension.lowercased()
        let isImg = forceImage || ["jpg", "jpeg", "png", "webp", "heic", "heif"].contains(ext)
        let attrs = try? FileManager.default.attributesOfItem(atPath: url.path)
        let bytes = (attrs?[.size] as? NSNumber)?.doubleValue ?? 0.0
        let sizeMb = round((bytes / (1024.0 * 1024.0)) * 100.0) / 100.0

        var durSec = 6.0
        if !isImg {
            let asset = AVURLAsset(url: url)
            let d = CMTimeGetSeconds(asset.duration)
            if d.isFinite && d > 0.1 {
                durSec = round(d * 100.0) / 100.0
            }
        }

        let thumbDataUrl = makeThumbnailDataURL(url: url, timeSec: 0.4, isImage: isImg, maxDim: 180)
        return [
            "name": url.lastPathComponent.replacingOccurrences(of: #"^[A-Za-z0-9]{8}_"#, with: "", options: .regularExpression),
            "path": url.path,
            "type": isImg ? "image" : "video",
            "dur": durSec,
            "size_mb": sizeMb,
            "thumb": thumbDataUrl
        ]
    }

    private func generateFramePreview(path: String, timeSec: Double, isImage: Bool) {
        DispatchQueue.global(qos: .userInitiated).async {
            let url = URL(fileURLWithPath: path)
            let dataUrl = self.makeThumbnailDataURL(url: url, timeSec: timeSec, isImage: isImage, maxDim: 480)
            DispatchQueue.main.async {
                self.callJS("window.onNativeFrameReady", rawString: dataUrl)
            }
        }
    }

    private func makeThumbnailDataURL(url: URL, timeSec: Double, isImage: Bool, maxDim: CGFloat) -> String {
        var img: UIImage?
        if isImage {
            img = UIImage(contentsOfFile: url.path)
        } else {
            let asset = AVURLAsset(url: url)
            let gen = AVAssetImageGenerator(asset: asset)
            gen.appliesPreferredTrackTransform = true
            gen.maximumSize = CGSize(width: maxDim, height: maxDim * 1.8)
            let t = CMTime(seconds: max(0.0, timeSec), preferredTimescale: 600)
            if let cg = try? gen.copyCGImage(at: t, actualTime: nil) {
                img = UIImage(cgImage: cg)
            }
        }
        guard let rawImg = img else { return "" }
        let ratio = min(1.0, maxDim / max(rawImg.size.width, rawImg.size.height))
        let targetSize = CGSize(width: max(1, rawImg.size.width * ratio), height: max(1, rawImg.size.height * ratio))
        let fmt = UIGraphicsImageRendererFormat()
        fmt.scale = 1.0
        let scaled = UIGraphicsImageRenderer(size: targetSize, format: fmt).image { _ in
            rawImg.draw(in: CGRect(origin: .zero, size: targetSize))
        }
        guard let jpg = scaled.jpegData(compressionQuality: 0.78) else { return "" }
        return "data:image/jpeg;base64," + jpg.base64EncodedString()
    }

    // MARK: - Audio Preview
    private func toggleAudioPreview(path: String, vol: Float) {
        guard !path.isEmpty else {
            stopAudioPreviewInternal()
            return
        }
        if audioPlayer != nil && audioPlayingPath == path {
            stopAudioPreviewInternal()
            return
        }
        stopAudioPreviewInternal()
        do {
            try AVAudioSession.sharedInstance().setCategory(.playback, mode: .default)
            try AVAudioSession.sharedInstance().setActive(true)
            let player = try AVAudioPlayer(contentsOf: URL(fileURLWithPath: path))
            player.numberOfLoops = -1
            player.volume = min(1.0, max(0.02, vol))
            player.delegate = self
            player.prepareToPlay()
            player.play()
            audioPlayer = player
            audioPlayingPath = path
            callJS("window.onNativeAudioPreviewState", rawLiteral: "true")
        } catch {
            stopAudioPreviewInternal()
        }
    }

    private func stopAudioPreviewInternal() {
        audioPlayer?.stop()
        audioPlayer = nil
        audioPlayingPath = nil
        callJS("window.onNativeAudioPreviewState", rawLiteral: "false")
    }

    // MARK: - Render Dispatch
    private func startRenderFromJS(_ obj: [String: Any]) {
        guard let rawCards = obj["cards"] as? [[String: Any]], !rawCards.isEmpty,
              let rawClips = obj["clips"] as? [[String: Any]], !rawClips.isEmpty else {
            callJS("window.onNativeRenderError", rawString: "Kartu teks atau klip video/foto belum lengkap.")
            return
        }

        let cards: [CardItem] = rawCards.enumerated().map { idx, c in
            CardItem(
                text: (c["text"] as? String) ?? "",
                dur: (c["dur"] as? NSNumber)?.doubleValue ?? 5.0,
                start: 0,
                end: 0,
                isTitle: idx == 0
            )
        }
        let clips: [ClipItem] = rawClips.map { cl in
            ClipItem(
                name: (cl["name"] as? String) ?? "clip",
                path: (cl["path"] as? String) ?? "",
                isImage: (cl["isImage"] as? Bool) ?? false,
                t0: (cl["t0"] as? NSNumber)?.doubleValue ?? 0.0,
                t1: (cl["t1"] as? NSNumber)?.doubleValue ?? 5.0,
                dur: (cl["dur"] as? NSNumber)?.doubleValue ?? 5.0,
                muteAudio: (cl["muteAudio"] as? Bool) ?? false,
                fitMode: (cl["fitMode"] as? String) ?? "fill",
                videoZoom: (cl["videoZoom"] as? NSNumber)?.doubleValue ?? 1.0,
                panX: (cl["panX"] as? NSNumber)?.doubleValue ?? 0.0,
                panY: (cl["panY"] as? NSNumber)?.doubleValue ?? 0.0,
                bgBlur: (cl["bgBlur"] as? NSNumber)?.doubleValue ?? 65.0
            )
        }

        let bObj = obj["banner"] as? [String: Any]
        let bannerStyle = bObj.map { b in
            BannerStyle(
                mode: (b["mode"] as? String) ?? "official",
                shape: (b["shape"] as? String) ?? "classic",
                bgColor: (b["bgColor"] as? String) ?? "#FED815",
                textColor: (b["textColor"] as? String) ?? "#0B0D11",
                accentColor: (b["accentColor"] as? String) ?? "#11141B",
                tabBgColor: (b["tabBgColor"] as? String) ?? "#0E1117",
                tabTextColor: (b["tabTextColor"] as? String) ?? "#FFFFFF",
                opacity: (b["opacity"] as? NSNumber)?.doubleValue ?? 1.0,
                cornerRadius: (b["cornerRadius"] as? NSNumber)?.intValue ?? 24,
                brandText: (b["brandText"] as? String) ?? "@repostium.id",
                showBrand: (b["showBrand"] as? Bool) ?? true,
                showSourceTab: (b["showSourceTab"] as? Bool) ?? true,
                brandLogoPath: (b["brandLogoPath"] as? String) ?? "",
                customTemplatePath: (b["customTemplatePath"] as? String) ?? "",
                textYOffset: (b["textYOffset"] as? NSNumber)?.intValue ?? 0,
                fontFamily: (b["fontFamily"] as? String) ?? "default"
            )
        } ?? .default

        let rawOverlays = (obj["overlays"] as? [[String: Any]]) ?? []
        let overlays: [OverlayItem] = rawOverlays.compactMap { ov in
            let dataUrl = (ov["dataUrl"] as? String) ?? ""
            let st = (ov["start"] as? NSNumber)?.doubleValue ?? 0.0
            let en = (ov["end"] as? NSNumber)?.doubleValue ?? 0.0
            guard !dataUrl.isEmpty, en > st + 0.05 else { return nil }
            return OverlayItem(
                dataUrl: dataUrl,
                start: st,
                end: en,
                x: (ov["x"] as? NSNumber)?.doubleValue ?? 0.5,
                y: (ov["y"] as? NSNumber)?.doubleValue ?? 0.36,
                scale: (ov["scale"] as? NSNumber)?.doubleValue ?? 0.42,
                opacity: (ov["opacity"] as? NSNumber)?.doubleValue ?? 1.0
            )
        }

        let req = RenderRequest(
            slug: (obj["slug"] as? String) ?? "berita_repostium",
            source: (obj["source"] as? String) ?? "sc/",
            bgmMood: (obj["bgmMood"] as? String) ?? "none",
            bgmVolume: (obj["bgmVolume"] as? NSNumber)?.floatValue ?? 0.22,
            bgmPath: (obj["bgmPath"] as? String) ?? "",
            boxX: (obj["boxX"] as? NSNumber)?.doubleValue ?? 0.0,
            boxY: (obj["boxY"] as? NSNumber)?.doubleValue ?? 0.864583,
            boxScale: (obj["boxScale"] as? NSNumber)?.doubleValue ?? 1.0,
            cards: cards,
            clips: clips,
            overlays: overlays,
            youtubeTitle: (obj["youtubeTitle"] as? String) ?? "",
            hashtags: (obj["hashtags"] as? String) ?? "#Repostium #RepostiumMedia",
            pinnedComment: (obj["pinnedComment"] as? String) ?? "",
            allowOver60: (obj["allowOver60"] as? Bool) ?? false,
            banner: bannerStyle
        )

        gpuRenderer.startRender(
            req: req,
            onLog: { msg in self.callJS("window.onNativeRenderLog", rawString: msg) },
            onProgress: { pct in self.callJS("window.onNativeRenderProgress", rawLiteral: "\(pct)") },
            onSuccess: { outURL, savedToPhotos, actualDur in
                self.lastRenderedURL = outURL
                let rawCap = cards.map { $0.text }.joined(separator: "\n\n")
                let socialPost = RepostiumScriptParser.compactSocialPost(caption: rawCap, hashtags: req.hashtags, limit: 500)
                let yt = req.youtubeTitle.isEmpty ? String((cards.first?.text ?? "").prefix(70)) : req.youtubeTitle
                var meta = "JUDUL YT SHORTS:\n\(yt)\n\nCAPTION IG / FB / THREADS (\(socialPost.count)/500):\n\(socialPost)"
                if !req.pinnedComment.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                    meta += "\n\nPINNED COMMENT:\n\(req.pinnedComment)"
                }
                let resObj: [String: Any] = [
                    "filename": outURL.lastPathComponent,
                    "duration": round(actualDur * 100.0) / 100.0,
                    "savedPath": savedToPhotos ? "Foto iPhone / \(outURL.lastPathComponent)" : outURL.lastPathComponent,
                    "socialPost": socialPost,
                    "metaText": meta
                ]
                self.callJS("window.onNativeRenderSuccess", obj: resObj)
            },
            onError: { err in
                self.callJS("window.onNativeRenderError", rawString: err)
            },
            onCanceled: {
                self.callJS("window.onNativeRenderCanceled", rawLiteral: "true")
            }
        )
    }

    // MARK: - JS Helpers
    private func callJS(_ fn: String, obj: Any) {
        guard let data = try? JSONSerialization.data(withJSONObject: obj, options: []),
              let json = String(data: data, encoding: .utf8) else { return }
        DispatchQueue.main.async {
            self.webView.evaluateJavaScript("\(fn)(\(json));", completionHandler: nil)
        }
    }

    private func callJS(_ fn: String, rawString: String) {
        guard let data = try? JSONSerialization.data(withJSONObject: [rawString], options: []),
              let arrJson = String(data: data, encoding: .utf8),
              arrJson.count >= 2 else { return }
        let quoted = String(arrJson.dropFirst().dropLast())
        DispatchQueue.main.async {
            self.webView.evaluateJavaScript("\(fn)(\(quoted));", completionHandler: nil)
        }
    }

    private func callJS(_ fn: String, rawLiteral: String) {
        DispatchQueue.main.async {
            self.webView.evaluateJavaScript("\(fn)(\(rawLiteral));", completionHandler: nil)
        }
    }
}
