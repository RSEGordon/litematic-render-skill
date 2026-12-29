---
name: litematic-client
description: 在 Windows 或 Linux 的独立 Minecraft Java 客户端中把 .litematic 渲染成 13 个视角、纸图、自动局部剖视蓝图和备货清单。适合本地出图、多区域投影、超长或超过 3000 万格的模型，以及服务上传返回 413 后改走本地的场景。
---

# 本地客户端渲染

在本技能目录运行，使用可信的投影和新的空输出目录。常规出图直接用第一条。第二条只读 NBT 并输出 JSON，适合先看大模型的范围和渲染方式。需要更清晰的长边时用第三条。

```bash
python scripts/render.py "/path/to/model.litematic" "/path/to/output"
python scripts/render.py "/path/to/model.litematic" --inspect
python scripts/render.py "/path/to/model.litematic" "/path/to/out4k" --capture-size 4096
```

## 蓝图线稿与标注

正常出图时自动处理。蓝色总图按成图尺寸提线，外轮廓较重，内部分格较细。客户端临时读取深度，补充同色方块的前后高差。局部台阶过密时自动减弱高差线，避免缩小后连成白块。玻璃、半透明部件仍依赖颜色与透明度。未能读取深度的视图继续出图。可在 `render_meta.json` 的 `depth_views` 查看 13 个原始视角中有多少个生成了深度边界，临时文件随项目清理。

- 图名旁的方向表示观察者的位置。例如“东立面 +X”是站在东侧向西看。空间紧张时优先保留图名。
- 总图只标一组 X、Y、Z 外廓尺寸，单位为格，取自各区域合并的包围盒，包含预留空气与间距。视图过窄时改在图头列出。比例尺用于六个正投影，角视图单独缩放。
- 彩色纸图和透明单图不加标注。白线单图在原像素网格上提线，可与对应彩色图叠合。

## 蓝图局部剖视

默认 `--cutaway auto`。客户端检测到靠近模型中部的连续 3×3×3 净空时，会检查下方地面、上方顶盖和至少三面围合。每侧在 48 格内取九条射线，至少六条遇到完整碰撞方块才算围合。找不到合适空间就保留原图。用 `--cutaway off` 关闭。

命中后在原视角拍完时临时隐藏靠近镜头的一角和普通实体，补拍一张。只有两张蓝色总图的左上角改为局部剖视。检查 `render_meta.json` 的 `cutaway`，日志中命中时 total=15，否则仍为 14。透明单图始终与彩色单图一一对应。无顶、镂空或狭窄空间可能跳过，封闭空腔也可能触发。

## 选择渲染方式

- 默认 `--engine auto`。紧凑单区域用 `world` 放进独立虚空世界。多区域、联合体积大于 200 万格或空间对角线达到 384 格时，自动改用 `sparse`。两者都由 Minecraft 26.2 和 WikiRenderer 出图，无需向 combined 上传。
- `--engine sparse` 只为非空气方块建立网格，直接从投影读取相邻状态、流体和方块实体。临时世界视距为 4 区块，出图范围由投影本身决定。负 Size 从较小坐标开始读，不翻转数据。重叠区域按文件顺序合并，后面的非空气方块覆盖前面的方块，空气保留已有结构。普通实体仍由客户端加载。
- `--engine world` 可用于小模型对照。若遇到 `CHUNK_COVERAGE_OUTSIDE` 或 `CHUNK_LOAD_TIMEOUT`，换空目录使用 `--engine sparse`。
- 两条路径保留 384 格高度限制。水平长边超过约 1900 格时优先选 4096 档。它设置裁边前的正方形分辨率，输出会裁掉透明边。超过约 3800 格时，全景中的单格可能小于一个像素，有细节要求时另做局部图。
- `--inspect` 中 `volume` 包含空气和区域间距，`region_cells` 是所有区域格数之和，`packed_bytes` 仅为解压后的方块索引字节数。渲染还要为网格、方块实体、贴图和截图分配内存。默认客户端堆上限 6 GiB，Java 堆不足且系统内存充足时可用 `--heap-gib 10`。显存不足优先用默认 2048 档。

## 环境与隔离

- Python 3.11–3.13、Git、tar、JDK 25 和 OpenGL。用 `python -m pip install -r requirements.txt` 安装依赖。保留整个技能目录，包括 `java/` 和 `client.patch`。
- Windows PowerShell 用 `$env:JAVA_HOME = 'D:\path\to\jdk-25'` 指向 JDK 根目录。需要微软雅黑和 Arial 的常规与粗体。脚本通过 Gradle Wrapper 的 Java 入口运行，客户端隐藏窗口并禁用鼠标捕获。
- Linux 用 `export JAVA_HOME=/path/to/jdk-25`。Debian / Ubuntu 可用 `sudo apt install git tar fonts-noto-cjk fonts-dejavu-core xvfb xauth libgl1-mesa-dri libgl1 libglx-mesa0`。没有 DISPLAY 时自动用 Xvfb。无效连接可先 `unset DISPLAY`，软件渲染可设 `LIBGL_ALWAYS_SOFTWARE=1`。
- 首次运行需联网获取 GitHub 上游、Gradle、Mojang、Fabric、Modrinth 和 Maven 依赖，预留数 GB 缓存和临时空间。可设置 `GRADLE_USER_HOME`。缓存齐全时使用 `--repo /path/to/litematic_render --offline`。Gradle 的离线选项不阻止游戏发起账户请求。
- `--repo` 指向含提交 `0640d5889ba302567e0778849ad3a61b23d61903` 的上游 Git 仓库。仅对 git archive 导出的临时副本应用补丁。日常客户端、存档及上游工作树保持原样。客户端退出后自动组版和清理临时项目。

## 验收

确认退出码为 0，核对 `render_meta.json` 中的尺寸、模式和 `mesh` 统计。检查长边两端、正反方向、透明件及首视角。需要确认告示牌文字、箱体联接或实体外观时，放大局部核对。不要用材料总数代替画面验收。

- `views/` 含 13 张裁边后的彩色原图。首视角会重拍。`view_scales.json` 给出每个视角的实际像素/格。
- 优先展示 `*_overview_paper.png` 和 `*_overview.png`。两者均有 `_no_materials` 版。10 组 `mcoo_*_paper.png` 彩色图与同名去掉 `_paper` 的透明白线图可直接叠合。
- 材料见 `*_materials_only.png`、`materials_detail_*.png`、`materials.json`、`icons/` 和 `*_备货清单.xlsx`。工作簿最多 699 行，更多材料以 JSON 为准。容器内容和普通实体列在“其他”下，并计入备货总件数。稀疏模式的实际非空气方块数见 `render_meta.json` 的 `mesh.blocks`。
- 报告输出路径、耗时和警告。失败时看 `render.log` 末尾、`RENDER_ERROR` 和 `WIKI_SPIKE`，不要将部分文件当成完整结果。日志含本机路径，分享前脱敏。
