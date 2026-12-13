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
import kotlin.math.max
import kotlin.math.min

data class ScheduledCardBitmap(
    val startUs: Long,
    val endUs: Long,
    val bitmap: Bitmap
)

@UnstableApi
class RepostiumGradeAndCensorEffect(
    private val censors: List<CensorBox>,
    private val clipStartUs: Long,
    private val clipDurUs: Long
) : GlEffect {

    override fun toGlShaderProgram(context: Context, useHdr: Boolean): GlShaderProgram {
        return RepostiumShaderProgram(censors, clipStartUs, clipDurUs)
    }

    override fun isNoOp(inputWidth: Int, inputHeight: Int): Boolean = false
}

@UnstableApi
private class RepostiumShaderProgram(
    private val censors: List<CensorBox>,
    private val clipStartUs: Long,
    private val clipDurUs: Long
) : BaseGlShaderProgram(false, 1) {

    companion object {
        private const val MAX_BOXES = 6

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
            uniform vec2 uTexSize;
            uniform float uClipProgress;
            uniform vec4 uBox0;
            uniform vec4 uBox1;
            uniform vec4 uBox2;
            uniform vec4 uBox3;
            uniform vec4 uBox4;
            uniform vec4 uBox5;
            uniform vec3 uRng0;
            uniform vec3 uRng1;
            uniform vec3 uRng2;
            uniform vec3 uRng3;
            uniform vec3 uRng4;
            uniform vec3 uRng5;
            varying vec2 vTexSamplingCoord;

            vec3 sampleCensorMosaic(vec2 uv, float blockPx) {
                vec2 blocks = max(vec2(8.0), uTexSize / max(6.0, blockPx));
                vec2 qUv = (floor(uv * blocks) + 0.5) / blocks;
                vec2 stepUv = (blockPx * 0.45) / uTexSize;
                vec3 acc = vec3(0.0);
                acc += texture2D(uTexSampler, clamp(qUv + vec2(-stepUv.x, -stepUv.y), 0.0, 1.0)).rgb;
                acc += texture2D(uTexSampler, clamp(qUv + vec2(0.0, -stepUv.y), 0.0, 1.0)).rgb;
                acc += texture2D(uTexSampler, clamp(qUv + vec2(stepUv.x, -stepUv.y), 0.0, 1.0)).rgb;
                acc += texture2D(uTexSampler, clamp(qUv + vec2(-stepUv.x, 0.0), 0.0, 1.0)).rgb;
                acc += texture2D(uTexSampler, clamp(qUv, 0.0, 1.0)).rgb;
                acc += texture2D(uTexSampler, clamp(qUv + vec2(stepUv.x, 0.0), 0.0, 1.0)).rgb;
                acc += texture2D(uTexSampler, clamp(qUv + vec2(-stepUv.x, stepUv.y), 0.0, 1.0)).rgb;
                acc += texture2D(uTexSampler, clamp(qUv + vec2(0.0, stepUv.y), 0.0, 1.0)).rgb;
                acc += texture2D(uTexSampler, clamp(qUv + vec2(stepUv.x, stepUv.y), 0.0, 1.0)).rgb;
                return acc / 9.0;
            }

            float evalBoxMask(vec2 uiPos, vec4 r, vec3 rng) {
                if (rng.z <= 1.0 || uClipProgress < rng.x || uClipProgress > rng.y) return 0.0;
                float feather = 0.018;
                float mx = smoothstep(r.x - feather, r.x + feather, uiPos.x) *
                           (1.0 - smoothstep(r.z - feather, r.z + feather, uiPos.x));
                float my = smoothstep(r.y - feather, r.y + feather, uiPos.y) *
                           (1.0 - smoothstep(r.w - feather, r.w + feather, uiPos.y));
                return mx * my;
            }

            void main() {
                vec4 base = texture2D(uTexSampler, vTexSamplingCoord);
                vec3 rgb = base.rgb;

                // Convert OpenGL bottom-left UV (y=0 bottom, y=1 top) to UI top-down coordinates
                float yTop = 1.0 - vTexSamplingCoord.y;
                vec2 uiPos = vec2(vTexSamplingCoord.x, yTop);

                float maxMask = 0.0;
                float chosenBlock = 24.0;
                float m;
                m = evalBoxMask(uiPos, uBox0, uRng0); if (m > maxMask) { maxMask = m; chosenBlock = uRng0.z; }
                m = evalBoxMask(uiPos, uBox1, uRng1); if (m > maxMask) { maxMask = m; chosenBlock = uRng1.z; }
                m = evalBoxMask(uiPos, uBox2, uRng2); if (m > maxMask) { maxMask = m; chosenBlock = uRng2.z; }
                m = evalBoxMask(uiPos, uBox3, uRng3); if (m > maxMask) { maxMask = m; chosenBlock = uRng3.z; }
                m = evalBoxMask(uiPos, uBox4, uRng4); if (m > maxMask) { maxMask = m; chosenBlock = uRng4.z; }
                m = evalBoxMask(uiPos, uBox5, uRng5); if (m > maxMask) { maxMask = m; chosenBlock = uRng5.z; }

                if (maxMask > 0.005) {
                    vec3 cens = sampleCensorMosaic(vTexSamplingCoord, chosenBlock);
                    rgb = mix(rgb, cens, clamp(maxMask, 0.0, 1.0));
                }

                // Repostium contrast + vertical vignette (GPU-side!)
                rgb = clamp((rgb - 0.5) * 1.06 + (130.5 / 255.0), 0.0, 1.0);
                float vTop = clamp(yTop / 0.14, 0.0, 1.0) * 0.30 + 0.70;
                float vBot = clamp((1.0 - yTop) / 0.28, 0.0, 1.0) * 0.35 + 0.65;
                rgb *= min(vTop, vBot);

                gl_FragColor = vec4(rgb, base.a);
            }
        """
    }

    private var glProgram: GlProgram? = null
    private var texWidth = 1080f
    private var texHeight = 1920f
    private val boxes = Array(MAX_BOXES) { floatArrayOf(0f, 0f, 0f, 0f) }
    private val ranges = Array(MAX_BOXES) { floatArrayOf(0f, 0f, 0f) }

    init {
        val count = min(MAX_BOXES, censors.size)
        for (i in 0 until count) {
            val b = censors[i]
            boxes[i] = floatArrayOf(b.x1, b.y1, b.x2, b.y2)
            ranges[i] = floatArrayOf(b.uMin, b.uMax, max(12f, b.mosaicBlock))
        }
    }

    override fun configure(inputWidth: Int, inputHeight: Int): Size {
        texWidth = inputWidth.toFloat()
        texHeight = inputHeight.toFloat()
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
        val u = if (clipDurUs > 0L) {
            ((presentationTimeUs - clipStartUs).toDouble() / clipDurUs.toDouble()).toFloat().coerceIn(0f, 1f)
        } else {
            0f
        }
        program.use()
        program.setSamplerTexIdUniform("uTexSampler", inputTexId, 0)
        program.setFloatsUniform("uTexSize", floatArrayOf(texWidth, texHeight))
        program.setFloatUniform("uClipProgress", u)
        for (i in 0 until MAX_BOXES) {
            program.setFloatsUniform("uBox$i", boxes[i])
            program.setFloatsUniform("uRng$i", ranges[i])
        }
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
    private val totalDurUs: Long
) : BitmapOverlay() {

    private val fadeInUs = 250_000L
    private val fadeOutUs = 500_000L

    override fun getBitmap(presentationTimeUs: Long): Bitmap {
        for (item in schedule) {
            if (presentationTimeUs in item.startUs until item.endUs) {
                return item.bitmap
            }
        }
        return schedule.last().bitmap
    }

    override fun getOverlaySettings(presentationTimeUs: Long): OverlaySettings {
        val alpha = when {
            presentationTimeUs < fadeInUs -> (presentationTimeUs.toFloat() / fadeInUs).coerceIn(0f, 1f)
            totalDurUs > fadeOutUs && presentationTimeUs > (totalDurUs - fadeOutUs) ->
                ((totalDurUs - presentationTimeUs).toFloat() / fadeOutUs).coerceIn(0f, 1f)
            else -> 1f
        }
        return OverlaySettings.Builder()
            .setAlphaScale(alpha)
            .setBackgroundFrameAnchor(0f, -1f)
            .setOverlayFrameAnchor(0f, -1f)
            .build()
    }
}

@UnstableApi
class RepostiumNoticeOverlay(
    private val noticeBitmap: Bitmap,
    private val totalDurUs: Long
) : BitmapOverlay() {

    override fun getBitmap(presentationTimeUs: Long): Bitmap = noticeBitmap

    override fun getOverlaySettings(presentationTimeUs: Long): OverlaySettings {
        val alpha = if (presentationTimeUs in 400_000L..max(1_000_000L, totalDurUs - 600_000L)) 1f else 0f
        return OverlaySettings.Builder()
            .setAlphaScale(alpha)
            .setBackgroundFrameAnchor(0f, 1f)
            .setOverlayFrameAnchor(0f, 1f)
            .build()
    }
}
