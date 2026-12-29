"""Tests for the client blueprint filter, independent of Minecraft or the network."""
from pathlib import Path
import sys
import unittest

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/litematic-client/scripts"))
from blueprint_lines import blueprint_effect, sheet_view


class BlueprintLines(unittest.TestCase):
    def test_transparent_pixels_cannot_create_seams(self):
        im = Image.new("RGBA", (64, 48), (255, 120, 70, 0))
        im.paste((2, 245, 127, 0), (32, 0, 64, 48))
        self.assertIsNone(blueprint_effect(im).getchannel("A").getbbox())

    def test_subtle_colour_and_opacity(self):
        for colour in ((216, 235, 235, 255), (235, 235, 235, 225)):
            with self.subTest(colour=colour):
                im = Image.new("RGBA", (64, 48), (235, 235, 235, 255))
                im.paste(colour, (32, 0, 64, 48))
                alpha = np.asarray(blueprint_effect(im))[:, :, 3]
                self.assertGreater(alpha[24, 31:33].max(), 35)
                self.assertEqual(alpha[24, 10:20].max(), 0)
                self.assertGreater(alpha[24, 0], alpha[24, 31:33].max())

    def test_same_colour_depth_break(self):
        im = Image.new("RGBA", (128, 64), "white")
        depth = Image.new("L", im.size)
        depth.paste(255, (63, 0, 65, 64))
        self.assertEqual(blueprint_effect(im).getpixel((63, 25))[3], 0)
        lines = blueprint_effect(im, depth=depth)
        self.assertEqual(lines.size, im.size)
        self.assertGreater(lines.getpixel((63, 25))[3], 215)
        self.assertEqual(lines.getpixel((60, 25))[3], 0)
        reduced = sheet_view(im, (32, 16), (18, 50, 95), depth)
        self.assertGreater(reduced.getpixel((15, 8))[0], 125)

    def test_sheet_stroke_independent_of_capture_size(self):
        def profile(scale):
            im = Image.new("RGBA", (80*scale, 60*scale))
            im.paste("white", (8*scale, 8*scale, 72*scale, 52*scale))
            view = sheet_view(im, (80, 60), (18, 50, 95))
            return np.array(view)[30, 4:12, 0].astype(int)
        low, high = profile(2), profile(8)
        self.assertGreater(high.max(), 180)
        self.assertLess(np.abs(low-high).max(), 22)

    def test_dense_depth_preserves_silhouette_and_sparse_steps(self):
        # Closely spaced height changes on the left, one isolated step on the right.
        im = Image.new("RGBA", (192, 80), "white")
        im.paste((45, 55, 70, 255), (48, 0, 192, 80))
        depth = Image.new("L", im.size)
        depth.paste(255, (0, 0, 96, 80))
        depth.paste(255, (150, 0, 152, 80))
        lines = np.asarray(blueprint_effect(im, depth=depth))[:, :, 3]
        self.assertGreater(lines[40, 0], 200)
        self.assertLess(lines[40, 20:36].max(), 10)
        self.assertGreater(lines[40, 45:51].max(), 200)
        self.assertGreater(lines[40, 150], 210)
        self.assertEqual(depth.getpixel((25, 40)), 255)

    def test_dense_filter_has_no_strip_seams(self):
        rng = np.random.default_rng(41)
        im = Image.fromarray(rng.integers(0, 256, (801, 120, 4), dtype=np.uint8))
        depth = Image.new("L", im.size, 255)
        base = np.asarray(blueprint_effect(im, depth=depth))
        # Move filter strip boundaries relative to the same source pixels.
        crop = (0, 90, 120, 801)
        shifted = np.asarray(blueprint_effect(im.crop(crop), depth=depth.crop(crop)))
        np.testing.assert_array_equal(base[150:], shifted[60:])
