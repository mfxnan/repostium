package id.repostium.studio

import android.content.Context
import android.graphics.Bitmap
import android.opengl.GLES20
import androidx.media3.common.util.GlProgram
import androidx.media3.common.util.GlUtil
import androidx.media3.common.util.Size
import androidx.media3.common.util.UnstableApi
import androidx.media3.effect.BaseGlShaderProgram
import androidx.media3.effect.BitmapOverlay
import androidx.media3.effect.GlEffect
import androidx.media3.effect.GlShaderProgram
import androidx.media3.effect.OverlaySettings

import java.util.Locale
import kotlin.math.max

data class ScheduledCardBitmap(
    val startUs: Long,
    val endUs: Long,
    val bitmap: Bitmap
)

@UnstableApi
class RepostiumVideoCanvasEffect(
    private val fitMode: String = "fill",
    private val zoom: Float = 1.0f,
    private val panX: Float = 0.0f,
    private val panY: Float = 0.0f,
    private val bgBlur: Float = 65f
) : GlEffect {
    override fun toGlShaderProgram(context: Context, useHdr: Boolean): GlShaderProgram {
        return RepostiumVideoCanvasShaderProgram(fitMode, zoom, panX, panY, bgBlur)
    }

    override fun isNoOp(inputWidth: Int, inputHeight: Int): Boolean = false
}

@UnstableApi
private class RepostiumVideoCanvasShaderProgram(
    private val fitMode: String,
    private val zoom: Float,
    private val panX: Float,
    private val panY: Float,
    private val bgBlur: Float
) : BaseGlShaderProgram(false, 1) {

    companion object {
        private const val VERTEX_SHADER = """
            attribute vec4 aFramePosition;
            varying vec2 vTexSamplingCoord;
            void main() {
                gl_Position = aFramePosition;
                vTexSamplingCoord = vec2(aFramePosition.x * 0.5 + 0.5, aFramePosition.y * 0.5 + 0.5);
            }
        """
    }

    private var glProgram: GlProgram? = null
    private var lastW: Int = -1
    private var lastH: Int = -1

    override fun configure(inputWidth: Int, inputHeight: Int): Size {
        if (glProgram == null || inputWidth != lastW || inputHeight != lastH) {
            glProgram?.delete()
            lastW = inputWidth
            lastH = inputHeight

            val outW = RepostiumCardRenderer.OUT_W.toFloat()
            val outH = RepostiumCardRenderer.OUT_H.toFloat()
            val outAr = outW / outH
            val inAr = inputWidth.coerceAtLeast(1).toFloat() / inputHeight.coerceAtLeast(1).toFloat()
            val isFit = fitMode.trim().lowercase(Locale.US) == "fit"
            val zm = zoom.coerceIn(0.35f, 3.0f)
            val px = panX.coerceIn(-0.55f, 0.55f)
            val py = panY.coerceIn(-0.55f, 0.55f)
            val blurRad = if (bgBlur <= 0.5f) 0.0f else (bgBlur.coerceIn(0f, 100f) / 100f) * 0.045f

            val bgScaleX = if (inAr > outAr) (outAr / inAr) else 1.0f
            val bgScaleY = if (inAr > outAr) 1.0f else (inAr / outAr)

            val fgSizeX: Float
            val fgSizeY: Float
            if (isFit) {
                if (inAr > outAr) {
                    fgSizeX = 1.0f * zm
                    fgSizeY = (outAr / inAr) * zm
                } else {
                    fgSizeX = (inAr / outAr) * zm
                    fgSizeY = 1.0f * zm
                }
            } else {
                if (inAr > outAr) {
                    fgSizeX = (inAr / outAr) * zm
                    fgSizeY = 1.0f * zm
                } else {
                    fgSizeX = 1.0f * zm
                    fgSizeY = (outAr / inAr) * zm
                }
            }

            val cx = 0.5f + px
            val cy = 0.5f - py

            val frag = String.format(
                Locale.US,
                """
                precision mediump float;
                uniform sampler2D uTexSampler;
                varying vec2 vTexSamplingCoord;

                void main() {
                    vec2 uv = vTexSamplingCoord;
                    vec2 fgUV = (uv - vec2(%.6f, %.6f)) / vec2(%.6f, %.6f) + vec2(0.5);
                    if (fgUV.x >= 0.0 && fgUV.x <= 1.0 && fgUV.y >= 0.0 && fgUV.y <= 1.0) {
                        gl_FragColor = texture2D(uTexSampler, fgUV);
                        return;
                    }
                    float rad = %.6f;
                    if (rad <= 0.0005) {
                        gl_FragColor = vec4(0.0, 0.0, 0.0, 1.0);
                        return;
                    }
                    vec2 bgUV = (uv - vec2(0.5)) * vec2(%.6f, %.6f) + vec2(0.5);
                    vec2 aspectStep = vec2(rad, rad * 0.5625);
                    vec3 sum = texture2D(uTexSampler, clamp(bgUV, 0.002, 0.998)).rgb * 0.14;
                    for (int k = 0; k < 8; k++) {
                        float ang = float(k) * 0.78539816;
                        vec2 dir1 = vec2(cos(ang), sin(ang));
                        sum += texture2D(uTexSampler, clamp(bgUV + dir1 * aspectStep * 0.48, 0.002, 0.998)).rgb * 0.0625;
                        vec2 dir2 = vec2(cos(ang + 0.392699), sin(ang + 0.392699));
                        sum += texture2D(uTexSampler, clamp(bgUV + dir2 * aspectStep, 0.002, 0.998)).rgb * 0.045;
                    }
                    gl_FragColor = vec4(sum * 0.85, 1.0);
                }
                """.trimIndent(),
                cx, cy, max(0.05f, fgSizeX), max(0.05f, fgSizeY),
                blurRad,
                bgScaleX, bgScaleY
            )

            glProgram = GlProgram(VERTEX_SHADER, frag).apply {
                setBufferAttribute(
                    "aFramePosition",
                    GlUtil.getNormalizedCoordinateBounds(),
                    GlUtil.HOMOGENEOUS_COORDINATE_VECTOR_SIZE
                )
            }
        }
        return Size(RepostiumCardRenderer.OUT_W, RepostiumCardRenderer.OUT_H)
    }

    override fun drawFrame(inputTexId: Int, presentationTimeUs: Long) {
        val program = glProgram ?: return
        program.use()
        program.setSamplerTexIdUniform("uTexSampler", inputTexId, 0)
        program.bindAttributesAndUniforms()
        GLES20.glDrawArrays(GLES20.GL_TRIANGLE_STRIP, 0, 4)
    }

    override fun release() {
        super.release()
        glProgram?.delete()
        glProgram = null
    }
}

