// Litematic Render | RSEGordon / Mcoo
package io.github.rsegordon.litematic_render;

import com.pigicial.wikirenderer.render.area.MeshWorldOverrides;
import com.pigicial.wikirenderer.render.area.bounds.SingleCuboidMeshBounds;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.level.block.state.BlockState;

/** A final, read-only cutaway of the same mesh. No pasted blocks are changed. */
class CutawayBounds extends SingleCuboidMeshBounds {
    private final BlockPos lo, hi;
    private final BlockPos.MutableBlockPos probe = new BlockPos.MutableBlockPos();
    private BlockPos best;
    private double score = Double.POSITIVE_INFINITY;
    private volatile boolean open;

    CutawayBounds(BlockPos min, BlockPos max) {
        super(min, max);
        lo = min;
        hi = max;
    }

    @Override public boolean isInBounds(BlockPos p) {
        return super.isInBounds(p) && !removed(p);
    }

    final boolean removed(BlockPos p) {
        return open && p.getX() > best.getX() && p.getZ() > best.getZ();
    }

    boolean findRoom(MeshWorldOverrides world) {
        if (hi.getX()-lo.getX() < 3 || hi.getZ()-lo.getZ() < 3 || hi.getY()-lo.getY() < 4)
            return false;
        scanFloors(world);
        if (best == null) return false;
        System.out.println("LRS_ROOM floorCenter=" + best.subtract(lo).toShortString());
        return true;
    }

    void scanFloors(MeshWorldOverrides world) {
        for (BlockPos p : BlockPos.betweenClosed(lo, hi))
            consider(world, p.getX(), p.getY(), p.getZ());
    }

    void openCorner() {
        open = true;
    }

    // Only search upwards from an actual floor. Prefer a near-central room so
    // that the two exposed sides retain enough of the original silhouette.
    final void consider(MeshWorldOverrides world, int x, int y, int z) {
        if (x <= lo.getX() || x >= hi.getX() || z <= lo.getZ() || z >= hi.getZ()
                || y > hi.getY()-4) return;
        double u = (2.0*x-lo.getX()-hi.getX())/(hi.getX()-lo.getX());
        double v = (2.0*z-lo.getZ()-hi.getZ())/(hi.getZ()-lo.getZ());
        double dist = u*u + v*v + .001*(y-lo.getY())/(hi.getY()-lo.getY());
        if (dist > score || (dist == score && best != null &&
                (x > best.getX() || (x == best.getX() && z >= best.getZ())))) return;
        if (!solid(world, x, y, z) || !world.getBlockState(probe.set(x, y+1, z)).isAir()) return;
        // Test an exact 3x3x3 empty box. A stepped ceiling is allowed.
        for (int i=x-1; i<=x+1; i++) for (int k=z-1; k<=z+1; k++) {
            if (!solid(world, i, y, k)) return;
            int top = y+1;
            while (top <= hi.getY() && world.getBlockState(probe.set(i, top, k)).isAir()) top++;
            if (top < y+4 || top > hi.getY() || !solid(world, i, top, k)) return;
        }
        int sides = 0;
        for (Direction dir : Direction.Plane.HORIZONTAL) {
            int dx = dir.getStepX(), dz = dir.getStepZ(), hits = 0;
            for (int a=-1; a<=1; a++) for (int h=1; h<=3; h++) {
                for (int r=2; r<=49; r++) {
                    int i = x+dx*r+dz*a, k = z+dz*r+dx*a;
                    if (i < lo.getX() || i > hi.getX() || k < lo.getZ() || k > hi.getZ()) break;
                    if (solid(world, i, y+h, k)) { hits++; break; }
                }
            }
            if (hits >= 6) sides++;
        }
        if (sides >= 3) {
            best = new BlockPos(x, y, z);
            score = dist;
        }
    }

    private boolean solid(MeshWorldOverrides world, int x, int y, int z) {
        BlockState s = world.getBlockState(probe.set(x, y, z));
        return !s.isAir() && s.isCollisionShapeFullBlock(world, probe);
    }
}
