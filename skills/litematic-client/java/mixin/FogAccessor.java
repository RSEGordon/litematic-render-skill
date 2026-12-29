package io.github.rsegordon.litematic_render.mixin;

import net.minecraft.client.renderer.GameRenderer;
import net.minecraft.client.renderer.fog.FogRenderer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

@Mixin(GameRenderer.class)
public interface FogAccessor {
    @Accessor("fogRenderer") FogRenderer lrs$fog();
}
