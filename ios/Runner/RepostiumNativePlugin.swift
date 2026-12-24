import Flutter
import UIKit
import AVFoundation
import PhotosUI
import UniformTypeIdentifiers

final class RepostiumPlayerHostView: UIView {
    override class var layerClass: AnyClass { AVPlayerLayer.self }
    var playerLayer: AVPlayerLayer { layer as! AVPlayerLayer }
    override init(frame: CGRect) {
        super.init(frame: frame)
        backgroundColor = .clear
        playerLayer.videoGravity = .resizeAspectFill
    }
    required init?(coder: NSCoder) { fatalError("init(coder:) has not been implemented") }
}

final class RepostiumVideoPlatformView: NSObject, FlutterPlatformView {
    private let hostView: RepostiumPlayerHostView
    init(player: AVPlayer) {
        hostView = RepostiumPlayerHostView()
        hostView.playerLayer.player = player
        super.init()
    }
    func view() -> UIView { hostView }
}

final class RepostiumVideoViewFactory: NSObject, FlutterPlatformViewFactory {
    private let player: AVPlayer
    init(player: AVPlayer) {
        self.player = player
        super.init()
    }
    func create(withFrame frame: CGRect, viewIdentifier viewId: Int64, arguments args: Any?) -> FlutterPlatformView {
        RepostiumVideoPlatformView(player: player)
    }
}

final class RepostiumNativePlugin: NSObject, FlutterPlugin, FlutterStreamHandler, PHPickerViewControllerDelegate, UIDocumentPickerDelegate {

    static let shared = RepostiumNativePlugin()

    private let gpuRenderer = RepostiumGpuRenderer()
    private let previewPlayer = AVPlayer()
    private var currentPreviewPath: String = ""
    private var bgmPlayer: AVAudioPlayer?

    private var eventSink: FlutterEventSink?
    private var pendingResult: FlutterResult?
    private var pendingPickerMode: String = "media"
    private var pendingBannerKind: String = "template"
    private var lastRenderedURL: URL?

    static func register(with registrar: FlutterPluginRegistrar) {
        let instance = RepostiumNativePlugin.shared
        let method = FlutterMethodChannel(name: "id.repostium.studio/native", binaryMessenger: registrar.messenger())
        registrar.addMethodCallDelegate(instance, channel: method)

        let events = FlutterEventChannel(name: "id.repostium.studio/events", binaryMessenger: registrar.messenger())
        events.setStreamHandler(instance)

        registrar.register(
            RepostiumVideoViewFactory(player: instance.previewPlayer),
            withId: "repostium/video_preview"
        )
    }

    func onListen(withArguments arguments: Any?, eventSink events: @escaping FlutterEventSink) -> FlutterError? {
        eventSink = events
        return nil
    }

    func onCancel(withArguments arguments: Any?) -> FlutterError? {
        eventSink = nil
        return nil
    }

    private func emitEvent(_ type: String, data: Any?) {
        DispatchQueue.main.async {
            self.eventSink?(["type": type, "data": data ?? NSNull()])
        }
    }

    private func topViewController() -> UIViewController? {
        let scenes = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
        let root = scenes.first(where: { $0.activationState == .foregroundActive })?.windows.first(where: { $0.isKeyWindow })?.rootViewController
            ?? scenes.first?.windows.first?.rootViewController
        var top = root
        while let presented = top?.presentedViewController {
            top = presented
        }
        return top
    }

