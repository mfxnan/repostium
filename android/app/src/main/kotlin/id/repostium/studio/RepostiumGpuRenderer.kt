package id.repostium.studio

import android.content.ContentValues
import android.content.Context
import android.graphics.Bitmap
import android.media.MediaMetadataRetriever
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.os.Handler
import android.os.Looper
import android.provider.MediaStore
import androidx.media3.common.C
import androidx.media3.common.Effect
import androidx.media3.common.MediaItem
import androidx.media3.common.MimeTypes
import androidx.media3.common.audio.AudioProcessor
import androidx.media3.common.audio.BaseAudioProcessor
import androidx.media3.common.util.UnstableApi
import androidx.media3.effect.OverlayEffect
import androidx.media3.effect.Presentation
import androidx.media3.effect.TextureOverlay
import androidx.media3.transformer.Composition
import androidx.media3.transformer.EditedMediaItem
import androidx.media3.transformer.EditedMediaItemSequence
import androidx.media3.transformer.Effects
import androidx.media3.transformer.ExportException
import androidx.media3.transformer.ExportResult
import androidx.media3.transformer.ProgressHolder
import androidx.media3.transformer.Transformer
import com.google.common.collect.ImmutableList
import java.io.File
import java.nio.ByteBuffer
import kotlin.math.max
import kotlin.math.min

@UnstableApi
private class VolumeScaleAudioProcessor(private val gain: Float) : BaseAudioProcessor() {

    private var encoding: Int = C.ENCODING_PCM_16BIT

    override fun onConfigure(inputAudioFormat: AudioProcessor.AudioFormat): AudioProcessor.AudioFormat {
        return when (inputAudioFormat.encoding) {
            C.ENCODING_PCM_16BIT, C.ENCODING_PCM_FLOAT -> {
                encoding = inputAudioFormat.encoding
                inputAudioFormat
            }
            else -> AudioProcessor.AudioFormat.NOT_SET
        }
    }

    override fun queueInput(inputBuffer: ByteBuffer) {
        val remaining = inputBuffer.remaining()
        if (remaining == 0) return
        val out = replaceOutputBuffer(remaining)
        if (encoding == C.ENCODING_PCM_FLOAT) {
            while (inputBuffer.remaining() >= 4) {
                val s = (inputBuffer.float * gain).coerceIn(-1.0f, 1.0f)
                out.putFloat(s)
            }
        } else {
            while (inputBuffer.remaining() >= 2) {
                val s = inputBuffer.short.toFloat() * gain
                val clamped = s.toInt().coerceIn(Short.MIN_VALUE.toInt(), Short.MAX_VALUE.toInt()).toShort()
                out.putShort(clamped)
            }
        }
        out.flip()
    }
}

@UnstableApi
class RepostiumGpuRenderer(private val context: Context) {

    private val mainHandler = Handler(Looper.getMainLooper())
    private val ioExecutor = java.util.concurrent.Executors.newSingleThreadExecutor()
    private val cardRenderer = RepostiumCardRenderer(context)
    private var activeTransformer: Transformer? = null
    private var progressRunnable: Runnable? = null
    private val activeBitmapsToRecycle = mutableListOf<Bitmap>()
    private var activeOutFile: File? = null
    private var activeOnCanceled: (() -> Unit)? = null

    fun cancelCurrent() {
        mainHandler.post {
            progressRunnable?.let { mainHandler.removeCallbacks(it) }
            progressRunnable = null
            runCatching { activeTransformer?.cancel() }
            activeTransformer = null
            activeBitmapsToRecycle.forEach { if (!it.isRecycled) it.recycle() }
            activeBitmapsToRecycle.clear()
            runCatching { activeOutFile?.delete() }
            activeOutFile = null
            val cb = activeOnCanceled
            activeOnCanceled = null
            cb?.invoke()
        }
    }

    fun startRender(
        req: RenderRequest,
        onLog: (String) -> Unit,
        onProgress: (Int) -> Unit,
        onSuccess: (mp4File: File, galleryUri: Uri?, durationSec: Float) -> Unit,
        onError: (String) -> Unit,
        onCanceled: () -> Unit = {}
    ) {
        mainHandler.post {
            runCatching {
                startOnMainLooper(req, onLog, onProgress, onSuccess, onError, onCanceled)
            }.onFailure { err ->
                onError(err.message ?: err.toString())
            }
        }
    }

