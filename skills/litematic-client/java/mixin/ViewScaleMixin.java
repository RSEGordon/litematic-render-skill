package io.github.rsegordon.litematic_render.mixin;

import com.pigicial.wikirenderer.render.area.AreaPropertyBundle;
import io.github.rsegordon.litematic_render.SparseVolume;
import org.joml.Matrix4f;
import org.joml.Matrix4fStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

@Mixin(value = AreaPropertyBundle.class, remap = false)
abstract class ViewScaleMixin {
    // An integer zoom of 2 instead of 1.86 clips a 1001-block projection.
    @Redirect(method = "applyToViewMatrix", at = @At(value = "INVOKE", ordinal = 1,
            target = "Lorg/joml/Matrix4fStack;scale(FFF)Lorg/joml/Matrix4f;"))
    private Matrix4f lrs$exactScale(Matrix4fStack stack, float x, float y, float z) {
        float scale = SparseVolume.viewScale;
        return scale > 0 ? stack.scale(scale, scale, scale) : stack.scale(x, y, z);
    }
}
