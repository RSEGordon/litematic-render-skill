package io.github.rsegordon.litematic_render.mixin;

import com.mojang.blaze3d.pipeline.RenderTarget;
import com.mojang.blaze3d.platform.NativeImage;
import com.mojang.blaze3d.textures.GpuTexture;
import com.pigicial.wikirenderer.render.export.CropData;
import com.pigicial.wikirenderer.render.export.ImageCropper;
import com.pigicial.wikirenderer.render.export.RenderableDispatcher;
import io.github.rsegordon.litematic_render.DepthEdges;
import io.github.rsegordon.litematic_render.SparseVolume;
import org.joml.Matrix4f;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import org.spongepowered.asm.mixin.Unique;

@Mixin(value = RenderableDispatcher.class, remap = false)
abstract class ProjectionMixin {
    @Unique private static float lrs$unitsPerBlock;

    @Inject(method = "cloneColorAttachment", at = @At("HEAD"), require = 0)
    private static void lrs$readDepth(RenderTarget target, CallbackInfoReturnable<GpuTexture> ci) {
        DepthEdges.read(target, lrs$unitsPerBlock);
    }

    @Redirect(method = "lambda$drawIntoImage$2", require = 0, at = @At(value = "INVOKE",
            target = "Lcom/pigicial/wikirenderer/render/export/ImageCropper;getCropData(Lcom/mojang/blaze3d/platform/NativeImage;)Lcom/pigicial/wikirenderer/render/export/CropData;"))
    private static CropData lrs$rememberCrop(NativeImage image) {
        CropData bounds = ImageCropper.getCropData(image);
        DepthEdges.cropped(bounds);
        return bounds;
    }

    @Redirect(method = "drawIntoActiveFramebuffer", at = @At(value = "INVOKE",
            target = "Lorg/joml/Matrix4f;setOrtho(FFFFFFZ)Lorg/joml/Matrix4f;"))
    private static Matrix4f lrs$depth(Matrix4f matrix, float l, float r, float b, float t,
                                      float near, float far, boolean zeroToOne) {
        // A very long model seen end-on may exceed the stock depth interval.
        float depth = SparseVolume.viewDepth;
        matrix.setOrtho(l, r, b, t, Math.min(near, -depth), Math.max(far, depth), zeroToOne);
        lrs$unitsPerBlock = Math.abs(matrix.m22()) * (zeroToOne ? 1 : .5f) * SparseVolume.viewScale;
        return matrix;
    }
}