    private fun startOnMainLooper(
        req: RenderRequest,
        onLog: (String) -> Unit,
        onProgress: (Int) -> Unit,
        onSuccess: (mp4File: File, galleryUri: Uri?, durationSec: Float) -> Unit,
        onError: (String) -> Unit,
        onCanceled: () -> Unit
    ) {
        if (req.clips.isEmpty()) {
            onError("Tambahkan minimal 1 klip video/foto terlebih dahulu.")
            return
        }
        if (req.cards.isEmpty()) {
            onError("Tambahkan minimal 1 kartu teks berita.")
            return
        }

        // Probe actual duration of every video clip so Media3 ClippingConfiguration NEVER exceeds source bounds
        val probedPlan = req.clips.map { clip ->
            if (clip.isImage) {
                val d = max(0.5f, clip.dur)
                clip.copy(t0 = 0f, t1 = d, dur = d)
            } else {
                val actualSec = probeUriDurationSec(Uri.parse(clip.uri))
                if (actualSec != null && actualSec > 0.25f) {
                    val safeT0 = clip.t0.coerceIn(0f, max(0f, actualSec - 0.30f))
                    val rawT1 = if (clip.t1 > safeT0 + 0.20f) clip.t1 else (safeT0 + max(0.30f, clip.dur))
                    val safeT1 = rawT1.coerceIn(safeT0 + 0.25f, actualSec)
                    val safeDur = max(0.25f, safeT1 - safeT0)
                    clip.copy(t0 = safeT0, t1 = safeT1, dur = safeDur)
                } else {
                    val safeT0 = max(0f, clip.t0)
                    val safeDur = max(0.5f, clip.dur)
                    clip.copy(t0 = safeT0, t1 = safeT0 + safeDur, dur = safeDur)
                }
            }
        }.toMutableList()

        // Normalize & cap timeline strictly <= 59.8s ONLY when allowOver60 is false
        var totalDurSec = probedPlan.sumOf { it.dur.toDouble() }.toFloat()
        if (!req.allowOver60 && totalDurSec > 59.8f) {
            val scale = 59.5f / totalDurSec
            for (i in probedPlan.indices) {
                val c = probedPlan[i]
                val newDur = max(0.5f, c.dur * scale)
                probedPlan[i] = c.copy(dur = newDur, t1 = c.t0 + newDur)
            }
            totalDurSec = probedPlan.sumOf { it.dur.toDouble() }.toFloat()
        }
        val plan = probedPlan
        val totalDurUs = max(500_000L, (totalDurSec * 1_000_000f).toLong())

        if (activeTransformer != null) {
            onError("Render sebelumnya masih berjalan. Tekan Batal terlebih dahulu.")
            return
        }

        onLog("=== Repostium GPU Render (MediaCodec + OpenGL ES): ${req.slug} ===")
        onLog(
            "Durasi: ${"%.2f".format(totalDurSec)}s${if (req.allowOver60) " (bebas >60s)" else ""} | Klip: ${plan.size} | Kartu: ${req.cards.size} | " +
                "Posisi Box: Y=${(req.boxY * 100).toInt()}% Skala=${(req.boxScale * 100).toInt()}%"
        )
        onLog("[1/2] Menyiapkan overlay banner (mode: ${req.banner.mode})...")

        activeBitmapsToRecycle.forEach { if (!it.isRecycled) it.recycle() }
        activeBitmapsToRecycle.clear()
        val schedule = buildCardSchedule(req.cards, req.source, totalDurUs, activeBitmapsToRecycle, req.banner)
        val overlays = mutableListOf<TextureOverlay>()
        for (ov in req.overlays) {
            val comma = ov.dataUrl.indexOf(',')
            val b64 = if (comma >= 0) ov.dataUrl.substring(comma + 1) else ov.dataUrl
            val decoded = runCatching {
                val bytes = android.util.Base64.decode(b64, android.util.Base64.DEFAULT)
                android.graphics.BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
            }.getOrNull() ?: continue

            val cl = ov.cropLeft.coerceIn(0f, 0.85f)
            val ct = ov.cropTop.coerceIn(0f, 0.85f)
            val cr = ov.cropRight.coerceIn(cl + 0.15f, 1.0f)
            val cb = ov.cropBottom.coerceIn(ct + 0.15f, 1.0f)
            val srcBmp = if (cl > 0.005f || ct > 0.005f || cr < 0.995f || cb < 0.995f) {
                val cx = (cl * decoded.width).toInt().coerceIn(0, max(0, decoded.width - 2))
                val cy = (ct * decoded.height).toInt().coerceIn(0, max(0, decoded.height - 2))
                val cw = ((cr - cl) * decoded.width).toInt().coerceIn(2, decoded.width - cx)
                val ch = ((cb - ct) * decoded.height).toInt().coerceIn(2, decoded.height - cy)
                Bitmap.createBitmap(decoded, cx, cy, cw, ch).also {
                    if (it !== decoded) decoded.recycle()
                }
            } else {
                decoded
            }

            val targetW = (RepostiumCardRenderer.OUT_W * ov.scale.coerceIn(0.10f, 0.95f)).toInt().coerceAtLeast(32)
            val aspect = srcBmp.height.toFloat() / srcBmp.width.coerceAtLeast(1).toFloat()
            val targetH = (targetW * aspect).toInt().coerceAtLeast(32)
            val scaled = Bitmap.createScaledBitmap(srcBmp, targetW, targetH, true)
            if (scaled !== srcBmp) srcBmp.recycle()

            val finalBmp = if (kotlin.math.abs(ov.rotation) > 0.25f) {
                val mat = android.graphics.Matrix().apply { postRotate(ov.rotation) }
                Bitmap.createBitmap(scaled, 0, 0, scaled.width, scaled.height, mat, true).also {
                    if (it !== scaled) scaled.recycle()
                }
            } else {
                scaled
            }

            activeBitmapsToRecycle.add(finalBmp)
            overlays.add(
                RepostiumPipOverlay(
                    bitmap = finalBmp,
                    startUs = max(0L, (ov.start * 1_000_000f).toLong()),
                    endUs = max(100_000L, (ov.end * 1_000_000f).toLong()),
                    xFrac = ov.x,
                    yFrac = ov.y,
                    opacity = ov.opacity
                )
            )
        }
        overlays.add(
            RepostiumCardOverlay(
                schedule = schedule,
                totalDurUs = totalDurUs,
                boxX = req.boxX,
                boxY = req.boxY,
                boxScale = req.boxScale
            )
        )
        val overlayEffect = OverlayEffect(ImmutableList.copyOf(overlays))

        onLog("[2/2] Menjalankan hardware GPU pipeline (1080x1920 H.264 MediaCodec)...")

        // Primary sequence (video/images + original audio)
        val primaryItems = plan.map { clip ->
            val clipUri = Uri.parse(clip.uri)
            val miBuilder = MediaItem.Builder().setUri(clipUri)
            if (clip.isImage) {
                miBuilder.setImageDurationMs(max(500L, (clip.dur * 1000f).toLong()))
            } else {
                val actualMs = probeUriDurationSec(clipUri)?.let { (it * 1000f).toLong() }
                val startMs = max(0L, (clip.t0 * 1000f).toLong())
                val rawEndMs = max(startMs + 250L, (clip.t1 * 1000f).toLong())
                val endMs = if (actualMs != null && actualMs > 250L) min(rawEndMs, actualMs) else rawEndMs
                // Skip ClippingConfiguration when playing the entire file to avoid Media3 EOF boundary errors
                val isFullFile = actualMs != null && startMs <= 30L && endMs >= actualMs - 80L
                if (!isFullFile && endMs > startMs + 200L) {
                    miBuilder.setClippingConfiguration(
                        MediaItem.ClippingConfiguration.Builder()
                            .setStartPositionMs(startMs)
                            .setEndPositionMs(endMs)
                            .build()
                    )
                }
            }

            val videoEffects = listOf<Effect>(
                RepostiumVideoCanvasEffect(
                    fitMode = clip.fitMode,
                    zoom = clip.videoZoom,
                    panX = clip.panX,
                    panY = clip.panY,
                    bgBlur = clip.bgBlur
                ),
                RepostiumColorGradeEffect(),
                overlayEffect
            )

            val editedBuilder = EditedMediaItem.Builder(miBuilder.build())
                .setEffects(Effects(emptyList(), videoEffects))
            if (clip.isImage) {
                editedBuilder.setFrameRate(30)
            }
            if (clip.muteAudio) {
                editedBuilder.setRemoveAudio(true)
            }
            editedBuilder.build()
        }

        val sequences = mutableListOf(EditedMediaItemSequence(primaryItems))

        // Optional BGM sequence looping seamlessly under original clip audio
        var hasBgm = false
        val mood = req.bgmMood.trim().lowercase()
        val customUriStr = req.bgmUri.trim()
        if (req.bgmVolume > 0.005f) {
            val bgmUri: Uri? = when {
                mood == "custom" && customUriStr.isNotEmpty() -> Uri.parse(customUriStr)
                mood.isNotEmpty() && mood != "none" && mood != "custom" -> {
                    val assetRel = "sounds/repostium_${mood}.m4a"
                    val assetExists = runCatching {
                        context.assets.open(assetRel).close()
                        true
                    }.getOrDefault(false)
                    if (assetExists) {
                        Uri.parse("asset:///$assetRel")
                    } else {
                        onLog("Peringatan: asset backsound $assetRel tidak ditemukan, lanjut tanpa BGM.")
                        null
                    }
                }
                else -> null
            }
            if (bgmUri != null) {
                val bgmItem = MediaItem.Builder().setUri(bgmUri).build()
                val vol = min(1.0f, max(0.02f, req.bgmVolume))
                val bgmEdited = EditedMediaItem.Builder(bgmItem)
                    .setRemoveVideo(true)
                    .setEffects(Effects(listOf<AudioProcessor>(VolumeScaleAudioProcessor(vol)), emptyList()))
                    .build()
                sequences.add(EditedMediaItemSequence(listOf(bgmEdited), true))
                hasBgm = true
                onLog("Backsound aktif: ${if (mood == "custom") "Audio Custom" else mood} (${(vol * 100).toInt()}%)")
            }
        }

        // Force audio track when mixing images/muted clips with BGM or video clips so Media3 never drops audio or fails
        val needsForceAudio = hasBgm || (plan.size > 1 && plan.any { it.isImage || it.muteAudio })
        val composition = Composition.Builder(sequences)
            .experimentalSetForceAudioTrack(needsForceAudio)
            .build()

        val outDir = File(context.cacheDir, "renders").apply { mkdirs() }
        // Clean stale cached renders so internal storage never bloats across renders
        outDir.listFiles()?.forEach { runCatching { it.delete() } }
        val safeSlug = req.slug.replace(Regex("[^a-zA-Z0-9_-]"), "_").ifEmpty { "berita_repostium" }
        val outFile = File(outDir, "repostium_${safeSlug}_final.mp4")
        activeOutFile = outFile
        activeOnCanceled = onCanceled

        val progressHolder = ProgressHolder()
        val transformer = Transformer.Builder(context)
            .setVideoMimeType(MimeTypes.VIDEO_H264)
            .setAudioMimeType(MimeTypes.AUDIO_AAC)
            .addListener(object : Transformer.Listener {
                override fun onCompleted(composition: Composition, exportResult: ExportResult) {
                    progressRunnable?.let { mainHandler.removeCallbacks(it) }
                    progressRunnable = null
                    activeTransformer = null
                    activeOnCanceled = null
                    activeBitmapsToRecycle.forEach { if (!it.isRecycled) it.recycle() }
                    activeBitmapsToRecycle.clear()

                    onLog("Menyimpan video ke Galeri (Movies/Repostium)...")
                    ioExecutor.execute {
                        val actualDur = probeDurationSec(outFile, totalDurSec)
                        val galleryUri = saveToPublicMovies(outFile, outFile.name)
                        mainHandler.post {
                            onProgress(100)
                            onLog("SELESAI GPU Render (${"%.2f".format(actualDur)}s) -> Movies/Repostium/${outFile.name}")
                            onSuccess(outFile, galleryUri, actualDur)
                        }
                    }
                }

                override fun onError(
                    composition: Composition,
                    exportResult: ExportResult,
                    exportException: ExportException
                ) {
                    progressRunnable?.let { mainHandler.removeCallbacks(it) }
                    progressRunnable = null
                    activeTransformer = null
                    activeOnCanceled = null
                    activeBitmapsToRecycle.forEach { if (!it.isRecycled) it.recycle() }
                    activeBitmapsToRecycle.clear()
                    runCatching { outFile.delete() }
                    activeOutFile = null
                    onError("GPU Export gagal: ${exportException.errorCodeName} - ${exportException.message}")
                }
            })
            .build()

        activeTransformer = transformer
        transformer.start(composition, outFile.absolutePath)

        val poll = object : Runnable {
            override fun run() {
                val t = activeTransformer ?: return
                val state = t.getProgress(progressHolder)
                if (state == Transformer.PROGRESS_STATE_AVAILABLE) {
                    onProgress(progressHolder.progress.coerceIn(0, 99))
                }
                mainHandler.postDelayed(this, 220L)
            }
        }
        progressRunnable = poll
        mainHandler.postDelayed(poll, 220L)
    }