    func handle(_ call: FlutterMethodCall, result: @escaping FlutterResult) {
        let args = (call.arguments as? [String: Any]) ?? [:]
        switch call.method {
        case "pickMedia":
            pendingResult = result
            pendingPickerMode = "media"
            var cfg = PHPickerConfiguration(photoLibrary: .shared())
            cfg.selectionLimit = 12
            cfg.filter = .any(of: [.videos, .images])
            let picker = PHPickerViewController(configuration: cfg)
            picker.delegate = self
            topViewController()?.present(picker, animated: true)

        case "pickMediaFiles":
            pendingResult = result
            pendingPickerMode = "mediaFiles"
            let picker = UIDocumentPickerViewController(forOpeningContentTypes: [.movie, .image], asCopy: true)
            picker.delegate = self
            picker.allowsMultipleSelection = true
            topViewController()?.present(picker, animated: true)

        case "pickOverlayImage":
            pendingResult = result
            pendingPickerMode = "overlay"
            var cfg = PHPickerConfiguration(photoLibrary: .shared())
            cfg.selectionLimit = 1
            cfg.filter = .images
            let picker = PHPickerViewController(configuration: cfg)
            picker.delegate = self
            topViewController()?.present(picker, animated: true)

        case "pickBannerImage":
            pendingResult = result
            pendingPickerMode = "banner"
            pendingBannerKind = (args["kind"] as? String) ?? "template"
            var cfg = PHPickerConfiguration(photoLibrary: .shared())
            cfg.selectionLimit = 1
            cfg.filter = .images
            let picker = PHPickerViewController(configuration: cfg)
            picker.delegate = self
            topViewController()?.present(picker, animated: true)

        case "pickAudio":
            pendingResult = result
            pendingPickerMode = "audio"
            let picker = UIDocumentPickerViewController(forOpeningContentTypes: [.audio], asCopy: true)
            picker.delegate = self
            picker.allowsMultipleSelection = false
            topViewController()?.present(picker, animated: true)

        case "videoLoad":
            let path = (args["uri"] as? String) ?? ""
            let sec = (args["sec"] as? NSNumber)?.doubleValue ?? 0.0
            let autoplay = (args["play"] as? Bool) ?? false
            let muted = (args["muted"] as? Bool) ?? false
            if !path.isEmpty && path != currentPreviewPath {
                currentPreviewPath = path
                let url = path.hasPrefix("file://") ? (URL(string: path) ?? URL(fileURLWithPath: path)) : URL(fileURLWithPath: path)
                previewPlayer.replaceCurrentItem(with: AVPlayerItem(url: url))
            }
            previewPlayer.isMuted = muted
            previewPlayer.seek(to: CMTime(seconds: max(0.0, sec), preferredTimescale: 600), toleranceBefore: .zero, toleranceAfter: .zero)
            if autoplay { previewPlayer.play() } else { previewPlayer.pause() }
            result(true)

        case "videoSeek":
            let sec = (args["sec"] as? NSNumber)?.doubleValue ?? 0.0
            previewPlayer.seek(to: CMTime(seconds: max(0.0, sec), preferredTimescale: 600), toleranceBefore: .zero, toleranceAfter: .zero)
            result(true)

        case "videoPlay":
            let muted = (args["muted"] as? Bool) ?? false
            previewPlayer.isMuted = muted
            previewPlayer.play()
            result(true)

        case "videoPause":
            previewPlayer.pause()
            result(true)

        case "previewAudio":
            let mood = (args["mood"] as? String) ?? "none"
            let uri = (args["uri"] as? String) ?? ""
            let vol = (args["volume"] as? NSNumber)?.floatValue ?? 0.22
            bgmPlayer?.stop()
            bgmPlayer = nil
            var url: URL?
            if mood == "custom" && !uri.isEmpty {
                url = URL(fileURLWithPath: uri)
            } else if mood != "none" && mood != "custom" {
                url = Self.findFlutterAsset("sounds/repostium_\(mood).m4a")
            }
            if let u = url, let p = try? AVAudioPlayer(contentsOf: u) {
                p.volume = max(0, min(1, vol))
                p.numberOfLoops = -1
                p.play()
                bgmPlayer = p
                result(true)
            } else {
                result(false)
            }

        case "stopAudio":
            bgmPlayer?.stop()
            bgmPlayer = nil
            result(true)

        case "parseScript", "checkMeta", "softenMeta":
            // Handled identically across Android & iOS in Dart NativeBridge
            result(FlutterMethodNotImplemented)

        case "detectSource":
            let raw = (args["raw"] as? String) ?? ""
            result(RepostiumScriptParser.detectSourceFromText(raw))

        case "startGpuRender":
            let payloadJson = (args["payload"] as? String) ?? "{}"
            startGpuRender(payloadJson: payloadJson)
            result(true)

        case "cancelGpuRender":
            gpuRenderer.cancelCurrent()
            emitEvent("renderCanceled", data: true)
            result(true)

        case "shareLastRender", "openLastRender":
            if let url = lastRenderedURL, FileManager.default.fileExists(atPath: url.path) {
                DispatchQueue.main.async {
                    let av = UIActivityViewController(activityItems: [url], applicationActivities: nil)
                    self.topViewController()?.present(av, animated: true)
                }
                result(true)
            } else {
                result(false)
            }

        case "saveDraft":
            let json = (args["json"] as? String) ?? ""
            UserDefaults.standard.set(json, forKey: "repostium_flutter_draft_v3")
            result(true)

        case "loadDraft":
            result(UserDefaults.standard.string(forKey: "repostium_flutter_draft_v3") ?? "")

        case "getAppVersion":
            let ver = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "3.1.4"
            result(ver)

        case "openUrl":
            if let s = args["url"] as? String, let u = URL(string: s) {
                DispatchQueue.main.async {
                    UIApplication.shared.open(u)
                }
            }
            result(true)

        default:
            result(FlutterMethodNotImplemented)
        }
    }