@UnstableApi
class RepostiumColorGradeEffect : GlEffect {
    override fun toGlShaderProgram(context: Context, useHdr: Boolean): GlShaderProgram {
        return RepostiumGradeShaderProgram()
    }

    override fun isNoOp(inputWidth: Int, inputHeight: Int): Boolean = false
}

@UnstableApi
private class RepostiumGradeShaderProgram : BaseGlShaderProgram(false, 1) {

    companion object {
        private const val VERTEX_SHADER = """
            attribute vec4 aFramePosition;
            varying vec2 vTexSamplingCoord;
            void main() {
                gl_Position = aFramePosition;
                vTexSamplingCoord = vec2(aFramePosition.x * 0.5 + 0.5, aFramePosition.y * 0.5 + 0.5);
            }
        """

        private const val FRAGMENT_SHADER = """
            precision mediump float;
            uniform sampler2D uTexSampler;
            varying vec2 vTexSamplingCoord;

            void main() {
                vec4 base = texture2D(uTexSampler, vTexSamplingCoord);
                vec3 rgb = clamp((base.rgb - 0.5) * 1.06 + (130.5 / 255.0), 0.0, 1.0);
                float yTop = 1.0 - vTexSamplingCoord.y;
                float vTop = clamp(yTop / 0.14, 0.0, 1.0) * 0.30 + 0.70;
                float vBot = clamp((1.0 - yTop) / 0.28, 0.0, 1.0) * 0.35 + 0.65;
                rgb *= min(vTop, vBot);
                gl_FragColor = vec4(rgb, base.a);
            }
        """
    }

    private var glProgram: GlProgram? = null

    override fun configure(inputWidth: Int, inputHeight: Int): Size {
        if (glProgram == null) {
            glProgram = GlProgram(VERTEX_SHADER, FRAGMENT_SHADER).apply {
                setBufferAttribute(
                    "aFramePosition",
                    GlUtil.getNormalizedCoordinateBounds(),
                    GlUtil.HOMOGENEOUS_COORDINATE_VECTOR_SIZE
                )
            }
        }
        return Size(inputWidth, inputHeight)
    }

