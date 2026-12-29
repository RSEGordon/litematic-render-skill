import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/litematic-client/scripts"))
from render import check_size, dimensions, plan_render, view_scales, VIEWS


def region(size, pos=(0, 0, 0), palette=2):
    bits = max(2, (palette - 1).bit_length())
    # Length-only fixtures. No allocation proportional to the bounding volume.
    return {"Position": dict(zip("xyz", pos)), "Size": dict(zip("xyz", size)),
            "BlockStatePalette": range(palette),
            "BlockStates": range((abs(math.prod(size)) * bits + 63) // 64)}


class Limits(unittest.TestCase):
    def test_signed_union(self):
        regions = {"a": region((-4, 2, -1), (3, 1, 5)), "b": region((1, -5, 1), (8, 2, 6))}
        self.assertEqual(dimensions(regions), (9, 5, 2))
        self.assertEqual(plan_render(regions)["engine"], "sparse")

    def test_old_boundary(self):
        for size in [(500, 120, 500), (194, 201, 770), (1282, 256, 771), (1, 1, 2117)]:
            with self.subTest(size=size):
                check_size(size)
                info = plan_render({"test": region(size, palette=319)})
                self.assertEqual(info["engine"], "sparse")
                self.assertEqual(info["distance_chunks"], 4)
                self.assertEqual(info["volume"], math.prod(size))
                self.assertEqual(info["packed_bytes"], ((math.prod(size)*9+63)//64)*8)

    def test_sparse_gap(self):
        info = plan_render({"a": region((1, 1, 1)), "b": region((1, 1, 1), (9999, 383, 9999))})
        self.assertEqual(info["volume"], 38_400_000_000)
        self.assertEqual(info["region_cells"], 2)
        self.assertEqual(info["packed_bytes"], 16)

    def test_compact_and_forced(self):
        regions = {"x": region((5, 7, 5))}
        self.assertEqual(plan_render(regions)["engine"], "world")
        self.assertEqual(plan_render(regions, "sparse")["engine"], "sparse")
        with self.assertRaisesRegex(ValueError, "sparse"):
            plan_render({"x": region((194, 201, 770))}, "world")

    def test_limits(self):
        check_size((1, 384, 1041))
        with self.assertRaisesRegex(ValueError, "384"):
            check_size((1, 385, 1))
        with self.assertRaisesRegex(ValueError, "int"):
            plan_render({"bad": region((2, 1, 1), (2**31-1, 0, 0))})
        with self.assertRaisesRegex(ValueError, "水平"):
            check_size((60_000_001, 1, 1))

    def test_invalid_regions(self):
        for data in ({}, {"a": region((0, 2, 3))}, {"a": region((1, 2, 3), palette=0)}):
            with self.assertRaises(ValueError):
                plan_render(data)
        truncated = region((194, 201, 770), palette=319)
        truncated["BlockStates"] = truncated["BlockStates"][:-1]
        with self.assertRaisesRegex(ValueError, "BlockStates"):
            plan_render({"a": truncated})

    def test_actual_view_scales(self):
        log = "\n".join(f"WIKI_SPIKE_VIEW name={v} scale=1 pxPerBlock=0.813" for v in VIEWS)
        self.assertEqual(len(view_scales(log)), 13)
        fix = "\nWIKI_SPIKE_VIEW name=r090_s00_fix scale=1 pxPerBlock=0.75"
        self.assertEqual(view_scales(log + fix)["r090_s00"], 0.75)
        extra = "\nWIKI_SPIKE_VIEW name=cutaway rot=315 slant=30 scale=1 pxPerBlock=0.82"
        self.assertEqual(view_scales(log + fix + extra), view_scales(log + fix))
        for bad in ("", log.replace("0.813", "0"), log.replace("r090_s00", "other")):
            with self.assertRaises(ValueError):
                view_scales(bad)