    static func findFlutterAsset(_ relPath: String) -> URL? {
        let base = Bundle.main.bundleURL
        let candidates = [
            base.appendingPathComponent("Frameworks/App.framework/flutter_assets/assets/\(relPath)"),
            base.appendingPathComponent("flutter_assets/assets/\(relPath)"),
            base.appendingPathComponent(relPath)
        ]
        for u in candidates where FileManager.default.fileExists(atPath: u.path) {
            return u
        }
        return nil
    }

    func picker(_ picker: PHPickerViewController, didFinishPicking results: [PHPickerResult]) {
        picker.dismiss(animated: true)
        guard let res = pendingResult else { return }
        let mode = pendingPickerMode
        pendingResult = nil
        if results.isEmpty {
            res(nil)
            return
        }

        let tmpDir = FileManager.default.temporaryDirectory.appendingPathComponent("repostium_media", isDirectory: true)
        try? FileManager.default.createDirectory(at: tmpDir, withIntermediateDirectories: true)

        if mode == "overlay" || mode == "banner" {
            guard let item = results.first else { res(nil); return }
            item.itemProvider.loadFileRepresentation(forTypeIdentifier: UTType.image.identifier) { url, _ in
                guard let src = url else { DispatchQueue.main.async { res(nil) }; return }
                let dst = tmpDir.appendingPathComponent("\(UUID().uuidString)_\(src.lastPathComponent)")
                try? FileManager.default.copyItem(at: src, to: dst)
                let dataUrl = self.encodeImageToDataUrl(dst, maxDim: 900)
                DispatchQueue.main.async {
                    res([
                        "name": src.lastPathComponent,
                        "uri": dst.path,
                        "kind": self.pendingBannerKind,
                        "dataUrl": dataUrl
                    ])
                }
            }
            return
        }

        let group = DispatchGroup()
        var out: [[String: Any]] = []
        let lock = NSLock()
        for item in results {
            let prov = item.itemProvider
            let isVid = prov.hasItemConformingToTypeIdentifier(UTType.movie.identifier)
            let typeId = isVid ? UTType.movie.identifier : UTType.image.identifier
            group.enter()
            prov.loadFileRepresentation(forTypeIdentifier: typeId) { url, _ in
                defer { group.leave() }
                guard let src = url else { return }
                let dst = tmpDir.appendingPathComponent("\(UUID().uuidString)_\(src.lastPathComponent)")
                try? FileManager.default.copyItem(at: src, to: dst)
                var dur = isVid ? 6.0 : 5.0
                var thumb = ""
                if isVid {
                    let asset = AVURLAsset(url: dst)
                    dur = max(0.5, CMTimeGetSeconds(asset.duration))
                    let gen = AVAssetImageGenerator(asset: asset)
                    gen.appliesPreferredTrackTransform = true
                    gen.maximumSize = CGSize(width: 220, height: 220)
                    if let cg = try? gen.copyCGImage(at: CMTime(seconds: min(0.5, dur * 0.2), preferredTimescale: 600), actualTime: nil) {
                        if let jpg = UIImage(cgImage: cg).jpegData(compressionQuality: 0.72) {
                            thumb = "data:image/jpeg;base64," + jpg.base64EncodedString()
                        }
                    }
                } else {
                    thumb = self.encodeImageToDataUrl(dst, maxDim: 320)
                }
                lock.lock()
                out.append([
                    "name": src.lastPathComponent,
                    "uri": dst.path,
                    "mimeType": isVid ? "video/mp4" : "image/jpeg",
                    "isImage": !isVid,
                    "dur": dur,
                    "thumb": thumb
                ])
                lock.unlock()
            }
        }
        group.notify(queue: .main) { res(out) }
    }

