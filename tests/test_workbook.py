import sys
from pathlib import Path
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/litematic-client/scripts"))
from render import normalize_workbook


class Workbook(unittest.TestCase):
    def test_formula_and_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "demo_备货清单.xlsx"
            sheet = "xl/worksheets/sheet1.xml"
            with zipfile.ZipFile(path, "w") as z:
                z.writestr(sheet, "<c><f>=SUM(B2:B76)</f><v>385687</v></c>")
                z.writestr("xl/sharedStrings.xml", "<t>总方块数</t><t>总进度（方块）</t>")
                z.writestr("xl/workbook.xml", '<calcPr fullCalcOnLoad="0"/>')
            normalize_workbook(root)
            with zipfile.ZipFile(path) as z:
                self.assertEqual(z.read(sheet), b"<c><f>SUM(B2:B700)</f></c>")
                self.assertEqual(z.read("xl/sharedStrings.xml").decode(),
                                 "<t>备货总件数</t><t>总进度（件数）</t>")
                self.assertIn(b'fullCalcOnLoad="1"', z.read("xl/workbook.xml"))
