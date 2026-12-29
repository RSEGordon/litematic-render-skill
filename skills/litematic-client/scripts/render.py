#!/usr/bin/env python3
"""Render one schematic in a disposable copy of the pinned Fabric project."""
import argparse
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tempfile
import time
import zipfile

REV = "0640d5889ba302567e0778849ad3a61b23d61903"
URL = "https://github.com/RSEGordon/litematic_render.git"


def dimensions(regions):
    if not regions:
        raise ValueError("Regions 为空")
    result = []
    for axis in "xyz":
        ends = []
        for region in regions.values():
            p = int(region["Position"][axis])
            n = int(region["Size"][axis])
            if not n:
                raise ValueError("区域尺寸不能为零")
            ends.extend([p, p + n - (1 if n > 0 else -1)])
        result.append(max(ends) - min(ends) + 1)
    return tuple(result)


def check_size(size):
    x, y, z = size
    if math.prod(size) > 30_000_000:
        raise ValueError(f"{x}×{y}×{z} 共 {math.prod(size):,} 格，超过 30,000,000 格上限，请分区导出")
    if y > 384:
        raise ValueError("超过世界高度 384 格，请按高度拆分")
    if max(x, z) > 65 * 16:
        raise ValueError("水平跨度超过 32 区块半径能覆盖的范围，请拆分")


def project(tmp, repo):
    if not repo:
        repo = tmp / "source"
        sp.run(["git", "init", "-q", repo], check=True)
        sp.run(["git", "-C", repo, "fetch", "--depth=1", URL, REV], check=True)
    archive = sp.check_output(["git", "-C", repo, "archive", REV, "poc/src/main",
                               "poc/gradle", "poc/gradlew", "poc/gradle.properties",
                               "poc/build.gradle", "poc/settings.gradle",
                               "poc/tools/litematic_render_ui/assemble_sheet_2.0.1.py"])
    sp.run(["tar", "-x", "-C", tmp], input=archive, check=True)
    return tmp / "poc"


def normalize_workbook(folder):
    """OOXML stores formulas without '='. Drop stale template results."""
    book, = folder.glob("*_备货清单.xlsx")
    fixed = book.with_suffix(".tmp")
    with zipfile.ZipFile(book) as source, zipfile.ZipFile(fixed, "w") as target:
        for entry in source.infolist():
            data = source.read(entry)
            if entry.filename == "xl/worksheets/sheet1.xml":
                data = data.replace(b"<f>=", b"<f>").replace(b"SUM(B2:B76)", b"SUM(B2:B700)")
                data = re.sub(rb"</f><v>[^<]*</v>", b"</f>", data)
            elif entry.filename == "xl/workbook.xml":
                data = data.replace(b'fullCalcOnLoad="0"', b'fullCalcOnLoad="1"')
            target.writestr(entry, data)
    fixed.replace(book)


def verify(folder):
    from PIL import Image
    views = list((folder / "views").glob("*.png"))
    if len(views) != 13:
        raise ValueError(f"视角不完整，得到 {len(views)}/13")
    materials = json.loads((folder / "materials.json").read_text())
    if not any(row.get("count", 0) > 0 for row in materials):
        raise ValueError("没有有效材料，无法核实备货清单")
    if sum(bool(row.get("itemId")) for row in materials) > len(list((folder / "icons").glob("*.png"))):
        print("警告：材料图标数量不足，请人工核对材料面板", file=sys.stderr)
    if len([m for m in materials if not m.get("heading")]) > 699:
        print("警告：备货模板只容纳 699 行，完整数据见 materials.json", file=sys.stderr)
    for suffix in ["overview_paper", "overview", "materials_only",
                   "overview_no_materials", "overview_paper_no_materials"]:
        sheets = list(folder.glob(f"*_{suffix}.png"))
        if len(sheets) != 1:
            raise ValueError(f"缺少或重复组版图 {suffix}")
        sheet = sheets[0]
        views.append(sheet)
    for path in views:
        with Image.open(path) as image:
            image.load()
            if not image.getbbox():
                raise ValueError(f"空图 {path.name}")
    book, = folder.glob("*_备货清单.xlsx")
    with zipfile.ZipFile(book) as z:
        if z.testzip() or "xl/worksheets/sheet1.xml" not in z.namelist():
            raise ValueError("备货清单损坏")


