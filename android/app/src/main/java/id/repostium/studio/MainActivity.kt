package id.repostium.studio

import android.annotation.SuppressLint
import android.content.Intent
import android.graphics.Bitmap
import android.media.MediaMetadataRetriever
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.OpenableColumns
import android.util.Base64
import android.webkit.JavascriptInterface
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.FileProvider
import androidx.lifecycle.lifecycleScope
import androidx.media3.common.util.UnstableApi
import androidx.webkit.WebViewAssetLoader
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.File
import java.util.Locale

@UnstableApi
class MainActivity : AppCompatActivity() {

    private lateinit var webView: WebView
    private lateinit var gpuRenderer: RepostiumGpuRenderer
    private var lastRenderedFile: File? = null
    private var lastGalleryUri: Uri? = null

    private val pickMediaLauncher = registerForActivityResult(
        ActivityResultContracts.OpenMultipleDocuments()
    ) { uris ->
        if (uris.isNullOrEmpty()) return@registerForActivityResult
        lifecycleScope.launch(Dispatchers.IO) {
            val items = JSONArray()
            for (uri in uris) {
                runCatching {
                    contentResolver.takePersistableUriPermission(
                        uri,
                        Intent.FLAG_GRANT_READ_URI_PERMISSION
                    )
                }
                val info = probeMediaUri(uri)
                if (info != null) items.put(info)
            }
            val payload = items.toString()
            runOnUiThread {
                webView.evaluateJavascript("window.onNativeMediaPicked($payload);", null)
            }
        }
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        gpuRenderer = RepostiumGpuRenderer(applicationContext)

        webView = WebView(this).apply {
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            settings.mediaPlaybackRequiresUserGesture = false
            settings.allowFileAccess = true
            settings.cacheMode = WebSettings.LOAD_DEFAULT
        }

        val assetLoader = WebViewAssetLoader.Builder()
            .addPathHandler("/assets/", WebViewAssetLoader.AssetsPathHandler(this))
            .build()

        webView.webViewClient = object : WebViewClient() {
            override fun shouldInterceptRequest(
                view: WebView,
                request: WebResourceRequest
            ): WebResourceResponse? {
                val url = request.url
                if (url.host == WebViewAssetLoader.DEFAULT_DOMAIN) {
                    return assetLoader.shouldInterceptRequest(url)
                }
                return super.shouldInterceptRequest(view, request)
            }
        }

        webView.addJavascriptInterface(RepostiumBridge(), "AndroidBridge")
        setContentView(webView)
        webView.loadUrl("https://appassets.androidplatform.net/assets/studio.html")
    }

    override fun onDestroy() {
        gpuRenderer.cancelCurrent()
        webView.destroy()
        super.onDestroy()
    }

    private fun probeMediaUri(uri: Uri): JSONObject? {
        val mime = contentResolver.getType(uri) ?: ""
        val name = queryDisplayName(uri) ?: uri.lastPathSegment ?: "media"
        val isImg = mime.startsWith("image/") ||
            name.lowercase(Locale.ROOT).let {
                it.endsWith(".jpg") || it.endsWith(".jpeg") || it.endsWith(".png") || it.endsWith(".webp")
            }
        val sizeBytes = queryFileSize(uri)
        val sizeMb = ((sizeBytes / (1024.0 * 1024.0)) * 100.0).toInt() / 100.0

        var durSec = 6.0f
        if (!isImg) {
            val mmr = MediaMetadataRetriever()
            runCatching {
                mmr.setDataSource(this, uri)
                val ms = mmr.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull()
                if (ms != null && ms > 0L) {
                    durSec = ((ms / 1000.0) * 100.0).toInt() / 100f
                }
            }
            runCatching { mmr.release() }
        }

        return JSONObject().apply {
            put("name", name)
            put("uri", uri.toString())
            put("mime", mime)
            put("type", if (isImg) "image" else "video")
            put("dur", durSec.toDouble())
            put("size_mb", sizeMb)
        }
    }

