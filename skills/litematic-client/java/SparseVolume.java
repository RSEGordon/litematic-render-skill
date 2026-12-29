// Litematic Render | RSEGordon / Mcoo
package io.github.rsegordon.litematic_render;

import com.pigicial.wikirenderer.render.area.MeshRenderSection;
import com.pigicial.wikirenderer.render.area.MeshWorldOverrides;
import com.pigicial.wikirenderer.render.area.WorldBlockMesh;
import it.unimi.dsi.fastutil.longs.Long2ObjectOpenHashMap;
import it.unimi.dsi.fastutil.shorts.Short2ObjectOpenHashMap;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.core.BlockPos;
import net.minecraft.core.SectionPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.item.Item;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.EntityBlock;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.material.FluidState;

import java.util.List;
import java.util.Map;
import java.util.function.Consumer;

/**
 * Immutable during mesh compilation. WikiRenderer 2.5.3 divides the model into
 * 32^3 sections. Only occupied cells and sections are retained. No writes to
 * client chunks, no dependency on the integrated server's view distance.
 */
public final class SparseVolume extends CutawayBounds {
    private static final BlockState AIR = Blocks.AIR.defaultBlockState();
    private final Long2ObjectOpenHashMap<Short2ObjectOpenHashMap<BlockState>> sections =
            new Long2ObjectOpenHashMap<>();
    private final Long2ObjectOpenHashMap<CompoundTag> tags = new Long2ObjectOpenHashMap<>();
    private final Long2ObjectOpenHashMap<BlockEntity> entities = new Long2ObjectOpenHashMap<>();
    private long count;
    private long overlaps;
    private volatile boolean scheduled;
    public volatile Throwable buildError;

    // Published on the client thread before the WorldBlockMesh is constructed.
    static SparseVolume current;
    public static float viewScale;
    public static float viewDepth;

    SparseVolume(BlockPos min, BlockPos max) {
        super(min, max);
    }

    private static long section(int x, int y, int z) {
        return SectionPos.asLong(x >> 5, y >> 5, z >> 5);
    }

    private static short cell(int x, int y, int z) {
        return (short) ((x & 31) | ((z & 31) << 5) | ((y & 31) << 10));
    }

    private BlockState state(BlockPos pos) {
        if (removed(pos)) return AIR;
        var part = sections.get(section(pos.getX(), pos.getY(), pos.getZ()));
        return part == null ? AIR : part.getOrDefault(cell(pos.getX(), pos.getY(), pos.getZ()), AIR);
    }

    void addRegion(BlockPos base, int sx, int sy, int sz, List<BlockState> palette,
                   long[] packed, int bits, long mask, List<CompoundTag> tiles) {
        long cells = (long) sx * sy * sz;
        if (palette.isEmpty() || packed.length < (cells * bits + 63) / 64)
            throw new IllegalArgumentException("Invalid BlockStatePalette or truncated BlockStates");
        BlockState[] states = palette.toArray(BlockState[]::new);
        boolean zeroAir = states[0].isAir();
        for (long i = 0; i < cells; i++) {
            long start = i * bits;
            int word = (int) (start >>> 6), shift = (int) (start & 63);
            // Skip complete all-air runs. A value spanning two words still needs both.
            if (zeroAir && packed[word] == 0 && shift + bits <= 64) {
                i = (((long) word + 1) * 64) / bits - 1;
                continue;
            }
            long value = packed[word] >>> shift;
            if (shift + bits > 64) value |= packed[word + 1] << (64 - shift);
            int id = (int) (value & mask);
            if (id >= states.length) throw new IllegalArgumentException("Invalid palette index " + id);
            BlockState block = states[id];
            if (block.isAir()) continue;
            int x = base.getX() + (int) (i % sx);
            int z = base.getZ() + (int) (i / sx % sz);
            int y = base.getY() + (int) (i / sx / sz);
            long key = section(x, y, z);
            var part = sections.get(key);
            if (part == null) {
                part = new Short2ObjectOpenHashMap<>();
                sections.put(key, part);
            }
            BlockState previous = part.put(cell(x, y, z), block);
            if (previous == null) {
                count++;
            } else {
                overlaps++;
                tags.remove(BlockPos.asLong(x, y, z));
            }
        }
        for (CompoundTag tag : tiles) {
            BlockPos pos = base.offset(tag.getIntOr("x", 0), tag.getIntOr("y", 0), tag.getIntOr("z", 0));
            if (state(pos).hasBlockEntity()) tags.put(pos.asLong(), tag);
        }
    }

