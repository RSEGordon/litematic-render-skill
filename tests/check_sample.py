"""Check a rendered workbook against its material rows (needs openpyxl)."""
import json
from pathlib import Path
import sys

import openpyxl
from PIL import Image

root = Path(sys.argv[1])
views = list((root / "views").glob("*.png"))
assert len(views) == 13
sizes = set()
for path in views:
    with Image.open(path) as image:
        image.verify()
        sizes.add(image.size)
print("views", len(views), sizes)
workbook = openpyxl.load_workbook(next(root.glob("*.xlsx")), read_only=True)
rows = list(workbook.active.values)
items = [(row[0], row[1]) for row in rows[1:] if row[0]]
materials = json.loads((root / "materials.json").read_text(encoding="utf-8"))
assert items == [(m["name"], m["count"]) for m in materials if not m["heading"]]
assert not any(str(v).startswith("==") for row in rows for v in row)
assert rows[1][2] == "=B2/64" and rows[1][8] == "=SUM(B2:B700)"
assert rows[0][8] == "备货总件数" and rows[4][8] == "总进度（件数）"
assert workbook.calculation.fullCalcOnLoad
print("materials", len(items), sum(q for _, q in items), "C2", rows[1][2],
      "I2", rows[1][8], "recalc", workbook.calculation.fullCalcOnLoad)
