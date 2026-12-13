package id.repostium.studio

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Rect
import android.graphics.Typeface
import android.text.Layout
import android.text.StaticLayout
import android.text.TextPaint
import kotlin.math.max
import kotlin.math.roundToInt

class RepostiumCardRenderer(private val context: Context) {

    companion object {
        const val OUT_W = 1080
        const val OUT_H = 1920
        const val BOX_SLICE_TOP = 1400
        const val BOX_SLICE_HEIGHT = OUT_H - BOX_SLICE_TOP // 520px
        const val NOTICE_HEIGHT = 220

        // Exact coordinates from assets/render_judul.py for 1080x1920
        private const val TAB_TEXT_X1 = 118f
        private const val TAB_TEXT_X2 = 237f
        private const val TAB_Y1 = 1459f
        private const val TAB_Y2 = 1495f

        private const val TEXT_X1 = 88f
        private const val TEXT_X2 = 992f
        private const val TEXT_Y1 = 1516f
        private const val TEXT_Y2 = 1744f
        private const val MAX_LINES = 5
    }

    private val titleTypeface: Typeface by lazy {
        runCatching {
            Typeface.createFromAsset(context.assets, "fonts/PlusJakartaSans-ExtraBold.ttf")
        }.getOrDefault(Typeface.DEFAULT_BOLD)
    }

    private val labelTypeface: Typeface by lazy {
        runCatching {
            Typeface.createFromAsset(context.assets, "fonts/NotoSans-Bold.ttf")
        }.getOrDefault(Typeface.DEFAULT_BOLD)
    }

    private val baseTemplateFull: Bitmap by lazy {
        context.assets.open("repostium_textbox.png").use { stream ->
            val raw = BitmapFactory.decodeStream(stream)
                ?: error("Template assets/repostium_textbox.png gagal dimuat")
            val scaled = if (raw.width != OUT_W || raw.height != OUT_H) {
                Bitmap.createScaledBitmap(raw, OUT_W, OUT_H, true).also {
                    if (it !== raw) raw.recycle()
                }
            } else {
                raw
            }
            val cropped = Bitmap.createBitmap(scaled, 0, BOX_SLICE_TOP, OUT_W, BOX_SLICE_HEIGHT)
            if (cropped !== scaled) scaled.recycle()
            cropped
        }
    }

    fun renderCardStrip(text: String, sourceLabel: String): Bitmap {
        val bmp = baseTemplateFull.copy(Bitmap.Config.ARGB_8888, true)
        val canvas = Canvas(bmp)
        val yShift = -BOX_SLICE_TOP.toFloat()

        // 1. Source label in dark tab (y shifted by -BOX_SLICE_TOP)
        val src = sourceLabel.trim()
        if (src.isNotEmpty()) {
            val maxTabW = TAB_TEXT_X2 - TAB_TEXT_X1
            val lblPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                typeface = labelTypeface
                color = Color.WHITE
                textAlign = Paint.Align.LEFT
            }
            var lblSize = 15f
            while (lblSize >= 9f) {
                lblPaint.textSize = lblSize * 1.15f // Android sp/px match to PIL FreeType pt scale
                if (lblPaint.measureText(src) <= maxTabW) break
                lblSize -= 1f
            }
            var drawSrc = src
            while (lblPaint.measureText(drawSrc) > maxTabW && drawSrc.length > 4) {
                drawSrc = drawSrc.dropLast(2) + "…"
            }
            val tw = lblPaint.measureText(drawSrc)
            val bounds = Rect()
            lblPaint.getTextBounds("Ag", 0, 2, bounds)
            val tx = TAB_TEXT_X1 + max(0f, (maxTabW - tw) / 2f)
            val tabCenterY = ((TAB_Y1 + TAB_Y2) / 2f) + yShift
            val ty = tabCenterY - (bounds.top + bounds.bottom) / 2f
            canvas.drawText(drawSrc, tx, ty, lblPaint)
        }

        // 2. Centered ALL-CAPS text inside yellow box
        val titleUp = text.trim().uppercase()
        if (titleUp.isNotEmpty()) {
            val innerW = (TEXT_X2 - TEXT_X1).roundToInt()
            val innerH = TEXT_Y2 - TEXT_Y1

            val tp = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
                typeface = titleTypeface
                color = Color.rgb(11, 13, 17)
            }

            var chosenLayout: StaticLayout? = null
            for (sizePt in 60 downTo 24) {
                tp.textSize = sizePt.toFloat() * 1.12f
                val layout = StaticLayout.Builder
                    .obtain(titleUp, 0, titleUp.length, tp, innerW)
                    .setAlignment(Layout.Alignment.ALIGN_CENTER)
                    .setLineSpacing(0f, 1.08f)
                    .setIncludePad(false)
                    .build()
                if (layout.lineCount <= MAX_LINES && layout.height <= innerH) {
                    chosenLayout = layout
                    break
                }
            }
            val finalLayout = chosenLayout ?: run {
                tp.textSize = 24f
                StaticLayout.Builder
                    .obtain(titleUp, 0, titleUp.length, tp, innerW)
                    .setAlignment(Layout.Alignment.ALIGN_CENTER)
                    .setLineSpacing(0f, 1.05f)
                    .setIncludePad(false)
                    .build()
            }

            val topY = (TEXT_Y1 + yShift) + max(0f, (innerH - finalLayout.height) / 2f)
            canvas.save()
            canvas.translate(TEXT_X1, topY)
            finalLayout.draw(canvas)
            canvas.restore()
        }

        return bmp
    }

    fun renderNoticeStrip(text: String): Bitmap? {
        val clean = text.trim()
        if (clean.isEmpty()) return null
        val bmp = Bitmap.createBitmap(OUT_W, NOTICE_HEIGHT, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(bmp)
        val fillPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            typeface = labelTypeface
            textSize = 25f
            color = Color.argb(215, 255, 255, 255)
            textAlign = Paint.Align.CENTER
        }
        val strokePaint = Paint(fillPaint).apply {
            style = Paint.Style.STROKE
            strokeWidth = 5f
            color = Color.argb(165, 0, 0, 0)
        }
        val cx = OUT_W / 2f
        val cy = 165f
        canvas.drawText(clean, cx, cy, strokePaint)
        canvas.drawText(clean, cx, cy, fillPaint)
        return bmp
    }
}
