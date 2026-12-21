package id.repostium.studio

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.media.MediaMetadataRetriever
import android.media.MediaPlayer
import android.net.Uri
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.provider.OpenableColumns
import android.util.Base64
import android.view.TextureView
import android.view.View
import androidx.core.content.FileProvider
import androidx.media3.common.MediaItem
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.ExoPlayer
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.EventChannel
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel
import io.flutter.plugin.common.StandardMessageCodec
import io.flutter.plugin.platform.PlatformView
import io.flutter.plugin.platform.PlatformViewFactory
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.File

@UnstableApi
class MainActivity : FlutterActivity() {

    companion object {
        private const val METHOD_CHANNEL = "id.repostium.studio/native"
        private const val EVENT_CHANNEL = "id.repostium.studio/events"
        private const val VIDEO_VIEW_TYPE = "repostium/video_preview"
        private const val REQ_PICK_MEDIA = 4101
        private const val REQ_PICK_AUDIO = 4102
        private const val REQ_PICK_OVERLAY = 4103
        private const val REQ_PICK_BANNER = 4104
    }

    private val mainHandler = Handler(Looper.getMainLooper())
    private val ioScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    private lateinit var gpuRenderer: RepostiumGpuRenderer
    private var eventSink: EventChannel.EventSink? = null
    private var pendingResult: MethodChannel.Result? = null
    private var pendingBannerKind: String = "template"

    private var previewPlayer: ExoPlayer? = null
    private var currentPreviewUri: String = ""
    private var bgmPlayer: MediaPlayer? = null

    private var lastRenderedFile: File? = null
    private var lastGalleryUri: Uri? = null

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        gpuRenderer = RepostiumGpuRenderer(applicationContext)

        flutterEngine.platformViewsController.registry.registerViewFactory(
            VIDEO_VIEW_TYPE,
            object : PlatformViewFactory(StandardMessageCodec.INSTANCE) {
                override fun create(context: Context, viewId: Int, args: Any?): PlatformView {
                    val tv = TextureView(context)
                    ensurePreviewPlayer().setVideoTextureView(tv)
                    return object : PlatformView {
                        override fun getView(): View = tv
                        override fun dispose() {
                            previewPlayer?.clearVideoTextureView(tv)
                        }
                    }
                }
            }
        )

