# Litematic Render Skills

把 Minecraft Java 版 `.litematic` 投影变成 13 个视角、纸图、蓝图和备货清单。它适合需要出图、核对大结构或把投影交给其他 Agent 继续处理的场景。

> **运行前请注意**　仓库包含 Skill、脚本和补丁，不包含 Minecraft、模组、Gradle 二进制文件或示例投影。首次运行需要联网准备上游工程和游戏资源。

## 先选一种运行方式

| 你要做什么 | 使用 | 任务和文件去向 |
| --- | --- | --- |
| 常规出图、超大模型、长距离线路或多区域合并 | [本地客户端](skills/litematic-client/SKILL.md) | 独立临时项目，成品写入指定目录 |
| 已部署 combined，需要复用队列或取回已有任务 | [本地服务](skills/litematic-service/SKILL.md) | 本机服务的持久任务列表 |

## 30 秒开始

Windows PowerShell 最小路径如下。把示例路径换成本机的 JDK 和投影文件。

```powershell
$env:JAVA_HOME = 'D:\path\to\jdk-25'
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r skills/litematic-client/requirements.txt
.\.venv\Scripts\python.exe skills/litematic-client/scripts/render.py 'D:\models\示例.litematic' 'D:\renders\示例'
```

输出目录应为空或尚未创建。只想先检查范围和资源用量时，运行：

```powershell
.\.venv\Scripts\python.exe skills/litematic-client/scripts/render.py 'D:\models\示例.litematic' --inspect
```

安装到 Agent 时，整体复制所需的 `skills/litematic-*` 目录，并保留目录内的补丁、Java 源码和脚本。完整的 Linux、服务版和环境要求见下面的安装章节。

## 安装和使用

准备 Python 3.11–3.13、Git、tar、JDK 25 和 OpenGL。下载完整仓库后，在根目录运行。首次运行需要联网准备上游工程、Gradle 和游戏资源。

Windows PowerShell 使用微软雅黑和 Arial。将示例路径换成本机的 JDK 和投影文件。

```powershell
$env:JAVA_HOME = 'D:\path\to\jdk-25'
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r skills/litematic-client/requirements.txt
.\.venv\Scripts\python.exe skills/litematic-client/scripts/render.py 'D:\models\示例.litematic' 'D:\renders\示例' --capture-size 4096
```

Linux 需要 Noto CJK、DejaVu 字体。无显示器时准备 Xvfb、xauth 和 Mesa。详见[环境说明](skills/litematic-client/SKILL.md)。

```bash
export JAVA_HOME=/path/to/jdk-25
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r skills/litematic-client/requirements.txt
python skills/litematic-client/scripts/render.py ./example.litematic ./output
```

想先查看范围和资源用量，可运行 `python skills/litematic-client/scripts/render.py ./example.litematic --inspect`，该命令不启动游戏。使用服务版只需安装 `requests`，在仓库根目录运行 `python skills/litematic-service/scripts/service.py` 可做只读检查。

## 输出和渲染边界

客户端会根据模型自动选择渲染方式。大投影直接从 NBT 向 WikiRenderer 提供非空气方块，仍由 Minecraft 26.2 生成图像。包围盒可以超过 3000 万格，远端结构无需在玩家视距内加载。实测包含 1282×256×771 的十区域投影和长 2117 格的线路。**高度仍限 384 格**，可用内存、显存和模型复杂度会影响能否完成。combined 的上传限制保持原样。

蓝图沿用原来的十视图版式。六个正投影和四个角视图配有图名，坐标正负号表示观察者所在的一侧。图上只标一组外廓尺寸，单位为格。检测到适合展示的内部空间时，左上角会自动换成局部剖视。用 `--cutaway off` 可以保留完整轴测图。剖视和标注都只出现在蓝色总图上。

## 尺寸与清晰度

| 参数 | 用途 |
| --- | --- |
| `--engine auto` | 默认值。多区域、体积大于 200 万格或对角线达到 384 格时使用稀疏网格，其余采用世界放置 |
| `--engine sparse` | 强制稀疏网格，可用于排查区块覆盖问题 |
| `--engine world` | 强制走世界放置，仅适合小投影对照 |
| `--capture-size 2048`、`4096` | 选择裁掉透明边之前的正方形截图尺寸，默认 2048。长模型优先用 4096 |
| `--heap-gib 6` | 控制游戏进程 Java 堆上限，单位 GiB |
| `--repo <上游目录> --offline` | 利用本机上游 Git 对象和预热过的 Gradle 缓存 |

`views/` 内有 13 张透明背景彩色图，组版选用其中 10 张。以 `mcoo_` 开头的彩色图与透明白线蓝图逐对同尺寸。蓝图结合颜色、透明度和客户端深度区分玻璃、外轮廓与同色高差。总图按排版后的尺寸提线，单图保留原分辨率。深度不可用时自动使用颜色和透明度。测试命令、实测时间和边界见 [REPORT.md](REPORT.md)。

## 来源和许可

本仓库使用 [MIT](LICENSE)。[litematic_render](https://github.com/RSEGordon/litematic_render/tree/0640d5889ba302567e0778849ad3a61b23d61903) 由 RSEGordon 开发，采用 MIT。脚本从该提交提取 Fabric 项目及 2.0.1 组版器，向临时副本应用 client.patch 和附带的源码。

- [WikiRenderer](https://modrinth.com/project/7x65n82E) 由 Pigicial 开发，MIT，提供离屏渲染 API。其上游 [Isometric Renders](https://github.com/gliscowo/isometric-renders) 由 gliscowo 开发，MIT。
- [Litematica](https://github.com/maruohon/litematica) 由 masaruohon / maruohon 开发，LGPL-3.0。本工具读取其文件格式，未包含其代码。
- Minecraft 及资产归 Mojang 所有，使用须遵守 [Minecraft EULA](https://www.minecraft.net/eula)。本仓库不分发游戏、模组、Gradle 二进制文件或样本。第三方组件沿用各自许可。
