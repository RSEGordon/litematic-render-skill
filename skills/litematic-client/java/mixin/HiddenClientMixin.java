package io.github.rsegordon.litematic_render.mixin;

import net.minecraft.client.Minecraft;
import org.lwjgl.glfw.GLFW;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(Minecraft.class)
abstract class HiddenClientMixin {
    @Redirect(method = "<init>", at = @At(value = "INVOKE", target = "Lorg/lwjgl/glfw/GLFW;glfwShowWindow(J)V"))
    private void lrs$hide(long window) {
        if (GLFW.glfwGetWindowAttrib(window, GLFW.GLFW_VISIBLE) != 0)
            throw new IllegalStateException("Render client window must be hidden");
        System.out.println("LRS GLFW_VISIBLE=0");
    }

    @Inject(method = "isWindowActive", at = @At("HEAD"), cancellable = true)
    private void lrs$focus(CallbackInfoReturnable<Boolean> ci) {
        ci.setReturnValue(true);
    }
}
