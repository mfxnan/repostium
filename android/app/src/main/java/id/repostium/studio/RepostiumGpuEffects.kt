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

data class ScheduledCardBitmap(
    val startUs: Long,
    val endUs: Long,
    val bitmap: Bitmap
)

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
            .setScale(scaleClamped, scaleClamped)
            .setBackgroundFrameAnchor(bgAnchorX, bgAnchorY)
            .setOverlayFrameAnchor(0f, 0f)
            .build()
    }
}
