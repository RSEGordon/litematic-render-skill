package io.github.rsegordon.litematic_render.mixin;

import com.pigicial.wikirenderer.render.area.MeshWorldOverrides;
import com.pigicial.wikirenderer.render.area.WorldBlockMesh;
import com.pigicial.wikirenderer.render.area.bounds.MeshBounds;
import io.github.rsegordon.litematic_render.SparseVolume;
import net.minecraft.client.multiplayer.ClientLevel;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Restrict the alternate reader and section enumeration to our own mesh. */
@Mixin(value = WorldBlockMesh.class, remap = false)
abstract class SparseMeshMixin {
    @Redirect(method = "<init>", at = @At(value = "NEW",
            target = "com/pigicial/wikirenderer/render/area/MeshWorldOverrides"))
    private MeshWorldOverrides lrs$reader(ClientLevel level, MeshBounds bounds) {
        return bounds instanceof SparseVolume v ? v.reader(level) : new MeshWorldOverrides(level, bounds);
    }

    @Inject(method = "compileMesh", at = @At("HEAD"), cancellable = true)
    private void lrs$compile(CallbackInfo ci) {
        WorldBlockMesh mesh = (WorldBlockMesh) (Object) this;
        if (mesh.bounds instanceof SparseVolume v) {
            v.compile(mesh);
            ci.cancel();
        }
    }

    @Inject(method = "updateBuildingStatus", at = @At("HEAD"), cancellable = true)
    private void lrs$waitForSections(CallbackInfo ci) {
        WorldBlockMesh mesh = (WorldBlockMesh) (Object) this;
        if (mesh.bounds instanceof SparseVolume v && !v.scheduled()) ci.cancel();
    }
}
