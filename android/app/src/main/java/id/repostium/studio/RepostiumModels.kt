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
    val youtubeTitle: String,
    val hashtags: String,
    val pinnedComment: String,
    val allowOver60: Boolean = false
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
