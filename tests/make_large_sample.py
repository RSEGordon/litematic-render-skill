"""Build an original, asymmetric 30,025,380-cell test schematic. No game assets."""
import argparse
from pathlib import Path

import nbtlib as nb
import numpy as np

SIZE = (194, 201, 770)
COUNT = 424_284
NAMES = ("air", "white_concrete", "cyan_concrete", "orange_concrete",
         "red_concrete", "blue_concrete", "gold_block", "sea_lantern",
         "iron_block", "black_concrete", "light_blue_stained_glass", "copper_block",
         "lime_concrete", "magenta_concrete", "yellow_concrete", "smooth_stone", "chest")


def vector(x, y, z):
    return nb.Compound({a: nb.Int(v) for a, v in zip("xyz", (x, y, z))})


def palette():
    states = [nb.Compound(Name=nb.String("minecraft:" + name)) for name in NAMES]
    # A 9-bit palette exercises entries split across adjacent 64-bit words.
    for instrument in "harp basedrum snare hat bass flute bell guitar chime xylophone iron_xylophone cow_bell didgeridoo".split():
        for note in range(25):
            states.append(nb.Compound(Name=nb.String("minecraft:note_block"),
                          Properties=nb.Compound(instrument=nb.String(instrument), note=nb.String(str(note)))))
    return nb.List[nb.Compound](states[:319])


def pack(grid, bits):
    indices = np.flatnonzero(grid).astype(np.uint64)
    values = grid.ravel()[indices].astype(np.uint64)
    words = np.zeros((grid.size * bits + 63) // 64, dtype=np.uint64)
    word, shift = np.divmod(indices * bits, 64)
    np.bitwise_or.at(words, word, values << shift)
    cross = shift + bits > 64
    np.bitwise_or.at(words, word[cross] + 1, values[cross] >> (64 - shift[cross]))
    return nb.LongArray(words.view(np.int64))


def make_grid():
    x, y, z = SIZE
    grid = np.zeros((y, z, x), dtype=np.uint16)
    # Red at Z=0, blue at Z=769. Distinct heights and X offsets expose flips.
    grid[:26, :18, :24] = 4
    grid[-28:, -18:, -24:] = 5
    grid[22:26, :18, :24] = 6
    grid[-28:-24, -18:, -24:] = 12
    for a, b in ((8, 8), (8, 182), (189, 8), (189, 182)):
        grid[b:b+4, :, a-4:a] = 8
        grid[b:b+4, ::12, a-4:a] = 7
    grid[96:104, :, 94:100] = 11
    for i, k in enumerate(range(8, z-8, 30)):
        color = (1, 2, 8, 2)[i % 4]
        grid[8:186, k:k+2, 5:8] = color
        grid[8:186, k:k+2, 185:188] = color
        grid[8:11, k:k+2, 5:188] = color
        grid[183:186, k:k+2, 5:188] = color
        grid[98:101, k:k+2, 7:187] = 10
        grid[10:184, k:k+2, 95:98] = 3
        grid[74:126, k:k+3, 71:74] = 1
        grid[74:126, k:k+3, 120:123] = 1
        grid[74:77, k:k+3, 71:123] = 7
        grid[123:126, k:k+3, 71:123] = 7
    grid[11, 44, 20] = 16
    grid[11, 45:347, 21] = np.arange(17, 319)
    n = COUNT - np.count_nonzero(grid)
    # Add a reproducible control panel of exactly the remaining size.
    panel = grid[20:70, :, 25:35]
    assert 0 < n <= panel.size
    panel.flat[:n] = np.tile(np.array([9, 9, 9, 15, 2, 2, 1, 3], dtype=np.uint16), n // 8 + 1)[:n]
    assert np.count_nonzero(grid) == COUNT
    return grid


def create(path):
    grid = make_grid()
    x, y, z = SIZE
    tile = vector(20, 11, 44)
    tile.update(id=nb.String("minecraft:chest"), Items=nb.List[nb.Compound]([
        nb.Compound(id=nb.String("minecraft:diamond"), count=nb.Int(7), Slot=nb.Byte(0))]))
    region = nb.Compound(Position=vector(x-1, y-1, z-1), Size=vector(-x, -y, -z),
                         BlockStatePalette=palette(), BlockStates=pack(grid, 9),
                         TileEntities=nb.List[nb.Compound]([tile]), Entities=nb.List[nb.Compound]([]))
    metadata = nb.Compound(Author=nb.String("litematic-client"), Name=nb.String("Span test"),
                           EnclosingSize=vector(*SIZE), TotalBlocks=nb.Int(COUNT),
                           TotalVolume=nb.Int(grid.size), RegionCount=nb.Int(1))
    doc = nb.File({"Version": nb.Int(6), "MinecraftDataVersion": nb.Int(4903),
                   "Metadata": metadata, "Regions": nb.Compound(Span=region)})
    if path.exists():
        raise FileExistsError(path)
    doc.save(path, gzipped=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    create(parser.parse_args().path)
