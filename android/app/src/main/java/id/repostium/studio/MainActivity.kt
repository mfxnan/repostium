package id.repostium.studio

import android.Manifest
import android.annotation.SuppressLint
import android.content.ContentUris
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.media.MediaMetadataRetriever
import android.media.MediaPlayer
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.MediaStore
import android.provider.OpenableColumns
import android.util.Base64
import android.util.Size
import android.webkit.JavascriptInterface
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import androidx.lifecycle.lifecycleScope
import androidx.media3.common.util.UnstableApi
import androidx.webkit.WebViewAssetLoader
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.File
import java.util.Locale

@UnstableApi
class MainActivity : AppCompatActivity() {

    private lateinit var webView: WebView
    private lateinit var gpuRenderer: RepostiumGpuRenderer
    private var lastRenderedFile: File? = null
    private var lastGalleryUri: Uri? = null
    private var bgmPreviewPlayer: MediaPlayer? = null
    private var bgmPreviewPlayingUri: String? = null
    private var pendingBannerKind: String = "template"

    private fun handlePickedUris(uris: List<Uri>?) {
        if (uris.isNullOrEmpty()) return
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

    private fun handlePickedBannerImageUri(uri: Uri?, kind: String) {
        if (uri == null) return
        lifecycleScope.launch(Dispatchers.IO) {
            runCatching {
                contentResolver.takePersistableUriPermission(
                    uri,
                    Intent.FLAG_GRANT_READ_URI_PERMISSION
                )
            }
            val name = queryDisplayName(uri) ?: uri.lastPathSegment ?: "banner.png"
            val maxDim = if (kind == "logo") 256 else 1080
            val dataUrl = runCatching {
                contentResolver.openInputStream(uri)?.use { inp ->
                    val raw = BitmapFactory.decodeStream(inp) ?: return@use ""
                    val w = raw.width.coerceAtLeast(1)
                    val h = raw.height.coerceAtLeast(1)
                    val scale = minOf(1f, maxDim.toFloat() / maxOf(w, h).toFloat())
                    val dst = if (scale < 0.99f) {
                        Bitmap.createScaledBitmap(raw, (w * scale).toInt().coerceAtLeast(1), (h * scale).toInt().coerceAtLeast(1), true)
                    } else {
                        raw
                    }
                    val baos = ByteArrayOutputStream()
                    dst.compress(Bitmap.CompressFormat.PNG, 90, baos)
                    if (dst !== raw) dst.recycle()
                    raw.recycle()
                    "data:image/png;base64," + Base64.encodeToString(baos.toByteArray(), Base64.NO_WRAP)
                } ?: ""
            }.getOrDefault("")
            val res = JSONObject().apply {
                put("kind", kind)
                put("uri", uri.toString())
                put("name", name)
                put("dataUrl", dataUrl)
            }
            jsCall("window.onNativeBannerImagePicked", res.toString())
        }
    }

    private fun handlePickedAudioUri(uri: Uri?) {
        if (uri == null) return
        lifecycleScope.launch(Dispatchers.IO) {
            runCatching {
                contentResolver.takePersistableUriPermission(
                    uri,
                    Intent.FLAG_GRANT_READ_URI_PERMISSION
                )
            }
            val info = probeMediaUri(uri)
            if (info == null || !info.optBoolean("hasAudio", false)) {
                val fname = info?.optString("name", "file") ?: "file"
                jsCall("window.onNativeAudioError", JSONObject.quote("File '$fname' tidak memiliki stream audio yang valid."))
                return@launch
            }
            val payload = info.toString()
            runOnUiThread {
                webView.evaluateJavascript("window.onNativeAudioPicked($payload);", null)
            }
        }
    }

    private val pickGalleryLauncher = registerForActivityResult(
        ActivityResultContracts.PickMultipleVisualMedia(20)
    ) { uris ->
        handlePickedUris(uris)
    }

    private val pickFilesLauncher = registerForActivityResult(
        ActivityResultContracts.OpenMultipleDocuments()
    ) { uris ->
        handlePickedUris(uris)
    }

    private val pickAudioLauncher = registerForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri ->
        handlePickedAudioUri(uri)
    }

