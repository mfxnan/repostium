import Foundation

struct CardItem {
    let text: String
    let dur: Double
    let start: Double
    let end: Double
    let isTitle: Bool
}

struct ClipItem {
    let name: String
    let path: String
    let isImage: Bool
    let t0: Double
    let t1: Double
    let dur: Double
    let muteAudio: Bool
    let fitMode: String
    let videoZoom: Double
    let panX: Double
    let panY: Double
    let bgBlur: Double
}

struct BannerStyle {
    let mode: String
    let shape: String
    let bgColor: String
    let textColor: String
    let accentColor: String
    let tabBgColor: String
    let tabTextColor: String
    let opacity: Double
    let cornerRadius: Int
    let brandText: String
    let showBrand: Bool
    let showSourceTab: Bool
    let brandLogoPath: String
    let customTemplatePath: String
    let textYOffset: Int
    let fontFamily: String

    static let `default` = BannerStyle(
        mode: "official",
        shape: "classic",
        bgColor: "#FED815",
        textColor: "#0B0D11",
        accentColor: "#11141B",
        tabBgColor: "#0E1117",
        tabTextColor: "#FFFFFF",
        opacity: 1.0,
        cornerRadius: 24,
        brandText: "@repostium.id",
        showBrand: true,
        showSourceTab: true,
        brandLogoPath: "",
        customTemplatePath: "",
        textYOffset: 0,
        fontFamily: "default"
    )
}

struct OverlayItem {
    let dataUrl: String
    let start: Double
    let end: Double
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

struct RenderRequest {
    let slug: String
    let source: String
    let bgmMood: String
    let bgmVolume: Float
    let bgmPath: String
    let boxX: Double
    let boxY: Double
    let boxScale: Double
    let cards: [CardItem]
    let clips: [ClipItem]
    let overlays: [OverlayItem]
    let youtubeTitle: String
    let hashtags: String
    let pinnedComment: String
    let allowOver60: Bool
    let banner: BannerStyle
}
