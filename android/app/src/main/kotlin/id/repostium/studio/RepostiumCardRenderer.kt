package id.repostium.studio

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.BitmapShader
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.Rect
import android.graphics.RectF
import android.graphics.Shader
import android.graphics.Typeface
import android.net.Uri
import android.text.Layout
import android.text.StaticLayout
import android.text.TextPaint
import kotlin.math.abs
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

class RepostiumCardRenderer(private val context: Context) {

    companion object {
        const val OUT_W = 1080
        const val OUT_H = 1920
        const val BOX_SLICE_TOP = 1400
        const val BOX_SLICE_HEIGHT = OUT_H - BOX_SLICE_TOP // 520px (for builder/strip banners)
        const val NOTICE_HEIGHT = 220

        // Exact coordinates from assets/render_judul.py for new full-frame 1080x1920 template
        private const val TAB_TEXT_X1 = 142f
        private const val TAB_TEXT_X2 = 256f
        private const val TAB_Y1 = 1469f
        private const val TAB_Y2 = 1502f

        private const val TEXT_X1 = 104f
        private const val TEXT_X2 = 976f
        private const val TEXT_Y1 = 1518f
        private const val TEXT_Y2 = 1738f
        private const val MAX_LINES = 5
    }

    private val titleTypeface: Typeface by lazy {
        runCatching {
            Typeface.createFromAsset(context.assets, "fonts/PlusJakartaSans-ExtraBold.ttf")
        }.getOrDefault(Typeface.DEFAULT_BOLD)
    }

    private val titleFontCache = mutableMapOf<String, Typeface>()

