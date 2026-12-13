package id.repostium.studio

data class CardItem(
    val text: String,
    val dur: Float,
    val start: Float = 0f,
    val end: Float = 0f,
    val isTitle: Boolean = false
)

data class CensorBox(
    val x1: Float,
    val y1: Float,
    val x2: Float,
    val y2: Float,
    val uMin: Float = 0f,
    val uMax: Float = 1f,
    val mosaicBlock: Float = 24f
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
    val censors: List<CensorBox> = emptyList()
)

data class RenderRequest(
    val slug: String,
    val source: String,
    val bgmMood: String,
    val bgmVolume: Float,
    val censorNotice: String,
    val cards: List<CardItem>,
    val clips: List<ClipItem>,
    val youtubeTitle: String,
    val hashtags: String,
    val pinnedComment: String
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
