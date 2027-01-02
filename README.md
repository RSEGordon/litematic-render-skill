# Litematic Render Skills

**简体中文** · [English](README.en.md)

将 Minecraft Java 版 `.litematic` 投影渲染为 **13 视角透明彩图、纸图、工程蓝图与备货清单** 的 Agent Skill 与工具集。适合大结构出图、工程核对，或作为多 Agent 流水线的上游能力。

[本地客户端 Skill](skills/litematic-client/SKILL.md) · [本地服务 Skill](skills/litematic-service/SKILL.md) · [测试报告](REPORT.md) · [MIT 许可](LICENSE)

> **运行前请注意**：仓库仅包含 Skill、脚本与补丁，**不包含** Minecraft、模组、Gradle 二进制文件或示例投影。首次运行需联网准备上游工程与游戏资源。

## 选择运行方式

| 使用场景 | 推荐 Skill | 任务与输出位置 |
| --- | --- | --- |
| 常规出图、超大模型、长距离线路或多区域合并 | [本地客户端 (`litematic-client`)](skills/litematic-client/SKILL.md) | 独立临时项目，成品写入指定输出目录 |
| 已部署 combined 服务，需复用队列或取回历史任务 | [本地服务 (`litematic-service`)](skills/litematic-service/SKILL.md) | 本机服务的持久任务列表 |

## 快速开始

### 环境要求

- **通用**：Python 3.11–3.13、Git、tar、JDK 25、OpenGL
- **Windows**：默认使用微软雅黑与 Arial
- **Linux**：需 Noto CJK 与 DejaVu 字体；无显示器环境需 Xvfb、xauth 与 Mesa（详见[环境说明](skills/litematic-client/SKILL.md)）

### Windows PowerShell

```powershell
$env:JAVA_HOME = 'D:\path\to\jdk-25'
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r skills/litematic-client/requirements.txt

# 仅检查范围与资源用量（不启动游戏）
.\.venv\Scripts\python.exe skills/litematic-client/scripts/render.py 'D:\models\示例.litematic' --inspect

# 渲染输出（输出目录应为空或尚未创建；长模型可追加 --capture-size 4096）
.\.venv\Scripts\python.exe skills/litematic-client/scripts/render.py 'D:\models\示例.litematic' 'D:\renders\示例'
```

### Linux / macOS

```bash
export JAVA_HOME=/path/to/jdk-25
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -r skills/litematic-client/requirements.txt
python skills/litematic-client/scripts/render.py ./example.litematic ./output
```

### 集成到 Agent 或使用服务版

- **安装到 Agent**：整体复制所需的 `skills/litematic-*` 目录，保留目录内的补丁、Java 源码和脚本。
- **使用服务版**：仅需安装 `requests`，在仓库根目录运行 `python skills/litematic-service/scripts/service.py` 即可做只读检查。

## 输出与渲染边界

- **大结构稀疏渲染**：大投影直接从 NBT 向 WikiRenderer 提供非空气方块，仍由 Minecraft 26.2 出图，包围盒可超过 3000 万格，远端结构无需在视距内加载（已实测 1282×256×771 十区域投影与 2117 格长线路）。**高度上限仍为 384 格**，具体完成能力受内存、显存与复杂度影响。
- **蓝图与剖视**：沿用十视图版式（六正投影 + 四角视图 + 格数外廓标注）。检测到适合展示的内部空间时，左上角自动切换局部剖视（可通过 `--cutaway off` 保留完整轴测图）。
- **单图与提线**：`views/` 包含 13 张透明背景彩图（组版选用其中 10 张）；`mcoo_` 彩图与透明白线蓝图逐对同尺寸，结合颜色、透明度与深度区分玻璃、外轮廓与同色高差。实测耗时与边界见 [REPORT.md](REPORT.md)。

## 常用参数

| 参数 | 说明 |
| --- | --- |
| `--engine auto` | 默认；多区域、体积 > 200 万格或对角线 ≥ 384 格时走稀疏网格，其余走世界放置 |
| `--engine sparse` / `world` | 强制使用稀疏网格（排查区块覆盖）或世界放置（仅小模型对照） |
| `--capture-size 2048` / `4096` | 裁边前的正方形截图分辨率，默认 2048，长模型优先用 4096 |
| `--heap-gib 6` | 控制游戏进程 Java 堆上限（GiB） |
| `--cutaway off` | 禁用蓝图左上角自动局部剖视，保留完整轴测图 |
| `--repo <上游目录> --offline` | 复用本机上游 Git 对象与预热过的 Gradle 缓存 |

## 来源与许可

本仓库采用 [MIT](LICENSE) 许可。脚本从 [litematic_render](https://github.com/RSEGordon/litematic_render/tree/0640d5889ba302567e0778849ad3a61b23d61903)（MIT，RSEGordon）提取 Fabric 工程与 2.0.1 组版器，并在临时副本上应用 `client.patch` 与附带源码。

- [WikiRenderer](https://modrinth.com/project/7x65n82E)（Pigicial，MIT）及其上游 [Isometric Renders](https://github.com/gliscowo/isometric-renders)（gliscowo，MIT）提供离屏渲染 API。
- [Litematica](https://github.com/maruohon/litematica)（maruohon，LGPL-3.0）：本工具仅读取其文件格式，未包含其代码。
- Minecraft 及资产归 Mojang 所有，使用须遵守 [Minecraft EULA](https://www.minecraft.net/eula)。