    private fun buildCardSchedule(
        cards: List<CardItem>,
        sourceLabel: String,
        totalDurUs: Long,
        recycleList: MutableList<Bitmap>,
        banner: BannerStyle
    ): List<ScheduledCardBitmap> {
        if (cards.size == 1) {
            val bmp = cardRenderer.renderCardStrip(cards[0].text, sourceLabel, banner)
            recycleList.add(bmp)
            return listOf(ScheduledCardBitmap(0L, totalDurUs + 1_000_000L, bmp))
        }

        val totalSec = max(0.5f, totalDurUs / 1_000_000f)
        val allRawSum = cards.sumOf { max(0.5f, it.dur).toDouble() }.toFloat().coerceAtLeast(0.5f)
        val c1Raw = max(0.5f, cards[0].dur)
        val c1Dur = if (totalSec > c1Raw + 1.0f) {
            c1Raw
        } else {
            min(c1Raw, max(0.3f, totalSec * (c1Raw / allRawSum)))
        }.coerceAtMost(max(0.2f, totalSec - 0.2f))
        val c1EndUs = max(100_000L, (c1Dur * 1_000_000f).toLong())

        val result = mutableListOf<ScheduledCardBitmap>()
        val bmp0 = cardRenderer.renderCardStrip(cards[0].text, sourceLabel, banner)
        recycleList.add(bmp0)
        result.add(ScheduledCardBitmap(0L, c1EndUs, bmp0))

        val rest = cards.drop(1)
        val remVideoSec = max(0.2f, totalSec - c1Dur)
        val restRawSum = rest.sumOf { max(0.5f, it.dur).toDouble() }.toFloat().coerceAtLeast(1e-4f)
        val restScale = remVideoSec / restRawSum

        var curUs = c1EndUs
        for (idx in rest.indices) {
            val card = rest[idx]
            val segUs = max(100_000L, (max(0.5f, card.dur) * restScale * 1_000_000f).toLong())
            val endUs = if (idx == rest.lastIndex) max(curUs + 100_000L, totalDurUs + 1_000_000L) else (curUs + segUs)
            val bmp = cardRenderer.renderCardStrip(card.text, sourceLabel, banner)
            recycleList.add(bmp)
            result.add(ScheduledCardBitmap(curUs, endUs, bmp))
            curUs = endUs
        }
        return result
    }

