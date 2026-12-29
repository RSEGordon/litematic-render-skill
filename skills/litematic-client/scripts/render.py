#!/usr/bin/env python3
# Litematic Render | RSEGordon / Mcoo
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
SKILL = Path(__file__).resolve().parents[1]
VIEWS = set("r090_s00 r180_s00 r270_s00 r000_s00 r090_s90 r000_s90 r180_s90 "
            "r090_m90 r000_m90 r045_s30 r225_s30 r315_s30 r135_s30".split())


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
    if min(size) <= 0:
        raise ValueError("尺寸须为正整数")
    if y > 384:
        raise ValueError("超过世界高度 384 格，请按高度拆分")
    if max(x, z) > 60_000_000:
        raise ValueError("超出 Minecraft 水平坐标范围")


def plan_render(regions, engine="auto"):
    size = dimensions(regions)
    check_size(size)
    stored_cells = packed_bytes = 0
    for name, region in regions.items():
        cells = math.prod(abs(int(region["Size"][a])) for a in "xyz")
        for axis in "xyz":
            p, n = int(region["Position"][axis]), int(region["Size"][axis])
            end = p + n - (1 if n > 0 else -1)
            if not -(2**31) <= end < 2**31:
                raise ValueError(f"{name} 的 {axis} 端点超出 Java int 范围")
        palette = len(region.get("BlockStatePalette", ()))
        if not palette:
            raise ValueError(f"{name} 缺少方块调色板")
        bits = max(2, (palette - 1).bit_length())
        words = len(region.get("BlockStates", ()))
        if words < (cells * bits + 63) // 64:
            raise ValueError(f"{name} 的 BlockStates 长度不足，不能完整解码")
        stored_cells += cells
        packed_bytes += words * 8
    if engine == "auto":
        # Keep the old world for compact single-region builds. Large diagonals
        # can fail the camera coverage test even below the old volume cutoff.
        engine = "sparse" if (len(regions) > 1 or math.prod(size) > 2_000_000
                              or math.hypot(*size) >= 384) else "world"
    # Allow for the camera offset, safety ring and alignment with chunk boundaries.
    distance = 4 if engine == "sparse" else max(8, math.ceil(math.hypot(*size) * 1.05 / 16) + 5)
    if distance > 32:
        raise ValueError("原世界放置模式无法保证完整载入，请使用 --engine sparse 或 auto")
    return {"engine": engine, "distance_chunks": distance, "size": size, "volume": math.prod(size),
            "regions": len(regions), "region_cells": stored_cells, "packed_bytes": packed_bytes}


def project(tmp, repo):
    if not repo:
        repo = tmp / "source"
        sp.run(["git", "init", "-q", repo], check=True)
        sp.run(["git", "-C", repo, "fetch", "--depth=1", URL, REV], check=True)
    archive = sp.check_output(["git", "-c", "core.autocrlf=false", "-C", repo, "archive",
                               REV, "poc/src/main", "poc/gradle", "poc/gradlew",
                               "poc/gradle.properties", "poc/build.gradle", "poc/settings.gradle",
                               "poc/tools/litematic_render_ui/assemble_sheet_2.0.1.py"])
    sp.run(["tar", "-x", "-C", tmp], input=archive, check=True)
    sp.run(["git", "-c", "core.autocrlf=false", "apply", "--no-index", "--whitespace=error",
            SKILL / "client.patch"], cwd=tmp, check=True)
    poc = tmp / "poc"
    shutil.copytree(SKILL / "java", poc / "src/main/java/io/github/rsegordon/litematic_render",
                    dirs_exist_ok=True)
    shutil.copyfile(SKILL / "scripts/blueprint_lines.py", poc / "tools/litematic_render_ui/blueprint_lines.py")
    return poc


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
            elif entry.filename == "xl/sharedStrings.xml":
                # Column B also includes container contents and entity items.
                data = data.replace("<t>总方块数</t>".encode(), "<t>备货总件数</t>".encode())
                data = data.replace("<t>总进度（方块）</t>".encode(), "<t>总进度（件数）</t>".encode())
            elif entry.filename == "xl/workbook.xml":
                data = data.replace(b'fullCalcOnLoad="0"', b'fullCalcOnLoad="1"')
            target.writestr(entry, data)
    fixed.replace(book)