    func documentPickerWasCancelled(_ controller: UIDocumentPickerViewController) {
        pendingResult?(nil)
        pendingResult = nil
    }

    func documentPicker(_ controller: UIDocumentPickerViewController, didPickDocumentsAt urls: [URL]) {
        guard let res = pendingResult, !urls.isEmpty else { pendingResult?(nil); pendingResult = nil; return }
        let mode = pendingPickerMode
        pendingResult = nil
        if mode == "mediaFiles" {
            let out: [[String: Any]] = urls.map { url in
                let ext = url.pathExtension.lowercased()
                let isImg = ["jpg", "jpeg", "png", "webp", "heic", "gif"].contains(ext)
                var dur = isImg ? 5.0 : 6.0
                var thumb = ""
                if isImg {
                    thumb = encodeImageToDataUrl(url, maxDim: 320)
                } else {
                    let asset = AVURLAsset(url: url)
                    dur = max(0.5, CMTimeGetSeconds(asset.duration))
                    let gen = AVAssetImageGenerator(asset: asset)
                    gen.appliesPreferredTrackTransform = true
                    gen.maximumSize = CGSize(width: 220, height: 220)
                    if let cg = try? gen.copyCGImage(at: CMTime(seconds: min(0.5, dur * 0.2), preferredTimescale: 600), actualTime: nil),
                       let jpg = UIImage(cgImage: cg).jpegData(compressionQuality: 0.72) {
                        thumb = "data:image/jpeg;base64," + jpg.base64EncodedString()
                    }
                }
                return [
                    "name": url.lastPathComponent,
                    "uri": url.path,
                    "mimeType": isImg ? "image/jpeg" : "video/mp4",
                    "isImage": isImg,
                    "dur": dur,
                    "thumb": thumb
                ]
            }
            res(out)
            return
        }
        let url = urls[0]
        let asset = AVURLAsset(url: url)
        let dur = max(0.0, CMTimeGetSeconds(asset.duration))
        res(["name": url.lastPathComponent, "uri": url.path, "dur": dur])
    }

    private func encodeImageToDataUrl(_ url: URL, maxDim: CGFloat) -> String {
        guard let img = UIImage(contentsOfFile: url.path) else { return "" }
        let maxSide = max(img.size.width, img.size.height)
        let scaled: UIImage
        if maxSide > maxDim && maxSide > 0 {
            let sc = maxDim / maxSide
            let sz = CGSize(width: max(1, img.size.width * sc), height: max(1, img.size.height * sc))
            UIGraphicsBeginImageContextWithOptions(sz, false, 1.0)
            img.draw(in: CGRect(origin: .zero, size: sz))
            scaled = UIGraphicsGetImageFromCurrentImageContext() ?? img
            UIGraphicsEndImageContext()
        } else {
            scaled = img
        }
        guard let data = scaled.pngData() else { return "" }
        return "data:image/png;base64," + data.base64EncodedString()
    }

    private func startGpuRender(payloadJson: String) {
        guard let data = payloadJson.data(using: .utf8),
              let obj = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any] else {
            emitEvent("renderError", data: "Payload JSON tidak valid.")
            return
        }