    private fun resolveTitleTypeface(fontKey: String): Typeface {
        val k = fontKey.trim().lowercase()
        if (k.isEmpty() || k == "default") return titleTypeface
        titleFontCache[k]?.let { return it }
        val fileName = when (k) {
            "steady" -> "SteadyCapCut-Black.ttf"
            "bebas" -> "BebasNeue-Regular.ttf"
            "anton" -> "Anton-Regular.ttf"
            "oswald" -> "Oswald-Bold.ttf"
            "archivo" -> "ArchivoBlack-Regular.ttf"
            "spartan" -> "LeagueSpartan-Bold.ttf"
            "montserrat" -> "Montserrat-SemiBold.ttf"
            "montserrat_bold" -> "Montserrat-Bold.ttf"
            "sora" -> "Sora-Bold.ttf"
            "space" -> "SpaceGrotesk-Bold.ttf"
            "barlow" -> "BarlowCondensed-Bold.ttf"
            "playfair" -> "PlayfairDisplay-Bold.ttf"
            "inter" -> "Inter-Bold.ttf"
            "inter_reg" -> "Inter-Regular.ttf"
            else -> return titleTypeface
        }
        val tf = runCatching {
            Typeface.createFromAsset(context.assets, "fonts/$fileName")
        }.getOrDefault(titleTypeface)
        titleFontCache[k] = tf
        return tf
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
            if (raw.width != OUT_W || raw.height != OUT_H) {
                Bitmap.createScaledBitmap(raw, OUT_W, OUT_H, true).also {
                    if (it !== raw) raw.recycle()
                }
            } else {
                raw
            }
        }
    }

    private fun parseHexColor(hex: String, alphaScale: Float, fallback: Int): Int {
        val clean = hex.trim()
        val base = runCatching {
            val s = if (clean.startsWith("#")) clean else "#$clean"
            Color.parseColor(s)
        }.getOrDefault(fallback)
        val origA = Color.alpha(base)
        val a = (origA * alphaScale.coerceIn(0f, 1f)).roundToInt().coerceIn(0, 255)
        return Color.argb(a, Color.red(base), Color.green(base), Color.blue(base))
    }

    private fun loadBitmapFromUriOrAsset(raw: String): Bitmap? {
        val s = raw.trim()
        if (s.isEmpty()) return null
        return runCatching {
            when {
                s == "__app_logo__" -> context.assets.open("logo.png").use { BitmapFactory.decodeStream(it) }
                s.startsWith("content://") || s.startsWith("file://") -> {
                    context.contentResolver.openInputStream(Uri.parse(s))?.use { BitmapFactory.decodeStream(it) }
                }
                else -> BitmapFactory.decodeFile(s)
            }
        }.getOrNull()
    }

    private fun drawCircularLogo(canvas: Canvas, logoBmp: Bitmap, cx: Float, cy: Float, size: Float) {
        val scaled = Bitmap.createScaledBitmap(logoBmp, size.roundToInt(), size.roundToInt(), true)
        val shader = BitmapShader(scaled, Shader.TileMode.CLAMP, Shader.TileMode.CLAMP)
        val m = Matrix()
        m.setTranslate(cx - size / 2f, cy - size / 2f)
        shader.setLocalMatrix(m)
        val p = Paint(Paint.ANTI_ALIAS_FLAG).apply { this.shader = shader }
        canvas.drawCircle(cx, cy, size / 2f, p)
        if (scaled !== logoBmp) scaled.recycle()
    }

    private fun drawFooterBrand(
        canvas: Canvas,
        brandText: String,
        textColor: Int,
        cy: Float,
        logoBmp: Bitmap?,
        fontSize: Float = 26f,
        alignRightX: Float? = null
    ) {
        val txt = brandText.trim()
        if (txt.isEmpty() && logoBmp == null) return
        val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            typeface = labelTypeface
            color = textColor
            textSize = fontSize * 1.05f
        }
        val tw = if (txt.isNotEmpty()) paint.measureText(txt) else 0f
        val logoSz = if (logoBmp != null) 34f else 0f
        val gap = if (logoBmp != null && txt.isNotEmpty()) 10f else 0f
        val totalW = logoSz + gap + tw
        val startX = if (alignRightX != null) alignRightX - totalW else (OUT_W - totalW) / 2f
        if (logoBmp != null) {
            drawCircularLogo(canvas, logoBmp, startX + logoSz / 2f, cy, logoSz)
        }
        if (txt.isNotEmpty()) {
            val bounds = Rect()
            paint.getTextBounds("Ag", 0, 2, bounds)
            val ty = cy - (bounds.top + bounds.bottom) / 2f
            canvas.drawText(txt, startX + logoSz + gap, ty, paint)
        }
    }

    private fun drawSourceLabel(
        canvas: Canvas,
        srcRaw: String,
        tabTxtColor: Int,
        x1: Float,
        x2: Float,
        y1: Float,
        y2: Float
    ) {
        val src = srcRaw.trim()
        if (src.isEmpty()) return
        val maxTabW = x2 - x1
        val lblPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            typeface = labelTypeface
            color = tabTxtColor
            textAlign = Paint.Align.LEFT
        }
        var lblSize = 15f
        while (lblSize >= 9f) {
            lblPaint.textSize = lblSize * 1.15f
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
        val tx = x1 + max(0f, (maxTabW - tw) / 2f)
        val ty = (y1 + y2) / 2f - (bounds.top + bounds.bottom) / 2f
        canvas.drawText(drawSrc, tx, ty, lblPaint)
    }

    private fun buildProceduralStrip(sourceLabel: String, banner: BannerStyle, logoBmp: Bitmap?): Bitmap {
        val bmp = Bitmap.createBitmap(OUT_W, BOX_SLICE_HEIGHT, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(bmp)
        val shape = banner.shape.trim().lowercase().ifEmpty { "classic" }
        val opacity = banner.opacity.coerceIn(0.35f, 1.0f)
        val radius = banner.cornerRadius.coerceIn(0, 48).toFloat()

        val bgColor = parseHexColor(banner.bgColor, opacity, Color.rgb(254, 216, 21))
        val textColor = parseHexColor(banner.textColor, 1f, Color.rgb(11, 13, 17))
        val accentColor = parseHexColor(banner.accentColor, 1f, Color.rgb(17, 20, 27))
        val tabBgColor = parseHexColor(banner.tabBgColor, 1f, Color.rgb(14, 17, 23))
        val tabTextColor = parseHexColor(banner.tabTextColor, 1f, Color.WHITE)
        val shadowColor = Color.argb((90 * opacity).roundToInt(), 0, 0, 0)

        val fillP = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.FILL }
        val strokeP = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE }

        val src = sourceLabel.trim()
        val hasSrc = banner.showSourceTab && src.isNotEmpty()
        val hasBrand = banner.showBrand && (banner.brandText.trim().isNotEmpty() || logoBmp != null)

        when (shape) {
            "minimal" -> {
                fillP.color = shadowColor
                canvas.drawRoundRect(RectF(62f, 86f, 1030f, 444f), radius, radius, fillP)
                fillP.color = bgColor
                canvas.drawRoundRect(RectF(56f, 78f, 1024f, 438f), radius, radius, fillP)
                strokeP.color = Color.argb(70, 255, 255, 255)
                strokeP.strokeWidth = 2f
                canvas.drawRoundRect(RectF(56f, 78f, 1024f, 438f), radius, radius, strokeP)
                if (hasSrc) {
                    fillP.color = tabBgColor
                    canvas.drawRoundRect(RectF(88f, 90f, 250f, 126f), 14f, 14f, fillP)
                    fillP.color = accentColor
                    canvas.drawCircle(106f, 108f, 6f, fillP)
                    drawSourceLabel(canvas, src, tabTextColor, 118f, 242f, 90f, 126f)
                }
                if (hasBrand) {
                    val fCol = Color.argb(210, Color.red(textColor), Color.green(textColor), Color.blue(textColor))
                    drawFooterBrand(canvas, banner.brandText, fCol, 396f, logoBmp, 22f)
                }
            }
            "breaking" -> {
                val rb = min(10f, radius)
                fillP.color = shadowColor
                canvas.drawRoundRect(RectF(46f, 56f, 1046f, 476f), rb, rb, fillP)
                fillP.color = bgColor
                canvas.drawRoundRect(RectF(40f, 50f, 1040f, 470f), rb, rb, fillP)
                fillP.color = accentColor
                canvas.drawRect(40f, 50f, 1040f, 62f, fillP)
                canvas.drawRect(40f, 50f, 56f, 470f, fillP)
                if (hasSrc) {
                    fillP.color = tabBgColor
                    canvas.drawRoundRect(RectF(84f, 70f, 252f, 106f), 6f, 6f, fillP)
                    fillP.color = accentColor
                    canvas.drawCircle(104f, 88f, 6f, fillP)
                    drawSourceLabel(canvas, src, tabTextColor, 116f, 244f, 70f, 106f)
                }
                if (hasBrand) {
                    strokeP.color = Color.argb(70, Color.red(textColor), Color.green(textColor), Color.blue(textColor))
                    strokeP.strokeWidth = 2f
                    canvas.drawLine(88f, 366f, 992f, 366f, strokeP)
                    drawFooterBrand(canvas, banner.brandText, textColor, 416f, logoBmp, 25f)
                }
            }
            "pill_ribbon" -> {
                fillP.color = shadowColor
                canvas.drawRoundRect(RectF(46f, 98f, 1046f, 466f), radius, radius, fillP)
                fillP.color = bgColor
                canvas.drawRoundRect(RectF(40f, 92f, 1040f, 460f), radius, radius, fillP)
                strokeP.color = Color.argb(140, Color.red(accentColor), Color.green(accentColor), Color.blue(accentColor))
                strokeP.strokeWidth = 3f
                canvas.drawRoundRect(RectF(40f, 92f, 1040f, 460f), radius, radius, strokeP)
                fillP.color = tabBgColor
                canvas.drawRoundRect(RectF(80f, 48f, 1000f, 104f), 28f, 28f, fillP)
                if (hasSrc) {
                    fillP.color = accentColor
                    canvas.drawCircle(108f, 76f, 6f, fillP)
                    drawSourceLabel(canvas, src, tabTextColor, 122f, 320f, 56f, 96f)
                }
                if (hasBrand) {
                    drawFooterBrand(canvas, banner.brandText, tabTextColor, 76f, logoBmp, 22f, alignRightX = 968f)
                }
            }
            "rounded" -> {
                fillP.color = shadowColor
                canvas.drawRoundRect(RectF(46f, 58f, 1046f, 476f), radius, radius, fillP)
                fillP.color = bgColor
                canvas.drawRoundRect(RectF(40f, 50f, 1040f, 470f), radius, radius, fillP)
                strokeP.color = Color.argb(55, 255, 255, 255)
                strokeP.strokeWidth = 2f
                canvas.drawRoundRect(RectF(40f, 50f, 1040f, 470f), radius, radius, strokeP)
                if (hasSrc) {
                    fillP.color = tabBgColor
                    canvas.drawRoundRect(RectF(86f, 62f, 250f, 98f), 18f, 18f, fillP)
                    fillP.color = accentColor
                    canvas.drawCircle(106f, 80f, 6f, fillP)
                    drawSourceLabel(canvas, src, tabTextColor, 118f, 242f, 62f, 98f)
                }
                if (hasBrand) {
                    strokeP.color = Color.argb(65, Color.red(textColor), Color.green(textColor), Color.blue(textColor))
                    strokeP.strokeWidth = 2f
                    canvas.drawLine(88f, 364f, 992f, 364f, strokeP)
                    drawFooterBrand(canvas, banner.brandText, textColor, 414f, logoBmp, 25f)
                }
            }
            else -> { // classic
                fillP.color = shadowColor
                canvas.drawRoundRect(RectF(46f, 70f, 1045f, 479f), radius, radius, fillP)
                fillP.color = bgColor
                canvas.drawRoundRect(RectF(40f, 62f, 1039f, 473f), radius, radius, fillP)
                strokeP.color = accentColor
                strokeP.strokeWidth = 3f
                canvas.drawRoundRect(RectF(40f, 62f, 1039f, 473f), radius, radius, strokeP)
                if (hasSrc) {
                    fillP.color = tabBgColor
                    canvas.drawRoundRect(RectF(86f, 54f, 248f, 98f), 16f, 16f, fillP)
                    fillP.color = accentColor
                    canvas.drawCircle(106f, 76f, 6f, fillP)
                    drawSourceLabel(canvas, src, tabTextColor, 118f, 240f, 54f, 98f)
                }
                strokeP.color = accentColor
                strokeP.strokeWidth = 5f
                for (sx in listOf(948f, 968f, 988f)) {
                    canvas.drawLine(sx, 92f, sx + 12f, 74f, strokeP)
                }
                if (hasBrand) {
                    strokeP.color = Color.argb(120, Color.red(accentColor), Color.green(accentColor), Color.blue(accentColor))
                    strokeP.strokeWidth = 2f
                    canvas.drawLine(88f, 363f, 992f, 363f, strokeP)
                    drawFooterBrand(canvas, banner.brandText, textColor, 412f, logoBmp, 26f)
                }
            }
        }
        return bmp
    }

    private fun buildCustomPngStrip(sourceLabel: String, banner: BannerStyle, logoBmp: Bitmap?): Bitmap {
        val raw = loadBitmapFromUriOrAsset(banner.customTemplateUri)
            ?: return baseTemplateFull.copy(Bitmap.Config.ARGB_8888, true).also {
                val c = Canvas(it)
                drawSourceLabel(c, sourceLabel, Color.WHITE, TAB_TEXT_X1, TAB_TEXT_X2, TAB_Y1, TAB_Y2)
            }
        val ratioDiff = abs((raw.height.toFloat() / max(1, raw.width)) - (OUT_H.toFloat() / OUT_W))
        val isFullFrame = ratioDiff < 0.22f
        val targetH = if (isFullFrame) OUT_H else BOX_SLICE_HEIGHT
        val strip = if (raw.width == OUT_W && raw.height == targetH) {
            raw.copy(Bitmap.Config.ARGB_8888, true).also { raw.recycle() }
        } else {
            val scaled = Bitmap.createScaledBitmap(raw, OUT_W, targetH, true)
            if (scaled !== raw) raw.recycle()
            if (scaled.config == Bitmap.Config.ARGB_8888 && scaled.isMutable) {
                scaled
            } else {
                scaled.copy(Bitmap.Config.ARGB_8888, true).also { scaled.recycle() }
            }
        }

        val yOff = if (isFullFrame) BOX_SLICE_TOP.toFloat() else 0f
        val canvas = Canvas(strip)
        val src = sourceLabel.trim()
        if (banner.showSourceTab && src.isNotEmpty()) {
            val tabBgColor = parseHexColor(banner.tabBgColor, 0.92f, Color.argb(235, 14, 17, 23))
            val tabTextColor = parseHexColor(banner.tabTextColor, 1f, Color.WHITE)
            val fillP = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = tabBgColor }
            canvas.drawRoundRect(RectF(86f, yOff + 59f, 244f, yOff + 95f), 14f, 14f, fillP)
            drawSourceLabel(canvas, src, tabTextColor, 98f, 234f, yOff + 59f, yOff + 95f)
        }
        if (banner.showBrand && (banner.brandText.trim().isNotEmpty() || logoBmp != null)) {
            val textColor = parseHexColor(banner.textColor, 1f, Color.rgb(11, 13, 17))
            drawFooterBrand(canvas, banner.brandText, textColor, yOff + 412f, logoBmp, 24f)
        }
        return strip
    }

    fun renderCardStrip(text: String, sourceLabel: String, banner: BannerStyle = BannerStyle()): Bitmap {
        val mode = banner.mode.trim().lowercase().ifEmpty { "official" }
        val logoBmp = if (mode != "official" && banner.showBrand) loadBitmapFromUriOrAsset(banner.brandLogoUri) else null

        val bmp = when (mode) {
            "builder" -> buildProceduralStrip(sourceLabel, banner, logoBmp)
            "custom_png" -> buildCustomPngStrip(sourceLabel, banner, logoBmp)
            else -> {
                val out = baseTemplateFull.copy(Bitmap.Config.ARGB_8888, true)
                val canvas = Canvas(out)
                drawSourceLabel(canvas, sourceLabel, Color.WHITE, TAB_TEXT_X1, TAB_TEXT_X2, TAB_Y1, TAB_Y2)
                out
            }
        }
        logoBmp?.recycle()

        val canvas = Canvas(bmp)
        val yShift = if (bmp.height >= OUT_H - 100) 0f else -BOX_SLICE_TOP.toFloat()

        // Centered ALL-CAPS text inside box
        val titleUp = text.trim().uppercase()
        if (titleUp.isNotEmpty()) {
            val offsetY = if (mode == "official") {
                banner.textYOffset.coerceIn(-8, 60).toFloat()
            } else {
                banner.textYOffset.coerceIn(-60, 60).toFloat()
            }
            val shape = banner.shape.trim().lowercase()
            var tx1 = TEXT_X1
            var tx2 = TEXT_X2
            var ty1 = TEXT_Y1 + offsetY
            var ty2 = TEXT_Y2 + offsetY
            if (mode == "official") {
                ty1 = max(TAB_Y2 + 8f, ty1)
            }
            if (mode == "builder") {
                when (shape) {
                    "minimal" -> {
                        tx1 = 92f; tx2 = 988f
                        ty1 = 1542f + offsetY; ty2 = 1756f + offsetY
                    }
                    "pill_ribbon" -> {
                        tx1 = 92f; tx2 = 988f
                        ty1 = 1536f + offsetY; ty2 = 1786f + offsetY
                    }
                    "breaking" -> {
                        tx1 = 96f; tx2 = 992f
                        ty1 = 1522f + offsetY; ty2 = 1750f + offsetY
                    }
                    else -> {
                        tx1 = 92f; tx2 = 988f
                        ty1 = 1518f + offsetY; ty2 = 1746f + offsetY
                    }
                }
            }
            val innerW = (tx2 - tx1).roundToInt()
            val innerH = max(80f, ty2 - ty1)
            val txtColor = if (mode == "official") Color.rgb(11, 13, 17) else parseHexColor(banner.textColor, 1f, Color.rgb(11, 13, 17))

            val tp = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
                typeface = resolveTitleTypeface(banner.fontFamily)
                color = txtColor
            }

            var chosenLayout: StaticLayout? = null
            for (sizePt in 60 downTo 12) {
                tp.textSize = sizePt.toFloat()
                val layout = StaticLayout.Builder
                    .obtain(titleUp, 0, titleUp.length, tp, innerW)
                    .setAlignment(Layout.Alignment.ALIGN_CENTER)
                    .setLineSpacing(0f, 1.08f)
                    .setIncludePad(false)
                    .build()
                val maxL = if (sizePt >= 24) MAX_LINES else 8
                if (layout.lineCount <= maxL && layout.height <= innerH) {
                    chosenLayout = layout
                    break
                }
            }
            val finalLayout = chosenLayout ?: run {
                tp.textSize = 12f
                StaticLayout.Builder
                    .obtain(titleUp, 0, titleUp.length, tp, innerW)
                    .setAlignment(Layout.Alignment.ALIGN_CENTER)
                    .setLineSpacing(0f, 1.04f)
                    .setIncludePad(false)
                    .build()
            }

            val topY = (ty1 + yShift) + max(0f, (innerH - finalLayout.height) / 2f)
            canvas.save()
            canvas.translate(tx1, topY)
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