        EventChannel(flutterEngine.dartExecutor.binaryMessenger, EVENT_CHANNEL).setStreamHandler(
            object : EventChannel.StreamHandler {
                override fun onListen(arguments: Any?, events: EventChannel.EventSink?) {
                    eventSink = events
                }

                override fun onCancel(arguments: Any?) {
                    eventSink = null
                }
            }
        )

        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, METHOD_CHANNEL)
            .setMethodCallHandler { call, result -> handleMethodCall(call, result) }
    }

    private fun ensurePreviewPlayer(): ExoPlayer {
        val existing = previewPlayer
        if (existing != null) return existing
        return ExoPlayer.Builder(this).build().also { previewPlayer = it }
    }

    private fun emitEvent(type: String, data: Any?) {
        mainHandler.post {
            eventSink?.success(mapOf("type" to type, "data" to data))
        }
    }

    private fun handleMethodCall(call: MethodCall, result: MethodChannel.Result) {
        when (call.method) {
            "pickMedia" -> {
                pendingResult = result
                val intent = if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.TIRAMISU) {
                    Intent(android.provider.MediaStore.ACTION_PICK_IMAGES).apply {
                        putExtra(
                            android.provider.MediaStore.EXTRA_PICK_IMAGES_MAX,
                            android.provider.MediaStore.getPickImagesMaxLimit()
                        )
                    }
                } else {
                    Intent(Intent.ACTION_PICK, android.provider.MediaStore.Video.Media.EXTERNAL_CONTENT_URI).apply {
                        type = "*/*"
                        putExtra(Intent.EXTRA_MIME_TYPES, arrayOf("video/*", "image/*"))
                        putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
                    }
                }
                startActivityForResult(intent, REQ_PICK_MEDIA)
            }

            "pickMediaFiles" -> {
                pendingResult = result
                val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
                    addCategory(Intent.CATEGORY_OPENABLE)
                    type = "*/*"
                    putExtra(Intent.EXTRA_MIME_TYPES, arrayOf("video/*", "image/*"))
                    putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
                    addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION)
                }
                startActivityForResult(intent, REQ_PICK_MEDIA)
            }

            "pickAudio" -> {
                pendingResult = result
                val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply {
                    addCategory(Intent.CATEGORY_OPENABLE)
                    type = "audio/*"
                    addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION)
                }
                startActivityForResult(intent, REQ_PICK_AUDIO)
            }

            "pickOverlayImage" -> {
                pendingResult = result
                val intent = if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.TIRAMISU) {
                    Intent(android.provider.MediaStore.ACTION_PICK_IMAGES).apply {
                        type = "image/*"
                    }
                } else {
                    Intent(Intent.ACTION_PICK, android.provider.MediaStore.Images.Media.EXTERNAL_CONTENT_URI)
                }
                startActivityForResult(intent, REQ_PICK_OVERLAY)
            }

            "pickBannerImage" -> {
                pendingBannerKind = call.argument<String>("kind") ?: "template"
                pendingResult = result
                val intent = if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.TIRAMISU) {
                    Intent(android.provider.MediaStore.ACTION_PICK_IMAGES).apply {
                        type = "image/*"
                    }
                } else {
                    Intent(Intent.ACTION_PICK, android.provider.MediaStore.Images.Media.EXTERNAL_CONTENT_URI)
                }
                startActivityForResult(intent, REQ_PICK_BANNER)
            }

            "videoLoad" -> {
                val uriStr = call.argument<String>("uri") ?: ""
                val sec = call.argument<Double>("sec") ?: 0.0
                val autoplay = call.argument<Boolean>("play") ?: false
                val muted = call.argument<Boolean>("muted") ?: false
                val p = ensurePreviewPlayer()
                if (uriStr.isNotEmpty() && uriStr != currentPreviewUri) {
                    currentPreviewUri = uriStr
                    p.setMediaItem(MediaItem.fromUri(Uri.parse(uriStr)))
                    p.prepare()
                }
                p.volume = if (muted) 0f else 1f
                p.seekTo((sec * 1000.0).toLong().coerceAtLeast(0L))
                p.playWhenReady = autoplay
                result.success(true)
            }

            "videoSeek" -> {
                val sec = call.argument<Double>("sec") ?: 0.0
                previewPlayer?.seekTo((sec * 1000.0).toLong().coerceAtLeast(0L))
                result.success(true)
            }

            "videoPlay" -> {
                val muted = call.argument<Boolean>("muted") ?: false
                previewPlayer?.let {
                    it.volume = if (muted) 0f else 1f
                    it.playWhenReady = true
                }
                result.success(true)
            }

            "videoPause" -> {
                previewPlayer?.playWhenReady = false
                result.success(true)
            }

            "previewAudio" -> {
                val mood = call.argument<String>("mood") ?: "none"
                val uriStr = call.argument<String>("uri") ?: ""
                val vol = (call.argument<Double>("volume") ?: 0.22).toFloat().coerceIn(0f, 1f)
                stopBgmPreview()
                runCatching {
                    val mp = MediaPlayer()
                    if (mood == "custom" && uriStr.isNotEmpty()) {
                        mp.setDataSource(this, Uri.parse(uriStr))
                    } else if (mood != "none" && mood != "custom") {
                        val afd = assets.openFd("sounds/repostium_$mood.m4a")
                        mp.setDataSource(afd.fileDescriptor, afd.startOffset, afd.length)
                        afd.close()
                    } else {
                        mp.release()
                        result.success(false)
                        return
                    }
                    mp.setVolume(vol, vol)
                    mp.isLooping = true
                    mp.prepare()
                    mp.start()
                    bgmPlayer = mp
                    result.success(true)
                }.onFailure {
                    result.success(false)
                }
            }

            "stopAudio" -> {
                stopBgmPreview()
                result.success(true)
            }

            "parseScript" -> {
                val raw = call.argument<String>("raw") ?: ""
                val parsed = RepostiumScriptParser.parseTimestampedScript(raw)
                val cardsList = parsed.cards.map { mapOf("text" to it.text, "dur" to it.dur.toDouble()) }
                result.success(
                    mapOf(
                        "title" to parsed.title,
                        "slug" to parsed.slug,
                        "source" to parsed.source,
                        "cards" to cardsList
                    )
                )
            }

            "detectSource" -> {
                val raw = call.argument<String>("raw") ?: ""
                result.success(RepostiumScriptParser.detectSourceFromText(raw))
            }

            "checkMeta" -> {
                val source = call.argument<String>("source") ?: ""
                val text = call.argument<String>("text") ?: ""
                val issues = RepostiumScriptParser.checkMetaSafety("$source $text").map {
                    mapOf("found" to it.found, "label" to it.label, "suggestion" to it.suggestion)
                }
                result.success(issues)
            }

            "softenMeta" -> {
                val text = call.argument<String>("text") ?: ""
                result.success(RepostiumScriptParser.autoSoftenText(text))
            }

            "startGpuRender" -> {
                val payloadJson = call.argument<String>("payload") ?: "{}"
                startGpuRenderFromJson(payloadJson)
                result.success(true)
            }

            "cancelGpuRender" -> {
                gpuRenderer.cancelCurrent()
                emitEvent("renderCanceled", true)
                result.success(true)
            }

            "shareLastRender" -> {
                val f = lastRenderedFile
                if (f != null && f.exists()) {
                    val uri = FileProvider.getUriForFile(this, "$packageName.fileprovider", f)
                    val share = Intent(Intent.ACTION_SEND).apply {
                        type = "video/mp4"
                        putExtra(Intent.EXTRA_STREAM, uri)
                        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    }
                    startActivity(Intent.createChooser(share, "Bagikan Video Repostium"))
                    result.success(true)
                } else {
                    result.success(false)
                }
            }

            "openLastRender" -> {
                val uri = lastGalleryUri ?: lastRenderedFile?.takeIf { it.exists() }?.let {
                    FileProvider.getUriForFile(this, "$packageName.fileprovider", it)
                }
                if (uri != null) {
                    val view = Intent(Intent.ACTION_VIEW).apply {
                        setDataAndType(uri, "video/mp4")
                        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    }
                    runCatching { startActivity(view) }
                    result.success(true)
                } else {
                    result.success(false)
                }
            }

            "saveDraft" -> {
                val json = call.argument<String>("json") ?: ""
                getSharedPreferences("repostium_flutter", Context.MODE_PRIVATE)
                    .edit().putString("draft_v3", json).apply()
                result.success(true)
            }

            "loadDraft" -> {
                val json = getSharedPreferences("repostium_flutter", Context.MODE_PRIVATE)
                    .getString("draft_v3", "") ?: ""
                result.success(json)
            }

            "getAppVersion" -> {
                val ver = runCatching {
                    @Suppress("DEPRECATION")
                    packageManager.getPackageInfo(packageName, 0).versionName ?: "3.1.2"
                }.getOrDefault("3.1.2")
                result.success(ver)
            }

            "openUrl" -> {
                val url = call.argument<String>("url") ?: ""
                if (url.isNotEmpty()) {
                    runCatching {
                        startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)).apply {
                            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                        })
                    }
                }
                result.success(true)
            }

            "downloadAndInstallApk" -> {
                val url = call.argument<String>("url") ?: ""
                if (url.isEmpty()) {
                    result.success(false)
                    return
                }
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O && !packageManager.canRequestPackageInstalls()) {
                    emitEvent("updateError", "Izinkan 'Pasang aplikasi dari sumber ini' di Pengaturan, lalu ketuk Update lagi.")
                    runCatching {
                        startActivity(
                            Intent(
                                android.provider.Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                                Uri.parse("package:$packageName")
                            ).apply { addFlags(Intent.FLAG_ACTIVITY_NEW_TASK) }
                        )
                    }
                    result.success(false)
                    return
                }
                downloadAndInstallApkAsync(url)
                result.success(true)
            }

            else -> result.notImplemented()
        }
    }

    private fun stopBgmPreview() {
        runCatching {
            bgmPlayer?.stop()
            bgmPlayer?.release()
        }
        bgmPlayer = null
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        val res = pendingResult ?: return
        pendingResult = null
        if (resultCode != Activity.RESULT_OK || data == null) {
            res.success(null)
            return
        }

        when (requestCode) {
            REQ_PICK_MEDIA -> {
                val uris = mutableListOf<Uri>()
                data.clipData?.let { cd ->
                    for (i in 0 until cd.itemCount) cd.getItemAt(i)?.uri?.let { uris.add(it) }
                } ?: data.data?.let { uris.add(it) }

                ioScope.launch {
                    val items = uris.mapNotNull { uri ->
                        runCatching {
                            contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
                        }
                        inspectMediaUri(uri)
                    }
                    mainHandler.post { res.success(items) }
                }
            }

            REQ_PICK_AUDIO -> {
                val uri = data.data ?: run { res.success(null); return }
                runCatching {
                    contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
                }
                ioScope.launch {
                    val name = queryDisplayName(uri)
                    val dur = probeAudioDur(uri)
                    mainHandler.post {
                        res.success(mapOf("name" to name, "uri" to uri.toString(), "dur" to dur))
                    }
                }
            }

            REQ_PICK_OVERLAY, REQ_PICK_BANNER -> {
                val uri = data.data ?: run { res.success(null); return }
                runCatching {
                    contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
                }
                ioScope.launch {
                    val name = queryDisplayName(uri)
                    val dataUrl = encodeImageUriToDataUrl(uri, 900)
                    mainHandler.post {
                        res.success(
                            mapOf(
                                "name" to name,
                                "uri" to uri.toString(),
                                "kind" to pendingBannerKind,
                                "dataUrl" to dataUrl
                            )
                        )
                    }
                }
            }
        }
    }

    private fun inspectMediaUri(uri: Uri): Map<String, Any>? {
        return runCatching {
            val mime = contentResolver.getType(uri) ?: "video/mp4"
            val isImg = mime.startsWith("image/")
            val name = queryDisplayName(uri)
            var dur = if (isImg) 5.0 else 6.0
            var thumbB64 = ""
            if (isImg) {
                thumbB64 = encodeImageUriToDataUrl(uri, 320)
            } else {
                val mmr = MediaMetadataRetriever()
                try {
                    mmr.setDataSource(this, uri)
                    val ms = mmr.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull() ?: 6000L
                    dur = (ms / 1000.0).coerceAtLeast(0.5)
                    val frame = mmr.getFrameAtTime(minOf(500_000L, ms * 500L), MediaMetadataRetriever.OPTION_CLOSEST_SYNC)
                    if (frame != null) {
                        val sc = Bitmap.createScaledBitmap(frame, 180, (180 * frame.height / frame.width.coerceAtLeast(1)).coerceAtLeast(60), true)
                        thumbB64 = bitmapToDataUrl(sc, Bitmap.CompressFormat.JPEG, 72)
                        if (sc !== frame) sc.recycle()
                        frame.recycle()
                    }
                } finally {
                    runCatching { mmr.release() }
                }
            }
            mapOf(
                "name" to name,
                "uri" to uri.toString(),
                "mimeType" to mime,
                "isImage" to isImg,
                "dur" to dur,
                "thumb" to thumbB64
            )
        }.getOrNull()
    }

    private fun queryDisplayName(uri: Uri): String {
        contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
            if (c.moveToFirst()) return c.getString(0) ?: "media"
        }
        return uri.lastPathSegment?.substringAfterLast('/') ?: "media"
    }

    private fun probeAudioDur(uri: Uri): Double {
        return runCatching {
            val mmr = MediaMetadataRetriever()
            try {
                mmr.setDataSource(this, uri)
                val ms = mmr.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull() ?: 0L
                ms / 1000.0
            } finally {
                runCatching { mmr.release() }
            }
        }.getOrDefault(0.0)
    }

    private fun encodeImageUriToDataUrl(uri: Uri, maxDim: Int): String {
        return runCatching {
            val raw = contentResolver.openInputStream(uri)?.use { BitmapFactory.decodeStream(it) } ?: return ""
            val maxSide = maxOf(raw.width, raw.height).coerceAtLeast(1)
            val bmp = if (maxSide > maxDim) {
                val sc = maxDim.toFloat() / maxSide.toFloat()
                Bitmap.createScaledBitmap(raw, (raw.width * sc).toInt().coerceAtLeast(1), (raw.height * sc).toInt().coerceAtLeast(1), true)
            } else raw
            val out = bitmapToDataUrl(bmp, Bitmap.CompressFormat.PNG, 92)
            if (bmp !== raw) bmp.recycle()
            raw.recycle()
            out
        }.getOrDefault("")
    }

    private fun bitmapToDataUrl(bmp: Bitmap, fmt: Bitmap.CompressFormat, quality: Int): String {
        val bos = ByteArrayOutputStream()
        bmp.compress(fmt, quality, bos)
        val prefix = if (fmt == Bitmap.CompressFormat.PNG) "data:image/png;base64," else "data:image/jpeg;base64,"
        return prefix + Base64.encodeToString(bos.toByteArray(), Base64.NO_WRAP)
    }

    private fun startGpuRenderFromJson(payloadJson: String) {
        runCatching {
            val obj = JSONObject(payloadJson)
            val cardsArr = obj.optJSONArray("cards") ?: JSONArray()
            val cards = mutableListOf<CardItem>()
            for (i in 0 until cardsArr.length()) {
                val c = cardsArr.optJSONObject(i) ?: continue
                val txt = c.optString("text", "").trim()
                if (txt.isNotEmpty()) {
                    cards.add(CardItem(text = txt, dur = c.optDouble("dur", 5.0).toFloat(), isTitle = i == 0))
                }
            }

            val clipsArr = obj.optJSONArray("clips") ?: JSONArray()
            val clips = mutableListOf<ClipItem>()
            for (i in 0 until clipsArr.length()) {
                val c = clipsArr.optJSONObject(i) ?: continue
                clips.add(
                    ClipItem(
                        name = c.optString("name", "klip_${i + 1}"),
                        uri = c.optString("uri", ""),
                        mimeType = c.optString("mimeType", "video/mp4"),
                        isImage = c.optBoolean("isImage", false),
                        t0 = c.optDouble("t0", 0.0).toFloat(),
                        t1 = c.optDouble("t1", 5.0).toFloat(),
                        dur = c.optDouble("dur", 5.0).toFloat(),
                        muteAudio = c.optBoolean("muteAudio", false),
                        fitMode = c.optString("fitMode", "fill"),
                        videoZoom = c.optDouble("videoZoom", 1.0).toFloat(),
                        panX = c.optDouble("panX", 0.0).toFloat(),
                        panY = c.optDouble("panY", 0.0).toFloat(),
                        bgBlur = c.optDouble("bgBlur", 65.0).toFloat()
                    )
                )
            }

            val overlaysArr = obj.optJSONArray("overlays") ?: JSONArray()
            val overlays = mutableListOf<OverlayItem>()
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
                            opacity = ov.optDouble("opacity", 1.0).toFloat(),
                            rotation = ov.optDouble("rotation", 0.0).toFloat(),
                            cropLeft = ov.optDouble("cropLeft", 0.0).toFloat(),
                            cropTop = ov.optDouble("cropTop", 0.0).toFloat(),
                            cropRight = ov.optDouble("cropRight", 1.0).toFloat(),
                            cropBottom = ov.optDouble("cropBottom", 1.0).toFloat()
                        )
                    )
                }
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
            } else BannerStyle()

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
                onLog = { msg -> emitEvent("renderLog", msg) },
                onProgress = { pct -> emitEvent("renderProgress", pct) },
                onSuccess = { mp4File, galleryUri, actualDur ->
                    lastRenderedFile = mp4File
                    lastGalleryUri = galleryUri
                    val rawCap = cards.joinToString("\n\n") { it.text }
                    val socialPost = RepostiumScriptParser.compactSocialPost(rawCap, req.hashtags, 500)
                    emitEvent(
                        "renderSuccess",
                        mapOf(
                            "filename" to mp4File.name,
                            "savedPath" to "Movies/Repostium/${mp4File.name}",
                            "duration" to actualDur.toDouble(),
                            "socialPost" to socialPost
                        )
                    )
                },
                onError = { err -> emitEvent("renderError", err) }
            )
        }.onFailure {
            emitEvent("renderError", it.message ?: "Gagal memproses payload render.")
        }
    }

    private fun downloadAndInstallApkAsync(apkUrl: String) {
        Thread {
            try {
                emitEvent("updateProgress", 1)
                val outDir = File(cacheDir, "updates").apply { mkdirs() }
                val outFile = File(outDir, "repostium-update.apk")
                if (outFile.exists()) outFile.delete()

                var currentUrl = apkUrl
                var conn: java.net.HttpURLConnection? = null
                for (hop in 0..5) {
                    val u = java.net.URL(currentUrl)
                    val c = (u.openConnection() as java.net.HttpURLConnection).apply {
                        instanceFollowRedirects = false
                        connectTimeout = 15000
                        readTimeout = 30000
                        setRequestProperty("User-Agent", "RepostiumStudio-Android")
                    }
                    val code = c.responseCode
                    if (code in 300..399) {
                        val loc = c.getHeaderField("Location")
                        c.disconnect()
                        if (loc.isNullOrBlank()) break
                        currentUrl = loc
                    } else {
                        conn = c
                        break
                    }
                }
                val activeConn = conn ?: error("Koneksi unduhan gagal")
                val code = activeConn.responseCode
                if (code !in 200..299) {
                    activeConn.disconnect()
                    error("HTTP $code saat mengunduh APK")
                }
                val total = activeConn.contentLengthLong.coerceAtLeast(1L)
                var downloaded = 0L
                var lastPct = 1
                activeConn.inputStream.use { input ->
                    outFile.outputStream().use { output ->
                        val buf = ByteArray(16 * 1024)
                        while (true) {
                            val n = input.read(buf)
                            if (n < 0) break
                            output.write(buf, 0, n)
                            downloaded += n
                            val pct = ((downloaded * 99) / total).toInt().coerceIn(1, 99)
                            if (pct != lastPct) {
                                lastPct = pct
                                emitEvent("updateProgress", pct)
                            }
                        }
                    }
                }
                activeConn.disconnect()
                emitEvent("updateProgress", 100)

                val apkUri = FileProvider.getUriForFile(this, "$packageName.fileprovider", outFile)
                val installIntent = Intent(Intent.ACTION_VIEW).apply {
                    setDataAndType(apkUri, "application/vnd.android.package-archive")
                    addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                }
                runOnUiThread {
                    startActivity(installIntent)
                    emitEvent("updateReady", true)
                }
            } catch (e: Exception) {
                emitEvent("updateError", e.message ?: "Gagal mengunduh update APK")
            }
        }.start()
    }

    override fun onDestroy() {
        stopBgmPreview()
        previewPlayer?.release()
        previewPlayer = null
        ioScope.cancel()
        super.onDestroy()
    }
}