        let rawCards = (obj["cards"] as? [[String: Any]]) ?? []
        let cards: [CardItem] = rawCards.enumerated().compactMap { idx, c in
            let txt = ((c["text"] as? String) ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
            guard !txt.isEmpty else { return nil }
            let dur = (c["dur"] as? NSNumber)?.doubleValue ?? 5.0
            return CardItem(text: txt, dur: dur, start: 0, end: 0, isTitle: idx == 0)
        }

        let rawClips = (obj["clips"] as? [[String: Any]]) ?? []
        let clips: [ClipItem] = rawClips.enumerated().map { idx, c in
            ClipItem(
                name: (c["name"] as? String) ?? "klip_\(idx + 1)",
                path: (c["uri"] as? String) ?? (c["path"] as? String) ?? "",
                isImage: (c["isImage"] as? Bool) ?? false,
                t0: (c["t0"] as? NSNumber)?.doubleValue ?? 0.0,
                t1: (c["t1"] as? NSNumber)?.doubleValue ?? 5.0,
                dur: (c["dur"] as? NSNumber)?.doubleValue ?? 5.0,
                muteAudio: (c["muteAudio"] as? Bool) ?? false,
                fitMode: (c["fitMode"] as? String) ?? "fill",
                videoZoom: (c["videoZoom"] as? NSNumber)?.doubleValue ?? 1.0,
                panX: (c["panX"] as? NSNumber)?.doubleValue ?? 0.0,
                panY: (c["panY"] as? NSNumber)?.doubleValue ?? 0.0,
                bgBlur: (c["bgBlur"] as? NSNumber)?.doubleValue ?? 65.0
            )
        }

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
                opacity: (ov["opacity"] as? NSNumber)?.doubleValue ?? 1.0,
                rotation: (ov["rotation"] as? NSNumber)?.doubleValue ?? 0.0,
                cropLeft: (ov["cropLeft"] as? NSNumber)?.doubleValue ?? 0.0,
                cropTop: (ov["cropTop"] as? NSNumber)?.doubleValue ?? 0.0,
                cropRight: (ov["cropRight"] as? NSNumber)?.doubleValue ?? 1.0,
                cropBottom: (ov["cropBottom"] as? NSNumber)?.doubleValue ?? 1.0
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
                brandLogoPath: (b["brandLogoUri"] as? String) ?? (b["brandLogoPath"] as? String) ?? "",
                customTemplatePath: (b["customTemplateUri"] as? String) ?? (b["customTemplatePath"] as? String) ?? "",
                textYOffset: (b["textYOffset"] as? NSNumber)?.intValue ?? 0,
                fontFamily: (b["fontFamily"] as? String) ?? "default"
            )
        } ?? .default

        let req = RenderRequest(
            slug: (obj["slug"] as? String) ?? "berita_repostium",
            source: (obj["source"] as? String) ?? "sc/",
            bgmMood: (obj["bgmMood"] as? String) ?? "none",
            bgmVolume: (obj["bgmVolume"] as? NSNumber)?.floatValue ?? 0.22,
            bgmPath: (obj["bgmUri"] as? String) ?? (obj["bgmPath"] as? String) ?? "",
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
            onLog: { msg in self.emitEvent("renderLog", data: msg) },
            onProgress: { pct in self.emitEvent("renderProgress", data: pct) },
            onSuccess: { outURL, savedToPhotos, actualDur in
                self.lastRenderedURL = outURL
                let rawCap = cards.map { $0.text }.joined(separator: "\n\n")
                let socialPost = RepostiumScriptParser.compactSocialPost(caption: rawCap, hashtags: req.hashtags, limit: 500)
                self.emitEvent("renderSuccess", data: [
                    "filename": outURL.lastPathComponent,
                    "savedPath": savedToPhotos ? "Foto iPhone / \(outURL.lastPathComponent)" : outURL.lastPathComponent,
                    "duration": actualDur,
                    "socialPost": socialPost
                ])
            },
            onError: { err in self.emitEvent("renderError", data: err) },
            onCanceled: { self.emitEvent("renderCanceled", data: true) }
        )
    }
}