def verify(folder):
    from PIL import Image
    views = list((folder / "views").glob("*.png"))
    if {p.stem for p in views} != VIEWS:
        raise ValueError(f"视角不完整，得到 {len(views)}/13")
    materials = json.loads((folder / "materials.json").read_text(encoding="utf-8"))
    if not any(row.get("count", 0) > 0 for row in materials):
        raise ValueError("没有有效材料，无法核实备货清单")
    missing = []
    for index, row in enumerate(materials):
        if row.get("itemId"):
            icon = folder / "icons" / f"{index:03d}.png"
            if not icon.is_file():
                missing.append(row["itemId"])
                continue
            with Image.open(icon) as image:
                if not image.getbbox():
                    missing.append(row["itemId"])
    if missing:
        print(f"警告：{len(missing)} 个材料图标缺失或透明，示例 {missing[:5]}", file=sys.stderr)
    if len([m for m in materials if not m.get("heading")]) > 699:
        print("警告：备货模板只容纳 699 行，完整数据见 materials.json", file=sys.stderr)
    paper_views = list(folder.glob("mcoo_*_paper.png"))
    if len(paper_views) != 10:
        raise ValueError("组版的 10 个彩色视角不完整")
    for paper in paper_views:
        blueprint = paper.with_name(paper.name.removesuffix("_paper.png") + ".png")
        with Image.open(paper) as rgb, Image.open(blueprint) as lines:
            if rgb.size != lines.size:
                raise ValueError(f"彩色图与蓝图尺寸不一致 {paper.name}")
            rgb.verify()
            lines.verify()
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


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--repo", type=Path, help="已有上游 Git 仓库")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--inspect", action="store_true", help="只检查尺寸、数据和渲染路线")
    parser.add_argument("--cutaway", choices=("auto", "off"), default="auto",
                        help="有内部空间时，把蓝图左上角换为剖开视角。off 保留外观图")
    parser.add_argument("--engine", choices=("auto", "world", "sparse"), default="auto",
                        help="自动选择、原版世界放置、客户端稀疏网格")
    parser.add_argument("--capture-size", type=int, choices=(2048, 4096), default=2048,
                        help="裁透明边之前的正方形渲染尺寸")
    parser.add_argument("--heap-gib", type=int, default=6, help="客户端 Java 堆上限，默认 6 GiB")
    args = parser.parse_args()
    if not args.inspect and not args.output:
        parser.error("出图需要指定输出目录")
    if args.offline and not args.repo and not args.inspect:
        parser.error("--offline 需要 --repo 和完整 Gradle 缓存")
    if args.heap_gib < 1:
        parser.error("--heap-gib 必须为正整数")
    return args


def environment():
    import numpy, scipy.ndimage, PIL.ImageFont  # preflight
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    if env.get("JAVA_HOME"):
        env["PATH"] = str(Path(env["JAVA_HOME"]) / "bin") + os.pathsep + env["PATH"]
    headless = sys.platform.startswith("linux") and not env.get("DISPLAY")
    for cmd in ["git", "tar", "java", "javac"] + (["xvfb-run", "xauth", "Xvfb"] if headless else []):
        if not shutil.which(cmd, path=env["PATH"]):
            raise RuntimeError(f"缺少 {cmd}")
    # On Windows CreateProcess does not use the child environment to find java.
    javac = shutil.which("javac", path=env["PATH"])
    if "javac 25" not in sp.check_output([javac, "-version"], env=env, text=True):
        raise RuntimeError("请把 JAVA_HOME 指向 JDK 25")
    if os.name == "nt":
        fonts = [Path(env["WINDIR"]) / "Fonts" / name
                 for name in ("msyh.ttc", "msyhbd.ttc", "arial.ttf", "arialbd.ttf")]
    else:
        fonts = [Path(f"/usr/share/fonts/opentype/noto/NotoSansCJK-{style}.ttc")
                 for style in ("Regular", "Bold")]
    for font in fonts:
        PIL.ImageFont.truetype(str(font), 16)
    return env, headless


def capture(poc, args, plan, log):
    env, headless = environment()
    engine = plan["engine"]
    env["LITEMATIC_RENDER_STYLE"] = "both"
    cmd = ["xvfb-run", "-a"] if headless else []
    cmd += [shutil.which("java", path=env["PATH"]), "-cp", "gradle/wrapper/gradle-wrapper.jar",
            "org.gradle.wrapper.GradleWrapperMain", "--no-daemon", "runClient",
            f"-PlrsEngine={engine}", f"-PlrsSize={args.capture_size}", f"-PlrsHeap={args.heap_gib}",
            f"-PlrsDistance={plan['distance_chunks']}", f"-PlrsCutaway={args.cutaway}"]
    if args.offline:
        cmd.append("--offline")
    cmd.append("--args=--title Render --author Unknown --width 1024 --height 1024 "
               "--username RenderBot --accessToken 0 --disableMultiplayer "
               "--uuid 00000000-0000-0000-0000-000000000001")
    print(f"启动隐藏客户端，日志 {log}", flush=True)
    with log.open("wb") as stream:
        rc = sp.call(cmd, cwd=poc, env=env, stdout=stream, stderr=sp.STDOUT)
    report = log.read_text(encoding="utf-8", errors="replace")
    if any(s in report for s in ("CHUNK_COVERAGE_OUTSIDE", "Required chunks exceed", "CHUNK_LOAD_TIMEOUT")):
        raise RuntimeError("世界区块覆盖不足或加载超时，换空目录并用 --engine sparse 重试")
    if "OutOfMemoryError" in report:
        raise RuntimeError("内存不足，请核实日志，Java 堆不足可增大 --heap-gib，显存不足可降低分辨率或拆分")
    if any(token in report for token in ("WIKI_SPIKE_SORT_FORCE", "WIKI_SPIKE_PROBE_ERR",
                                        "WIKI_SPIKE_RETAKE_MOVE_ERR", "WIKI_SPIKE_ICON_ERR")):
        raise RuntimeError(f"截图预渲染、透明排序或图标导出出错，请检查 {log}")
    required = ("LRS GLFW_VISIBLE=0", "WIKI_SPIKE_ALL_DONE", "LITEMATIC_RENDER_DONE",
                "WIKI_SPIKE_RETAKE_FIXED")
    if rc or not all(token in report for token in required):
        raise RuntimeError(f"客户端未完成 (exit {rc})，请检查 {log} 中的区块、资源及 OpenGL 错误")
    if engine == "sparse" and "SPARSE_READY" not in report:
        raise RuntimeError("稀疏网格未成功加载")
    return report


