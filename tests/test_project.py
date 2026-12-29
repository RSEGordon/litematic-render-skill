"""Optional tests against a local, pinned upstream Git object, no network or game."""
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/litematic-client/scripts"))
from render import project
from blueprint_lines import _blueprint_strip


@unittest.skipUnless(os.environ.get("LRS_TEST_REPO"), "set LRS_TEST_REPO to the upstream Git repo")
class PatchedProject(unittest.TestCase):
    def test_project_and_stripes(self):
        import numpy as np
        from PIL import Image

        with tempfile.TemporaryDirectory(prefix="lrs test ") as tmp:
            poc = project(Path(tmp), Path(os.environ["LRS_TEST_REPO"]))
            package = poc / "src/main/java/io/github/rsegordon/litematic_render"
            self.assertFalse((package / "java").exists())
            self.assertTrue((package / "SparseVolume.java").is_file())
            self.assertTrue((package / "DepthEdges.java").is_file())
            self.assertTrue((poc / "tools/litematic_render_ui/blueprint_lines.py").is_file())
            self.assertTrue((package / "mixin/SparseMeshMixin.java").is_file())
            assembler = runpy.run_path(str(poc / "tools/litematic_render_ui/assemble_sheet_2.0.1.py"))
            rng = np.random.default_rng(9)
            pixels = np.zeros((798, 1603, 4), dtype=np.uint8)
            for y in (384, 768):
                pixels[y-16:y+16, :200] = rng.integers(256, size=(32, 200, 4), dtype=np.uint8)
                pixels[y-8:y+9, 201::29] = (62, 170, 73, 230)
            im = Image.fromarray(pixels)
            result = assembler["blueprint_effect"](im)
            self.assertEqual(result.size, im.size)
            full = _blueprint_strip(im.crop((-3, -3, im.width+3, im.height+3)))
            self.assertTrue(np.array_equal(result, full.crop((3, 3, im.width+3, im.height+3))))
            self.assertIsNotNone(result.getbbox())
            solid = Image.new("RGBA", (511, 21), "white")
            outline = assembler["blueprint_effect"](solid)
            self.assertEqual(outline.getbbox(), (0, 0, 511, 21))
            self.assertEqual(outline.getpixel((250, 10))[3], 0)

            # A cutaway replaces only the first corner in the blue composite.
            views = {"axon_ul": solid, "axon_ur": solid}
            sheet = dict(canvas_w=780, canvas_h_no_materials=700, drawing_bottom=600,
                         max_span=20, k=2, placements={"axon_ul": (90, 220, 220, 200),
                                                      "axon_ur": (420, 220, 220, 200)})
            def pixels(style):
                slots = assembler["overview_views"](views, sheet) if style == "blueprint" else views
                return np.array(assembler["assemble_style"](style, slots, [], [], "test",
                                                           "", False, sheet))
            original, paper = pixels("blueprint"), pixels("paper")
            sheet["cutaway"] = outline
            changed = np.any(original != pixels("blueprint"), axis=2)
            self.assertTrue(changed[220:420, 90:310].any())
            # Include the one changed caption, directly below the same corner.
            changed[220:465, 90:310] = False
            self.assertFalse(changed.any())
            self.assertTrue(np.array_equal(paper, pixels("paper")))

    def test_caption_clearance_and_dimensions(self):
        from unittest.mock import patch
        from PIL import Image, ImageDraw
        from blueprint_lines import _overlap, LABELS

        with tempfile.TemporaryDirectory(prefix="lrs labels ") as tmp:
            poc = project(Path(tmp), Path(os.environ["LRS_TEST_REPO"]))
            a = runpy.run_path(str(poc / "tools/litematic_render_ui/assemble_sheet_2.0.1.py"))
            fonts = a["cjk_font"], a["latin_font"]
            draw = ImageDraw.Draw(Image.new("RGB", (1, 1)))
            for x, y, z in ((80, 32, 57), (50, 12, 2117), (1, 384, 3), (5, 8, 6)):
                with self.subTest(size=(x, y, z)):
                    w, h = .707*(x+z), .354*(x+z)+.866*y
                    scale = 1800/max(w, h)
                    axons = {k: (round(w*scale), round(h*scale)) for k in LABELS if k.startswith("axon")}
                    sheet = a["build_sheet_layout"](x, y, z, axons, [], draw, fonts[0](24))
                    bar = 80+round(sheet["k"]*a["nice_scale_bar"](sheet["max_span"]))
                    with patch.object(draw, "text", wraps=draw.text) as text:
                        labels = a["annotate"](draw, sheet, fonts, bar)
                    self.assertEqual(labels.keys(), LABELS.keys())
                    boxes = [(u, v, u+w, v+h) for u, v, w, h in sheet["placements"].values()]
                    for box in labels.values():
                        self.assertFalse(any(_overlap(box, other) for other in boxes))
                        boxes.append(box)
                    words = [call.args[1] for call in text.call_args_list]
                    if x == 80:
                        for size in ("80", "32", "57"):
                            self.assertEqual(words.count(size), 1)
                        self.assertIn("东立面", words)
                        self.assertIn("+X", words)
                    elif z == 2117:
                        self.assertTrue(any("Z 2117" in word for word in words))