    void finish(ClientLevel level, Map<Item, Long> materials, Consumer<CompoundTag> tileItems) {
        // Count the final union once. Later non-air blocks replace earlier ones.
        var totals = new it.unimi.dsi.fastutil.objects.Object2LongOpenHashMap<Item>();
        int defaults = 0;
        for (var entry : sections.long2ObjectEntrySet()) {
            long key = entry.getLongKey();
            for (var block : entry.getValue().short2ObjectEntrySet()) {
                BlockState state = block.getValue();
                totals.addTo(state.getBlock().asItem(), 1);
                if (!(state.getBlock() instanceof EntityBlock factory)) continue;
                int index = block.getShortKey();
                BlockPos pos = new BlockPos((SectionPos.x(key) << 5) + (index & 31),
                        (SectionPos.y(key) << 5) + (index >> 10),
                        (SectionPos.z(key) << 5) + ((index >> 5) & 31));
                CompoundTag original = tags.get(pos.asLong());
                BlockEntity be = null;
                if (original != null) {
                    tileItems.accept(original);
                    CompoundTag tag = original.copy();
                    tag.putInt("x", pos.getX());
                    tag.putInt("y", pos.getY());
                    tag.putInt("z", pos.getZ());
                    be = BlockEntity.loadStatic(pos, state, tag, level.registryAccess());
                }
                if (be == null) {
                    be = factory.newBlockEntity(pos, state);
                    defaults++;
                }
                if (be != null) {
                    be.setLevel(level);
                    entities.put(pos.asLong(), be);
                }
            }
        }
        totals.forEach((item, n) -> {
            if (!item.getDefaultInstance().isEmpty()) materials.put(item, n);
        });
        System.out.printf("SPARSE_VOLUME blocks=%d sections=%d overlaps=%d blockEntities=%d defaults=%d%n",
                count, sections.size(), overlaps, entities.size(), defaults);
        tags.clear();
        current = this;
    }

    public MeshWorldOverrides reader(ClientLevel level) {
        return new MeshWorldOverrides(level, this) {
            @Override public BlockState getBlockState(BlockPos pos) { return state(pos); }
            @Override public FluidState getFluidState(BlockPos pos) { return state(pos).getFluidState(); }
            @Override public BlockEntity getBlockEntity(BlockPos pos) { return removed(pos) ? null : entities.get(pos.asLong()); }
        };
    }

    @Override public List<Iterable<BlockPos>> buildBlockPositionsForSubMesh(BlockPos from, BlockPos to) {
        var part = sections.get(section(from.getX(), from.getY(), from.getZ()));
        if (part == null) return List.of();
        return List.of(() -> new java.util.Iterator<BlockPos>() {
            private final it.unimi.dsi.fastutil.shorts.ShortIterator cells = part.keySet().iterator();
            public boolean hasNext() { return cells.hasNext(); }
            public BlockPos next() {
                int i = cells.nextShort();
                return from.offset(i & 31, i >> 10, (i >> 5) & 31);
            }
        });
    }

    @Override void scanFloors(MeshWorldOverrides world) {
        for (var entry : sections.long2ObjectEntrySet()) {
            long key = entry.getLongKey();
            int x = SectionPos.x(key) << 5, y = SectionPos.y(key) << 5, z = SectionPos.z(key) << 5;
            for (short i : entry.getValue().keySet())
                consider(world, x+(i&31), y+(i>>10), z+((i>>5)&31));
        }
    }

    @Override void openCorner() {
        super.openCorner();
        scheduled = false;
    }

    public boolean scheduled() { return scheduled; }

    public void compile(WorldBlockMesh mesh) {
        try {
            for (long key : sections.keySet()) {
                mesh.setDirty(SectionPos.x(key), SectionPos.y(key), SectionPos.z(key), true);
            }
            if (mesh.subMeshes.size() != sections.size())
                throw new IllegalStateException("Incomplete section registration");
            // Probes may run concurrently. Never report READY on a partial list.
            scheduled = true;
            for (MeshRenderSection part : mesh.subMeshes.values()) part.buildAndSubmit(mesh);
        } catch (Throwable error) {
            buildError = error;
            error.printStackTrace();
        }
    }
}