def main():
    start = time.monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--repo", type=Path, help="已有上游 Git 仓库")
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    import nbtlib
    import numpy, scipy.ndimage, PIL.ImageFont  # preflight

    src, dest = args.input.resolve(), args.output.resolve()
    if src.suffix.lower() != ".litematic" or not src.is_file():
        raise ValueError("需要可读的 .litematic 文件")
    if args.offline and not args.repo:
        parser.error("--offline 需要 --repo 和完整 Gradle 缓存")
    env = os.environ.copy()
    if env.get("JAVA_HOME"):
        env["PATH"] = str(Path(env["JAVA_HOME"]) / "bin") + os.pathsep + env["PATH"]
    headless = not env.get("DISPLAY")
    for cmd in ["git", "tar", "java", "javac"] + (["xvfb-run", "xauth", "Xvfb"] if headless else []):
        if not shutil.which(cmd, path=env["PATH"]):
            raise RuntimeError(f"缺少 {cmd}")
    if "javac 25" not in sp.check_output(["javac", "-version"], env=env, text=True):
        raise RuntimeError("请把 JAVA_HOME 指向 JDK 25")
    for style in ("Regular", "Bold"):
        PIL.ImageFont.truetype(f"/usr/share/fonts/opentype/noto/NotoSansCJK-{style}.ttc", 16)
    dest.mkdir(parents=True, exist_ok=True)
    if any(dest.iterdir()):
        raise ValueError("请指定新的或空的输出目录")
    with tempfile.TemporaryDirectory(prefix="lrs-", dir="/tmp") as work:
        tmp = Path(work)
        local, out = tmp / "input.litematic", tmp / "result"
        shutil.copyfile(src, local)
        data = nbtlib.load(local)
        size = dimensions(data["Regions"])
        check_size(size)
        author = str(data.get("Metadata", {}).get("Author", ""))
        del data
        out.mkdir()
        poc = project(tmp, args.repo)
        env["LITEMATIC_RENDER_STYLE"] = "both"
        env["JAVA_TOOL_OPTIONS"] = " ".join([env.get("JAVA_TOOL_OPTIONS", ""),
            "-Dlitematic.render.distanceChunks=32", "-Dlitematic.server.viewDistanceChunks=32",
            "-Dlitematic.render.worldName=LitematicRender_Skill",
            "-Dlitematic.wikiSpike=true", f"-Dlitematic.wikiSpike.out={out}"])
        cmd = ["xvfb-run", "-a"] if headless else []
        cmd += ["./gradlew", "--no-daemon", "runClient"]
        if args.offline:
            cmd.append("--offline")
        cmd.append(f"--args={local} {out} --title Render --author Unknown --width 1024 "
                   "--height 1024 --username RenderBot --accessToken 0 "
                   "--uuid 00000000-0000-0000-0000-000000000001")
        log = dest / "render.log"
        print(f"尺寸 {size}，{'Xvfb' if headless else 'DISPLAY'}，日志 {log}", flush=True)
        with log.open("w") as stream:
            rc = sp.call(cmd, cwd=poc, env=env, stdout=stream, stderr=sp.STDOUT)
        report = log.read_text(errors="replace")
        if "CHUNK_COVERAGE_OUTSIDE" in report or "Required chunks exceed" in report:
            raise RuntimeError("超出 32 区块视距，请拆分投影，详见 render.log")
        if "CHUNK_LOAD_TIMEOUT" in report:
            raise RuntimeError("区块加载超时，请核查 32 区块视距、机器负载并尝试拆分")
        if "WIKI_SPIKE_SORT_FORCE" in report:
            print("提示：上游触发排序等待上限，请核对透明方块和首视角", file=sys.stderr)
        if rc or "WIKI_SPIKE_ALL_DONE" not in report:
            raise RuntimeError(f"客户端未完成 (exit {rc})，请检查 {log} 中的区块、资源及 OpenGL 错误")
        assembler = poc / "tools/litematic_render_ui/assemble_sheet_2.0.1.py"
        with log.open("a") as stream:
            sp.run([sys.executable, assembler, "--task-dir", out, f"--title={src.stem}",
                    f"--author={author}", "--dimensions", "x".join(map(str, size))],
                   check=True, stdout=stream, stderr=sp.STDOUT)
        normalize_workbook(out)
        shutil.copytree(out, dest, dirs_exist_ok=True)
        verify(dest)
    print(f"完成 13/13，纸图、蓝图、材料面板及备货清单已验证，耗时 {time.monotonic()-start:.1f}s")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        sys.exit(f"渲染失败 [{type(exc).__name__}] {exc}")