    private fun probeUriDurationSec(uri: Uri): Float? {
        return runCatching {
            val mmr = MediaMetadataRetriever()
            try {
                mmr.setDataSource(context, uri)
                val ms = mmr.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull()
                if (ms != null && ms > 0L) ms / 1000f else null
            } finally {
                runCatching { mmr.release() }
            }
        }.getOrNull()
    }

    private fun probeDurationSec(file: File, fallback: Float): Float {
        return runCatching {
            val mmr = MediaMetadataRetriever()
            mmr.setDataSource(file.absolutePath)
            val ms = mmr.extractMetadata(MediaMetadataRetriever.METADATA_KEY_DURATION)?.toLongOrNull()
            mmr.release()
            if (ms != null && ms > 0) ms / 1000f else fallback
        }.getOrDefault(fallback)
    }

    private fun saveToPublicMovies(srcFile: File, displayName: String): Uri? {
        return runCatching {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                val values = ContentValues().apply {
                    put(MediaStore.Video.Media.DISPLAY_NAME, displayName)
                    put(MediaStore.Video.Media.MIME_TYPE, "video/mp4")
                    put(MediaStore.Video.Media.RELATIVE_PATH, "${Environment.DIRECTORY_MOVIES}/Repostium")
                    put(MediaStore.Video.Media.IS_PENDING, 1)
                }
                val resolver = context.contentResolver
                val uri = resolver.insert(MediaStore.Video.Media.EXTERNAL_CONTENT_URI, values) ?: return null
                resolver.openOutputStream(uri)?.use { out ->
                    srcFile.inputStream().use { inp -> inp.copyTo(out) }
                }
                values.clear()
                values.put(MediaStore.Video.Media.IS_PENDING, 0)
                resolver.update(uri, values, null, null)
                uri
            } else {
                @Suppress("DEPRECATION")
                val dir = File(
                    Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_MOVIES),
                    "Repostium"
                ).apply { mkdirs() }
                val dst = File(dir, displayName)
                srcFile.copyTo(dst, overwrite = true)
                Uri.fromFile(dst)
            }
        }.getOrNull()
    }
}