    private fun queryDisplayName(uri: Uri): String? {
        contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
            if (c.moveToFirst()) return c.getString(0)
        }
        return null
    }

    private fun queryFileSize(uri: Uri): Long {
        contentResolver.query(uri, arrayOf(OpenableColumns.SIZE), null, null, null)?.use { c ->
            if (c.moveToFirst()) return c.getLong(0)
        }
        return 0L
    }

    private fun jsCall(fn: String, jsonPayload: String) {
        runOnUiThread {
            webView.evaluateJavascript("$fn($jsonPayload);", null)
        }
    }

    inner class RepostiumBridge {

        @JavascriptInterface
        fun pickMedia() {
            runOnUiThread {
                pickMediaLauncher.launch(arrayOf("video/*", "image/*"))
            }
        }

        @JavascriptInterface
        fun parseScript(rawText: String): String {
            val parsed = RepostiumScriptParser.parseTimestampedScript(rawText)
            val cardsArr = JSONArray()
            for (c in parsed.cards) {
                cardsArr.put(
                    JSONObject().apply {
                        put("text", c.text)
                        put("dur", c.dur.toDouble())
                        put("start", c.start.toDouble())
                        put("end", c.end.toDouble())
                        put("is_title", c.isTitle)
                    }
                )
            }
            return JSONObject().apply {
                put("title", parsed.title)
                put("slug", parsed.slug)
                put("source", parsed.source)
                put("cards", cardsArr)
                put("total_script_dur", parsed.totalScriptDur.toDouble())
            }.toString()
        }

        @JavascriptInterface
        fun detectSource(rawText: String): String {
            return JSONObject().apply {
                put("source", RepostiumScriptParser.detectSourceFromText(rawText))
            }.toString()
        }

        @JavascriptInterface
        fun checkMeta(source: String, narration: String): String {
            val issues = RepostiumScriptParser.checkMetaSafety("$source $narration")
            val arr = JSONArray()
            for (item in issues) {
                arr.put(
                    JSONObject().apply {
                        put("found", item.found)
                        put("label", item.label)
                        put("suggestion", item.suggestion)
                    }
                )
            }
            return JSONObject().apply { put("issues", arr) }.toString()
        }

        @JavascriptInterface
        fun softenMeta(text: String): String {
            return JSONObject().apply {
                put("text", RepostiumScriptParser.autoSoftenText(text))
            }.toString()
        }

        @JavascriptInterface
        fun requestFramePreview(uriStr: String, timeSec: Float, isImage: Boolean) {
            lifecycleScope.launch(Dispatchers.IO) {
                val dataUrl = runCatching {
                    val uri = Uri.parse(uriStr)
                    val bmp: Bitmap? = if (isImage) {
                        contentResolver.openInputStream(uri)?.use { inp ->
                            android.graphics.BitmapFactory.decodeStream(inp)
                        }
                    } else {
                        val mmr = MediaMetadataRetriever()
                        try {
                            mmr.setDataSource(this@MainActivity, uri)
                            val us = (timeSec.coerceAtLeast(0f) * 1_000_000f).toLong()
                            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O_MR1) {
                                mmr.getScaledFrameAtTime(us, MediaMetadataRetriever.OPTION_CLOSEST_SYNC, 360, 640)
                            } else {
                                mmr.getFrameAtTime(us, MediaMetadataRetriever.OPTION_CLOSEST_SYNC)
                            }
                        } finally {
                            mmr.release()
                        }
                    }
                    if (bmp != null) {
                        val baos = ByteArrayOutputStream()
                        bmp.compress(Bitmap.CompressFormat.JPEG, 78, baos)
                        bmp.recycle()
                        "data:image/jpeg;base64," + Base64.encodeToString(baos.toByteArray(), Base64.NO_WRAP)
                    } else {
                        ""
                    }
                }.getOrDefault("")
                jsCall("window.onNativeFrameReady", JSONObject.quote(dataUrl))
            }
        }

        @JavascriptInterface
        fun startGpuRender(payloadJson: String) {
            lifecycleScope.launch(Dispatchers.Default) {
                runCatching {
                    val obj = JSONObject(payloadJson)
                    val cardsArr = obj.getJSONArray("cards")
                    val cards = mutableListOf<CardItem>()
                    for (i in 0 until cardsArr.length()) {
                        val c = cardsArr.getJSONObject(i)
                        cards.add(
                            CardItem(
                                text = c.getString("text"),
                                dur = c.optDouble("dur", 5.0).toFloat(),
                                isTitle = (i == 0)
                            )
                        )
                    }

                    val clipsArr = obj.getJSONArray("clips")
                    val clips = mutableListOf<ClipItem>()
                    for (i in 0 until clipsArr.length()) {
                        val cl = clipsArr.getJSONObject(i)
                        val censorsArr = cl.optJSONArray("censors") ?: JSONArray()
                        val censors = mutableListOf<CensorBox>()
                        for (j in 0 until censorsArr.length()) {
                            val cb = censorsArr.getJSONObject(j)
                            censors.add(
                                CensorBox(
                                    x1 = cb.getDouble("x1").toFloat(),
                                    y1 = cb.getDouble("y1").toFloat(),
                                    x2 = cb.getDouble("x2").toFloat(),
                                    y2 = cb.getDouble("y2").toFloat(),
                                    uMin = cb.optDouble("uMin", 0.0).toFloat(),
                                    uMax = cb.optDouble("uMax", 1.0).toFloat(),
                                    mosaicBlock = cb.optDouble("block", 24.0).toFloat()
                                )
                            )
                        }
                        clips.add(
                            ClipItem(
                                name = cl.optString("name", "clip"),
                                uri = cl.getString("uri"),
                                mimeType = cl.optString("mime", "video/*"),
                                isImage = cl.optBoolean("isImage", false),
                                t0 = cl.optDouble("t0", 0.0).toFloat(),
                                t1 = cl.optDouble("t1", 5.0).toFloat(),
                                dur = cl.optDouble("dur", 5.0).toFloat(),
                                muteAudio = cl.optBoolean("muteAudio", false),
                                censors = censors
                            )
                        )
                    }

                    val req = RenderRequest(
                        slug = obj.optString("slug", "berita_repostium"),
                        source = obj.optString("source", "sc/"),
                        bgmMood = obj.optString("bgmMood", "none"),
                        bgmVolume = obj.optDouble("bgmVolume", 0.22).toFloat(),
                        censorNotice = obj.optString("censorNotice", ""),
                        cards = cards,
                        clips = clips,
                        youtubeTitle = obj.optString("youtubeTitle", ""),
                        hashtags = obj.optString("hashtags", "#Repostium #RepostiumMedia"),
                        pinnedComment = obj.optString("pinnedComment", "")
                    )

                    gpuRenderer.startRender(
                        req = req,
                        onLog = { msg -> jsCall("window.onNativeRenderLog", JSONObject.quote(msg)) },
                        onProgress = { pct -> jsCall("window.onNativeRenderProgress", pct.toString()) },
                        onSuccess = { mp4File, galleryUri, actualDur ->
                            lastRenderedFile = mp4File
                            lastGalleryUri = galleryUri
                            val rawCap = cards.joinToString("\n\n") { it.text }
                            val socialPost = RepostiumScriptParser.compactSocialPost(rawCap, req.hashtags, 500)
                            val metaText = buildString {
                                appendLine("JUDUL YT SHORTS:")
                                appendLine(req.youtubeTitle.ifEmpty { cards.first().text.take(70) })
                                appendLine()
                                appendLine("CAPTION IG / FB / THREADS (${socialPost.length}/500):")
                                appendLine(socialPost)
                                if (req.pinnedComment.isNotBlank()) {
                                    appendLine()
                                    appendLine("PINNED COMMENT:")
                                    appendLine(req.pinnedComment)
                                }
                            }
                            val res = JSONObject().apply {
                                put("filename", mp4File.name)
                                put("duration", ((actualDur * 100).toInt() / 100.0))
                                put("savedPath", "Movies/Repostium/${mp4File.name}")
                                put("socialPost", socialPost)
                                put("metaText", metaText)
                            }
                            jsCall("window.onNativeRenderSuccess", res.toString())
                        },
                        onError = { err ->
                            jsCall("window.onNativeRenderError", JSONObject.quote(err))
                        }
                    )
                }.onFailure { err ->
                    jsCall("window.onNativeRenderError", JSONObject.quote(err.message ?: err.toString()))
                }
            }
        }

        @JavascriptInterface
        fun cancelRender() {
            gpuRenderer.cancelCurrent()
        }

        @JavascriptInterface
        fun openLastVideo() {
            val uri = getShareableLastUri() ?: return
            runOnUiThread {
                val intent = Intent(Intent.ACTION_VIEW).apply {
                    setDataAndType(uri, "video/mp4")
                    addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                }
                startActivity(Intent.createChooser(intent, "Putar Video Repostium"))
            }
        }

        @JavascriptInterface
        fun shareLastVideo() {
            val uri = getShareableLastUri() ?: return
            runOnUiThread {
                val intent = Intent(Intent.ACTION_SEND).apply {
                    type = "video/mp4"
                    putExtra(Intent.EXTRA_STREAM, uri)
                    addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                }
                startActivity(Intent.createChooser(intent, "Bagikan Video Repostium"))
            }
        }
    }

    private fun getShareableLastUri(): Uri? {
        lastGalleryUri?.let { return it }
        val file = lastRenderedFile ?: return null
        if (!file.exists()) return null
        return FileProvider.getUriForFile(this, "$packageName.fileprovider", file)
    }
}