    private val pickBannerImageLauncher = registerForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri ->
        handlePickedBannerImageUri(uri, pendingBannerKind)
    }

    private val mediaPermLauncher = registerForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { _ ->
        if (hasAnyMediaReadPermission()) {
            loadAndPushDeviceMedia()
        } else {
            jsCall(
                "window.onNativeDeviceMediaError",
                JSONObject.quote("Izin baca media ditolak. Gunakan tombol Galeri / Google Foto atau aktifkan izin media di Pengaturan.")
            )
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

        webView.webChromeClient = android.webkit.WebChromeClient()
        webView.webViewClient = object : WebViewClient() {
            override fun shouldInterceptRequest(
                view: WebView,
                request: WebResourceRequest
            ): WebResourceResponse? {
                val url = request.url
                if (url.host == WebViewAssetLoader.DEFAULT_DOMAIN) {
                    if (url.path == "/thumb") {
                        return serveThumbnailResponse(url)
                    }
                    if (url.path == "/media") {
                        return serveMediaStreamResponse(url, request.requestHeaders)
                    }
                    return assetLoader.shouldInterceptRequest(url)
                }
                return super.shouldInterceptRequest(view, request)
            }
        }

        webView.addJavascriptInterface(RepostiumBridge(), "AndroidBridge")
        setContentView(webView)
        webView.loadUrl("https://appassets.androidplatform.net/assets/studio.html")
    }

    private fun serveMediaStreamResponse(
        url: Uri,
        reqHeaders: Map<String, String>?
    ): WebResourceResponse {
        val rawUri = url.getQueryParameter("uri")
            ?: return WebResourceResponse("text/plain", "utf-8", 400, "Bad Request", emptyMap(), java.io.ByteArrayInputStream(ByteArray(0)))
        return runCatching {
            val targetUri = Uri.parse(rawUri)
            val mime = contentResolver.getType(targetUri) ?: "video/mp4"
            val pfd = contentResolver.openFileDescriptor(targetUri, "r")
                ?: return WebResourceResponse("text/plain", "utf-8", 404, "Not Found", emptyMap(), java.io.ByteArrayInputStream(ByteArray(0)))
            val totalSize = pfd.statSize
            val rangeHeader = reqHeaders?.entries?.firstOrNull { it.key.equals("Range", ignoreCase = true) }?.value

            if (totalSize > 0L && rangeHeader != null && rangeHeader.startsWith("bytes=")) {
                val spec = rangeHeader.removePrefix("bytes=").substringBefore(",").trim()
                val parts = spec.split("-", limit = 2)
                val start = parts.getOrNull(0)?.toLongOrNull()?.coerceIn(0L, totalSize - 1L) ?: 0L
                val end = parts.getOrNull(1)?.toLongOrNull()?.coerceIn(start, totalSize - 1L) ?: (totalSize - 1L)
                val length = (end - start) + 1L
                val fis = java.io.FileInputStream(pfd.fileDescriptor)
                fis.channel.position(start)
                val bounded = object : java.io.InputStream() {
                    private var remaining = length
                    override fun read(): Int {
                        if (remaining <= 0L) return -1
                        val b = fis.read()
                        if (b >= 0) remaining--
                        return b
                    }
                    override fun read(b: ByteArray, off: Int, len: Int): Int {
                        if (remaining <= 0L) return -1
                        val toRead = minOf(len.toLong(), remaining).toInt()
                        val n = fis.read(b, off, toRead)
                        if (n > 0) remaining -= n.toLong()
                        return n
                    }
                    override fun close() {
                        runCatching { fis.close() }
                        runCatching { pfd.close() }
                    }
                }
                val headers = mapOf(
                    "Accept-Ranges" to "bytes",
                    "Content-Range" to "bytes $start-$end/$totalSize",
                    "Content-Length" to length.toString(),
                    "Cache-Control" to "no-store"
                )
                WebResourceResponse(mime, null, 206, "Partial Content", headers, bounded)
            } else {
                val fis = java.io.FileInputStream(pfd.fileDescriptor)
                val wrapped = object : java.io.FilterInputStream(fis) {
                    override fun close() {
                        runCatching { super.close() }
                        runCatching { pfd.close() }
                    }
                }
                val headers = mutableMapOf(
                    "Accept-Ranges" to "bytes",
                    "Cache-Control" to "no-store"
                )
                if (totalSize > 0L) headers["Content-Length"] = totalSize.toString()
                WebResourceResponse(mime, null, 200, "OK", headers, wrapped)
            }
        }.getOrElse {
            WebResourceResponse("text/plain", "utf-8", 500, "Error", emptyMap(), java.io.ByteArrayInputStream(ByteArray(0)))
        }
    }

    override fun onDestroy() {
        runCatching {
            bgmPreviewPlayer?.release()
            bgmPreviewPlayer = null
        }
        gpuRenderer.cancelCurrent()
        webView.destroy()
        super.onDestroy()
    }

    private fun requiredMediaPermissions(): Array<String> {
        return when {
            Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE -> arrayOf(
                Manifest.permission.READ_MEDIA_VIDEO,
                Manifest.permission.READ_MEDIA_IMAGES,
                Manifest.permission.READ_MEDIA_VISUAL_USER_SELECTED
            )
            Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU -> arrayOf(
                Manifest.permission.READ_MEDIA_VIDEO,
                Manifest.permission.READ_MEDIA_IMAGES
            )
            else -> arrayOf(Manifest.permission.READ_EXTERNAL_STORAGE)
        }
    }

    private fun hasAnyMediaReadPermission(): Boolean {
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            val vid = ContextCompat.checkSelfPermission(this, Manifest.permission.READ_MEDIA_VIDEO) == PackageManager.PERMISSION_GRANTED
            val img = ContextCompat.checkSelfPermission(this, Manifest.permission.READ_MEDIA_IMAGES) == PackageManager.PERMISSION_GRANTED
            val sel = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
                ContextCompat.checkSelfPermission(this, Manifest.permission.READ_MEDIA_VISUAL_USER_SELECTED) == PackageManager.PERMISSION_GRANTED
            } else {
                false
            }
            vid || img || sel
        } else {
            ContextCompat.checkSelfPermission(this, Manifest.permission.READ_EXTERNAL_STORAGE) == PackageManager.PERMISSION_GRANTED
        }
    }

    private fun loadAndPushDeviceMedia() {
        lifecycleScope.launch(Dispatchers.IO) {
            val items = queryDeviceMedia(limit = 120)
            jsCall("window.onNativeDeviceMediaReady", items.toString())
        }
    }

    private fun queryDeviceMedia(limit: Int): JSONArray {
        data class Entry(
            val dateAdded: Long,
            val obj: JSONObject
        )

        val entries = mutableListOf<Entry>()

        // 1. Query device videos
        val vidCols = arrayOf(
            MediaStore.Video.Media._ID,
            MediaStore.Video.Media.DISPLAY_NAME,
            MediaStore.Video.Media.MIME_TYPE,
            MediaStore.Video.Media.DURATION,
            MediaStore.Video.Media.SIZE,
            MediaStore.Video.Media.DATE_ADDED,
            MediaStore.Video.Media.BUCKET_DISPLAY_NAME
        )
        runCatching {
            contentResolver.query(
                MediaStore.Video.Media.EXTERNAL_CONTENT_URI,
                vidCols,
                null,
                null,
                "${MediaStore.Video.Media.DATE_ADDED} DESC"
            )?.use { c ->
                val idCol = c.getColumnIndexOrThrow(MediaStore.Video.Media._ID)
                val nameCol = c.getColumnIndexOrThrow(MediaStore.Video.Media.DISPLAY_NAME)
                val mimeCol = c.getColumnIndexOrThrow(MediaStore.Video.Media.MIME_TYPE)
                val durCol = c.getColumnIndexOrThrow(MediaStore.Video.Media.DURATION)
                val sizeCol = c.getColumnIndexOrThrow(MediaStore.Video.Media.SIZE)
                val dateCol = c.getColumnIndexOrThrow(MediaStore.Video.Media.DATE_ADDED)
                val bucketCol = c.getColumnIndex(MediaStore.Video.Media.BUCKET_DISPLAY_NAME)
                var count = 0
                while (c.moveToNext() && count < limit) {
                    val id = c.getLong(idCol)
                    val uri = ContentUris.withAppendedId(MediaStore.Video.Media.EXTERNAL_CONTENT_URI, id)
                    val name = c.getString(nameCol) ?: "video_$id.mp4"
                    val mime = c.getString(mimeCol) ?: "video/mp4"
                    val durMs = c.getLong(durCol)
                    val durSec = ((maxOf(1000L, durMs) / 1000.0) * 100.0).toInt() / 100.0
                    val sizeMb = ((c.getLong(sizeCol) / (1024.0 * 1024.0)) * 100.0).toInt() / 100.0
                    val dateAdded = c.getLong(dateCol)
                    val album = if (bucketCol >= 0) (c.getString(bucketCol) ?: "HP") else "HP"
                    entries.add(
                        Entry(
                            dateAdded = dateAdded,
                            obj = JSONObject().apply {
                                put("name", name)
                                put("uri", uri.toString())
                                put("mime", mime)
                                put("type", "video")
                                put("dur", durSec)
                                put("size_mb", sizeMb)
                                put("album", album)
                            }
                        )
                    )
                    count++
                }
            }
        }

        // 2. Query device images
        val imgCols = arrayOf(
            MediaStore.Images.Media._ID,
            MediaStore.Images.Media.DISPLAY_NAME,
            MediaStore.Images.Media.MIME_TYPE,
            MediaStore.Images.Media.SIZE,
            MediaStore.Images.Media.DATE_ADDED,
            MediaStore.Images.Media.BUCKET_DISPLAY_NAME
        )
        runCatching {
            contentResolver.query(
                MediaStore.Images.Media.EXTERNAL_CONTENT_URI,
                imgCols,
                null,
                null,
                "${MediaStore.Images.Media.DATE_ADDED} DESC"
            )?.use { c ->
                val idCol = c.getColumnIndexOrThrow(MediaStore.Images.Media._ID)
                val nameCol = c.getColumnIndexOrThrow(MediaStore.Images.Media.DISPLAY_NAME)
                val mimeCol = c.getColumnIndexOrThrow(MediaStore.Images.Media.MIME_TYPE)
                val sizeCol = c.getColumnIndexOrThrow(MediaStore.Images.Media.SIZE)
                val dateCol = c.getColumnIndexOrThrow(MediaStore.Images.Media.DATE_ADDED)
                val bucketCol = c.getColumnIndex(MediaStore.Images.Media.BUCKET_DISPLAY_NAME)
                var count = 0
                while (c.moveToNext() && count < limit) {
                    val id = c.getLong(idCol)
                    val uri = ContentUris.withAppendedId(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, id)
                    val name = c.getString(nameCol) ?: "foto_$id.jpg"
                    val mime = c.getString(mimeCol) ?: "image/jpeg"
                    val sizeMb = ((c.getLong(sizeCol) / (1024.0 * 1024.0)) * 100.0).toInt() / 100.0
                    val dateAdded = c.getLong(dateCol)
                    val album = if (bucketCol >= 0) (c.getString(bucketCol) ?: "Galeri") else "Galeri"
                    entries.add(
                        Entry(
                            dateAdded = dateAdded,
                            obj = JSONObject().apply {
                                put("name", name)
                                put("uri", uri.toString())
                                put("mime", mime)
                                put("type", "image")
                                put("dur", 6.0)
                                put("size_mb", sizeMb)
                                put("album", album)
                            }
                        )
                    )
                    count++
                }
            }
        }

        entries.sortByDescending { it.dateAdded }
        val arr = JSONArray()
        for (e in entries.take(limit)) {
            arr.put(e.obj)
        }
        return arr
    }

    private fun serveThumbnailResponse(requestUrl: Uri): WebResourceResponse? {
        val uriStr = requestUrl.getQueryParameter("uri") ?: return null
        val type = requestUrl.getQueryParameter("type") ?: "video"
        val mediaUri = Uri.parse(uriStr)

        val bmp = runCatching {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                contentResolver.loadThumbnail(mediaUri, Size(240, 240), null)
            } else if (type == "image") {
                contentResolver.openInputStream(mediaUri)?.use { inp ->
                    val opts = BitmapFactory.Options().apply { inSampleSize = 4 }
                    BitmapFactory.decodeStream(inp, null, opts)
                }
            } else {
                val mmr = MediaMetadataRetriever()
                try {
                    mmr.setDataSource(this, mediaUri)
                    mmr.getFrameAtTime(500_000L, MediaMetadataRetriever.OPTION_CLOSEST_SYNC)
                } finally {
                    mmr.release()
                }
            }
        }.getOrNull() ?: return null

        val baos = ByteArrayOutputStream()
        bmp.compress(Bitmap.CompressFormat.JPEG, 72, baos)
        bmp.recycle()
        return WebResourceResponse("image/jpeg", null, ByteArrayInputStream(baos.toByteArray()))
    }

    private fun probeMediaUri(uri: Uri): JSONObject? {
        val mime = contentResolver.getType(uri) ?: ""
        val name = queryDisplayName(uri) ?: uri.lastPathSegment ?: "media"
        val lower = name.lowercase(Locale.ROOT)
        val isImg = mime.startsWith("image/") ||
            lower.let {
                it.endsWith(".jpg") || it.endsWith(".jpeg") || it.endsWith(".png") || it.endsWith(".webp")
            }
        val isAudio = !isImg && (mime.startsWith("audio/") || mime == "application/ogg" ||
            lower.let {
                it.endsWith(".mp3") || it.endsWith(".wav") || it.endsWith(".m4a") ||
                    it.endsWith(".aac") || it.endsWith(".ogg") || it.endsWith(".oga") ||
                    it.endsWith(".opus") || it.endsWith(".flac") || it.endsWith(".wma") ||
                    it.endsWith(".mka") || it.endsWith(".amr") || it.endsWith(".3gp") ||
                    it.endsWith(".aiff") || it.endsWith(".aif") || it.endsWith(".alac") ||
                    it.endsWith(".mp2") || it.endsWith(".ac3") || it.endsWith(".caf")
            })
        val sizeBytes = queryFileSize(uri)
        val sizeMb = ((sizeBytes / (1024.0 * 1024.0)) * 100.0).toInt() / 100.0

        var durSec = if (isImg) 6.0f else if (isAudio) 0.0f else 6.0f
        var hasAudio = isAudio
        if (!isImg) {
            val mmr = MediaMetadataRetriever()
            runCatching {
                mmr.setDataSource(this, uri)
                val ms = mmr.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull()
                if (ms != null && ms > 0L) {
                    durSec = ((ms / 1000.0) * 100.0).toInt() / 100f
                }
                val hasAudMeta = mmr.extractMetadata(MediaMetadataRetriever.METADATA_KEY_HAS_AUDIO)
                if (hasAudMeta.equals("yes", ignoreCase = true) || (isAudio && ms != null && ms > 0L)) {
                    hasAudio = true
                }
            }
            runCatching { mmr.release() }
        }

        return JSONObject().apply {
            put("name", name)
            put("uri", uri.toString())
            put("mime", mime)
            put("type", when {
                isImg -> "image"
                isAudio -> "audio"
                else -> "video"
            })
            put("hasAudio", hasAudio)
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

    private fun stopBgmPlayerInternal() {
        runCatching {
            bgmPreviewPlayer?.stop()
        }
        runCatching {
            bgmPreviewPlayer?.release()
        }
        bgmPreviewPlayer = null
        bgmPreviewPlayingUri = null
        jsCall("window.onNativeAudioPreviewState", "false")
    }

    private fun jsCall(fn: String, jsonPayload: String) {
        runOnUiThread {
            webView.evaluateJavascript("$fn($jsonPayload);", null)
        }
    }

    inner class RepostiumBridge {

        @JavascriptInterface
        fun pickGallery() {
            runOnUiThread {
                pickGalleryLauncher.launch(
                    PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageAndVideo)
                )
            }
        }

        @JavascriptInterface
        fun pickFiles() {
            runOnUiThread {
                pickFilesLauncher.launch(arrayOf("video/*", "image/*"))
            }
        }

        @JavascriptInterface
        fun pickAudio() {
            runOnUiThread {
                pickAudioLauncher.launch(arrayOf("audio/*", "application/ogg", "application/x-flac", "application/octet-stream"))
            }
        }

        @JavascriptInterface
        fun pickBannerImage(kind: String) {
            runOnUiThread {
                pendingBannerKind = if (kind == "logo") "logo" else "template"
                pickBannerImageLauncher.launch(arrayOf("image/*"))
            }
        }

        @JavascriptInterface
        fun toggleAudioPreview(uriStr: String, vol: Float) {
            runOnUiThread {
                if (uriStr.isBlank()) {
                    stopBgmPlayerInternal()
                    return@runOnUiThread
                }
                if (bgmPreviewPlayer != null && bgmPreviewPlayingUri == uriStr) {
                    stopBgmPlayerInternal()
                    return@runOnUiThread
                }
                stopBgmPlayerInternal()
                runCatching {
                    val v = vol.coerceIn(0.02f, 1.0f)
                    val mp = MediaPlayer().apply {
                        setDataSource(this@MainActivity, Uri.parse(uriStr))
                        isLooping = true
                        setVolume(v, v)
                        setOnPreparedListener {
                            it.start()
                            jsCall("window.onNativeAudioPreviewState", "true")
                        }
                        setOnErrorListener { _, _, _ ->
                            stopBgmPlayerInternal()
                            true
                        }
                        prepareAsync()
                    }
                    bgmPreviewPlayer = mp
                    bgmPreviewPlayingUri = uriStr
                }.onFailure {
                    stopBgmPlayerInternal()
                }
            }
        }

        @JavascriptInterface
        fun setAudioPreviewVolume(vol: Float) {
            runOnUiThread {
                val v = vol.coerceIn(0.02f, 1.0f)
                runCatching { bgmPreviewPlayer?.setVolume(v, v) }
            }
        }

        @JavascriptInterface
        fun stopAudioPreview() {
            runOnUiThread {
                stopBgmPlayerInternal()
            }
        }

        @JavascriptInterface
        fun pickMedia() {
            pickGallery()
        }

        @JavascriptInterface
        fun loadDeviceMedia() {
            runOnUiThread {
                if (hasAnyMediaReadPermission()) {
                    loadAndPushDeviceMedia()
                } else {
                    mediaPermLauncher.launch(requiredMediaPermissions())
                }
            }
        }

        @JavascriptInterface
        fun readClipboardText(): String {
            return try {
                val cm = getSystemService(android.content.ClipboardManager::class.java)
                val clip = cm?.primaryClip
                if (clip != null && clip.itemCount > 0) {
                    clip.getItemAt(0).coerceToText(this@MainActivity)?.toString() ?: ""
                } else {
                    ""
                }
            } catch (_: Exception) {
                ""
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
                            BitmapFactory.decodeStream(inp)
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
            runOnUiThread { stopBgmPlayerInternal() }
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
                                fitMode = cl.optString("fitMode", "fill"),
                                videoZoom = cl.optDouble("videoZoom", 1.0).toFloat(),
                                panX = cl.optDouble("panX", 0.0).toFloat(),
                                panY = cl.optDouble("panY", 0.0).toFloat(),
                                bgBlur = cl.optDouble("bgBlur", 65.0).toFloat()
                            )
                        )
                    }

                    val bObj = obj.optJSONObject("banner")
                    val bannerStyle = if (bObj != null) {
                        BannerStyle(
                            mode = bObj.optString("mode", "official"),
                            shape = bObj.optString("shape", "classic"),
                            bgColor = bObj.optString("bgColor", "#FED815"),
                            textColor = bObj.optString("textColor", "#0B0D11"),
                            accentColor = bObj.optString("accentColor", "#11141B"),
                            tabBgColor = bObj.optString("tabBgColor", "#0E1117"),
                            tabTextColor = bObj.optString("tabTextColor", "#FFFFFF"),
                            opacity = bObj.optDouble("opacity", 1.0).toFloat(),
                            cornerRadius = bObj.optInt("cornerRadius", 24),
                            brandText = bObj.optString("brandText", "@repostium.id"),
                            showBrand = bObj.optBoolean("showBrand", true),
                            showSourceTab = bObj.optBoolean("showSourceTab", true),
                            brandLogoUri = bObj.optString("brandLogoUri", ""),
                            customTemplateUri = bObj.optString("customTemplateUri", ""),
                            textYOffset = bObj.optInt("textYOffset", 0),
                            fontFamily = bObj.optString("fontFamily", "default")
                        )
                    } else {
                        BannerStyle()
                    }

                    val overlaysArr = obj.optJSONArray("overlays")
                    val overlays = mutableListOf<OverlayItem>()
                    if (overlaysArr != null) {
                        for (i in 0 until overlaysArr.length()) {
                            val ov = overlaysArr.optJSONObject(i) ?: continue
                            val dataUrl = ov.optString("dataUrl", "")
                            val st = ov.optDouble("start", 0.0).toFloat()
                            val en = ov.optDouble("end", 0.0).toFloat()
                            if (dataUrl.isNotEmpty() && en > st + 0.05f) {
                                overlays.add(
                                    OverlayItem(
                                        dataUrl = dataUrl,
                                        start = st,
                                        end = en,
                                        x = ov.optDouble("x", 0.5).toFloat(),
                                        y = ov.optDouble("y", 0.36).toFloat(),
                                        scale = ov.optDouble("scale", 0.42).toFloat(),
                                        opacity = ov.optDouble("opacity", 1.0).toFloat()
                                    )
                                )
                            }
                        }
                    }

                    val req = RenderRequest(
                        slug = obj.optString("slug", "berita_repostium"),
                        source = obj.optString("source", "sc/"),
                        bgmMood = obj.optString("bgmMood", "none"),
                        bgmVolume = obj.optDouble("bgmVolume", 0.22).toFloat(),
                        bgmUri = obj.optString("bgmUri", ""),
                        boxX = obj.optDouble("boxX", 0.0).toFloat(),
                        boxY = obj.optDouble("boxY", 0.864583).toFloat(),
                        boxScale = obj.optDouble("boxScale", 1.0).toFloat(),
                        cards = cards,
                        clips = clips,
                        overlays = overlays,
                        youtubeTitle = obj.optString("youtubeTitle", ""),
                        hashtags = obj.optString("hashtags", "#Repostium #RepostiumMedia"),
                        pinnedComment = obj.optString("pinnedComment", ""),
                        allowOver60 = obj.optBoolean("allowOver60", false),
                        banner = bannerStyle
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
                        },
                        onCanceled = {
                            jsCall("window.onNativeRenderCanceled", "true")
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