    override fun drawFrame(inputTexId: Int, presentationTimeUs: Long) {
        val program = glProgram ?: return
        program.use()
        program.setSamplerTexIdUniform("uTexSampler", inputTexId, 0)
        program.bindAttributesAndUniforms()
        GLES20.glDrawArrays(GLES20.GL_TRIANGLE_STRIP, 0, 4)
    }

    override fun release() {
        super.release()
        glProgram?.delete()
        glProgram = null
    }
}

@UnstableApi
class RepostiumCardOverlay(
    private val schedule: List<ScheduledCardBitmap>,
    private val totalDurUs: Long,
    boxX: Float = 0f,
    boxY: Float = 0.864583f,
    boxScale: Float = 1.0f
) : BitmapOverlay() {

    private val fadeInUs = 250_000L
    private val fadeOutUs = 500_000L

    // Center-anchored placement in OpenGL NDC (-1..+1):
    // boxX: -0.35..+0.35 horizontal offset -> bgX = boxX * 2
    // boxY: 0.10..0.90 top-down fraction of 1920px -> bgY = 1.0 - 2.0 * boxY
    private val scaleClamped = boxScale.coerceIn(0.60f, 1.15f)
    private val bgAnchorX = (boxX.coerceIn(-0.35f, 0.35f)) * 2.0f
    private val bgAnchorY = 1.0f - 2.0f * (boxY.coerceIn(0.10f, 0.90f))

    @Volatile
    private var curOverlayFullFrame: Boolean = false

    override fun getBitmap(presentationTimeUs: Long): Bitmap {
        var chosen = schedule.last().bitmap
        for (item in schedule) {
            if (presentationTimeUs in item.startUs until item.endUs) {
                chosen = item.bitmap
                break
            }
        }
        curOverlayFullFrame = chosen.height >= RepostiumCardRenderer.OUT_H - 100
        return chosen
    }

    override fun getOverlaySettings(presentationTimeUs: Long): OverlaySettings {
        val alpha = when {
            presentationTimeUs < fadeInUs -> (presentationTimeUs.toFloat() / fadeInUs).coerceIn(0f, 1f)
            totalDurUs > fadeOutUs && presentationTimeUs > (totalDurUs - fadeOutUs) ->
                ((totalDurUs - presentationTimeUs).toFloat() / fadeOutUs).coerceIn(0f, 1f)
            else -> 1f
        }
        val useFull = curOverlayFullFrame
        val s = if (useFull) 1f else scaleClamped
        val ax = if (useFull) 0f else bgAnchorX
        val ay = if (useFull) 0f else bgAnchorY
        return OverlaySettings.Builder()
            .setAlphaScale(alpha)
            .setScale(s, s)
            .setBackgroundFrameAnchor(ax, ay)
            .setOverlayFrameAnchor(0f, 0f)
            .build()
    }
}

@UnstableApi
class RepostiumPipOverlay(
    private val bitmap: Bitmap,
    private val startUs: Long,
    private val endUs: Long,
    xFrac: Float = 0.5f,
    yFrac: Float = 0.36f,
    opacity: Float = 1.0f
) : BitmapOverlay() {

    private val emptyBmp: Bitmap = Bitmap.createBitmap(2, 2, Bitmap.Config.ARGB_8888)
    private val bgAnchorX = (xFrac.coerceIn(0.05f, 0.95f) * 2.0f) - 1.0f
    private val bgAnchorY = 1.0f - 2.0f * (yFrac.coerceIn(0.05f, 0.95f))
    private val alphaVal = opacity.coerceIn(0.05f, 1.0f)

    override fun getBitmap(presentationTimeUs: Long): Bitmap {
        return if (presentationTimeUs in startUs..endUs) bitmap else emptyBmp
    }

    override fun getOverlaySettings(presentationTimeUs: Long): OverlaySettings {
        val active = presentationTimeUs in startUs..endUs
        return OverlaySettings.Builder()
            .setAlphaScale(if (active) alphaVal else 0f)
            .setScale(1f, 1f)
            .setBackgroundFrameAnchor(bgAnchorX, bgAnchorY)
            .setOverlayFrameAnchor(0f, 0f)
            .build()
    }
}
