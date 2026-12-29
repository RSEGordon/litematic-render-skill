from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/litematic-client/scripts"))
from render import check_size, dimensions


class Limits(unittest.TestCase):
    def test_signed_union(self):
        regions = {
            "a": {"Position": dict(x=3, y=1, z=5), "Size": dict(x=-4, y=2, z=-1)},
            "b": {"Position": dict(x=8, y=2, z=6), "Size": dict(x=1, y=-5, z=1)},
        }
        self.assertEqual(dimensions(regions), (9, 5, 2))

    def test_boundary(self):
        check_size((500, 120, 500))
        with self.assertRaisesRegex(ValueError, "30,025,380"):
            check_size((194, 201, 770))

    def test_world(self):
        with self.assertRaisesRegex(ValueError, "384"):
            check_size((1, 385, 1))
        with self.assertRaisesRegex(ValueError, "32 区块"):
            check_size((1041, 1, 1))
