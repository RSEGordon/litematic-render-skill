"""Check the output for tests/make_large_sample.py using the original grid."""
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from make_large_sample import COUNT, NAMES, SIZE, make_grid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/litematic-client/scripts"))
from render import verify


def check(root):
    verify(root)
    meta = json.loads((root / "render_meta.json").read_text(encoding="utf-8"))
    assert meta["engine"] == "sparse" and tuple(meta["size"]) == SIZE
    assert meta["volume"] == 30_025_380 and meta["mesh"]["blocks"] == COUNT
    assert meta["mesh"]["blockEntities"] == 1 and meta["mesh"]["defaults"] == 0
    # Compare against the source array, independently of the packed-word reader.
    hist = np.bincount(make_grid().ravel())
    expected = Counter()
    for i, count in enumerate(hist):
        if i and count:
            item = NAMES[i] if i < len(NAMES) else "note_block"
            expected["minecraft:" + item] += int(count)
    actual = json.loads((root / "materials.json").read_text(encoding="utf-8"))
    base, contents = {}, {}
    section = base
    for row in actual:
        if row["heading"]:
            section = contents
        else:
            section[row["itemId"]] = row["count"]
    assert base == expected, (base, expected)
    assert contents == {"minecraft:diamond": 7}, contents
    scales = json.loads((root / "view_scales.json").read_text(encoding="utf-8"))
    for key, reverse in [("r090_s00", False), ("r270_s00", True)]:
        with Image.open(root / "views" / (key + ".png")) as im:
            w, h = im.size
            assert abs(w - SIZE[2] * scales[key]) < 3 and abs(h - SIZE[1] * scales[key]) < 3
            # Both extremes must be visible in the correct order, not just the centre.
            if reverse:
                im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            left = np.asarray(im.crop((0, h*9//10, w//50, h)), dtype=np.int16)
            right = np.asarray(im.crop((w-w//50, 0, w, h//10)), dtype=np.int16)
            red = ((left[..., 0] > left[..., 1]*2) & (left[..., 0] > left[..., 2]*2)
                   & (left[..., 0] > 65) & (left[..., 3] > 240))
            blue = ((right[..., 2] > right[..., 0]*2) & (right[..., 2] > right[..., 1]*1.3)
                    & (right[..., 2] > 60) & (right[..., 3] > 240))
            assert red.mean() > 0.55 and blue.mean() > 0.55, (key, red.mean(), blue.mean())
            print(key, im.size, "red/blue", round(red.mean(), 3), round(blue.mean(), 3))
    print("PASS", COUNT, "blocks,", len(base), "items, chest inventory, both endpoints and paired overlays")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
