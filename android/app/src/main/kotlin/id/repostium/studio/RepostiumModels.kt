package id.repostium.studio

data class CardItem(
    val text: String,
    val dur: Float,
    val start: Float = 0f,
    val end: Float = 0f,
    val isTitle: Boolean = false
)

data class ClipItem(
    val name: String,
    val uri: String,
    val mimeType: String,
    val isImage: Boolean,
    val t0: Float,
    val t1: Float,
    val dur: Float,
    val muteAudio: Boolean = false,
    val fitMode: String = "fill",
    val videoZoom: Float = 1.0f,
    val panX: Float = 0.0f,
    val panY: Float = 0.0f,
    val bgBlur: Float = 65f
)

data class BannerStyle(
    val mode: String = "official",
    val shape: String = "classic",
    val bgColor: String = "#FED815",
    val textColor: String = "#0B0D11",
    val accentColor: String = "#11141B",
    val tabBgColor: String = "#0E1117",
    val tabTextColor: String = "#FFFFFF",
    val opacity: Float = 1.0f,
    val cornerRadius: Int = 24,
    val brandText: String = "@repostium.id",
    val showBrand: Boolean = true,
    val showSourceTab: Boolean = true,
    val brandLogoUri: String = "",
    val customTemplateUri: String = "",
    val textYOffset: Int = 0,
    val fontFamily: String = "default"
)

data class OverlayItem(
    val dataUrl: String,
    val start: Float,
    val end: Float,
    val x: Float = 0.5f,
    val y: Float = 0.36f,
    val scale: Float = 0.42f,
    val opacity: Float = 1.0f,
    val rotation: Float = 0.0f,
    val cropLeft: Float = 0.0f,
    val cropTop: Float = 0.0f,
    val cropRight: Float = 1.0f,
    val cropBottom: Float = 1.0f
)

data class RenderRequest(
    val slug: String,
    val source: String,
    val bgmMood: String,
    val bgmVolume: Float,
    val bgmUri: String = "",
    val boxX: Float = 0f,
    val boxY: Float = 0.864583f,
    val boxScale: Float = 1.0f,
    val cards: List<CardItem>,
    val clips: List<ClipItem>,
    val overlays: List<OverlayItem> = emptyList(),
    val youtubeTitle: String,
    val hashtags: String,
    val pinnedComment: String,
    val allowOver60: Boolean = false,
    val banner: BannerStyle = BannerStyle()
)

data class MetaFinding(
    val found: String,
    val label: String,
    val suggestion: String
)

data class ParsedScript(
    val title: String,
    val slug: String,
    val source: String,
    val cards: List<CardItem>,
    val totalScriptDur: Float
)
