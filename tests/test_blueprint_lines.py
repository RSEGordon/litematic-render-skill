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