def view_scales(report):
    matches = re.findall(r"WIKI_SPIKE_VIEW name=(\w+) .*?pxPerBlock=([\d.eE+-]+)", report)
    scales = {name.removesuffix("_fix"): float(scale) for name, scale in matches}
    scales.pop("cutaway", None)
    if set(scales) != VIEWS or not all(math.isfinite(v) and v > 0 for v in scales.values()):
        raise ValueError("缺少有效的视角比例数据，请检查 render.log")
    return scales


def main():
    start = time.monotonic()
    args = cli()
    import nbtlib
    src = args.input.resolve()
    if src.suffix.lower() != ".litematic" or not src.is_file():
        raise ValueError("需要可读的 .litematic 文件")
    data = nbtlib.load(src)
    plan = plan_render(data["Regions"], args.engine)
    author = str(data.get("Metadata", {}).get("Author", ""))
    region_names = list(data["Regions"])
    del data
    size, engine = plan["size"], plan["engine"]
    plan["capture_size"] = args.capture_size
    plan["heap_gib"] = args.heap_gib
    if args.inspect:
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return
    print(f"尺寸 {'×'.join(map(str, size))}，包围盒 {math.prod(size):,} 格，"
          f"{len(region_names)} 个区域，渲染方式 {engine}", flush=True)
    if 0.93 * args.capture_size < max(size):
        print("提示：长边每格不足一个像素，细线可能丢失。可选 4096 档或分区补拍。", file=sys.stderr)
    dest = args.output.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    if any(dest.iterdir()):
        raise ValueError("请指定新的或空的输出目录")
    with tempfile.TemporaryDirectory(prefix="lrs-") as work:
        tmp = Path(work)
        local, out = tmp / "input.litematic", tmp / "result"
        shutil.copyfile(src, local)
        (tmp / "regions.json").write_text(json.dumps(region_names), encoding="utf-8")
        out.mkdir()
        poc = project(tmp, args.repo)
        log = dest / "render.log"
        report = capture(poc, args, plan, log)
        scales = view_scales(report)
        plan["cutaway"] = (tmp / "cutaway.png").is_file()
        plan["depth_views"] = sum((tmp / "depth" / f"{name}.png").is_file() for name in VIEWS)
        if plan["depth_views"] < len(VIEWS):
            print(f"提示：{plan['depth_views']}/13 个原始视角读到深度，缺失的视角按颜色和透明度提线。",
                  file=sys.stderr)
        if ("LRS_ROOM floorCenter=" in report) != plan["cutaway"]:
            raise RuntimeError("剖面截图未保存，请检查 render.log")
        (out / "view_scales.json").write_text(json.dumps(scales, indent=2), encoding="utf-8")
        if engine == "sparse":
            stats = re.search(r"SPARSE_VOLUME (.+)", report)
            if not stats:
                raise RuntimeError("缺少网格统计，请检查 render.log")
            plan["mesh"] = {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", stats[1])}
        assembler = poc / "tools/litematic_render_ui/assemble_sheet_2.0.1.py"
        with log.open("ab") as stream:
            sp.run([sys.executable, "-X", "utf8", assembler, "--task-dir", out, f"--title={src.stem}",
                    f"--author={author}", "--dimensions", "x".join(map(str, size))],
                   check=True, stdout=stream, stderr=sp.STDOUT)
        normalize_workbook(out)
        verify(out)
        plan["elapsed_seconds"] = round(time.monotonic()-start, 1)
        (out / "render_meta.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
        shutil.copytree(out, dest, dirs_exist_ok=True)
    print(f"完成 13/13，纸图、蓝图、材料面板及备货清单已验证，耗时 {time.monotonic()-start:.1f}s")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        sys.exit(f"渲染失败 [{type(exc).__name__}] {exc}")
