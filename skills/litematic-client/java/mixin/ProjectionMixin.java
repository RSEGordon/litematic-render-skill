package io.github.rsegordon.litematic_render.mixin;

import com.pigicial.wikirenderer.render.export.RenderableDispatcher;
import io.github.rsegordon.litematic_render.SparseVolume;
import org.joml.Matrix4f;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

@Mixin(value = RenderableDispatcher.class, remap = false)
abstract class ProjectionMixin {
    @Redirect(method = "drawIntoActiveFramebuffer", at = @At(value = "INVOKE",
            target = "Lorg/joml/Matrix4f;setOrtho(FFFFFFZ)Lorg/joml/Matrix4f;"))
    private static Matrix4f lrs$depth(Matrix4f matrix, float l, float r, float b, float t,
                                      float near, float far, boolean zeroToOne) {
        // A very long model seen end-on may exceed the stock depth interval.
        float depth = SparseVolume.viewDepth;
        return matrix.setOrtho(l, r, b, t, Math.min(near, -depth), Math.max(far, depth), zeroToOne);
    }
}
