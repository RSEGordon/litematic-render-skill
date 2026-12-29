---
name: litematic-client
description: 在本机启动 Minecraft Java 客户端，将 .litematic 投影渲染成 13 张视角图、纸图、蓝图、材料面板和备货清单。适用于本地出图、无头 Linux 和无需部署服务的场景。
---

# 本地客户端渲染

从本技能目录执行。将输入和输出替换为用户指定的绝对路径，输出目录须为空或尚未创建。只处理可信投影。

```bash
python3 scripts/render.py "/path/to/model.litematic" "/path/to/output"
```

## 准备环境

- Linux、Python 3.11 或 3.12、JDK 25。用 `export JAVA_HOME=/path/to/jdk-25` 指向 JDK 根目录。虚拟环境内执行 `python3 -m pip install -r requirements.txt`。
- Debian / Ubuntu 可用 `sudo apt install git tar fonts-noto-cjk xvfb xauth libgl1-mesa-dri libgl1 libglx-mesa0`。脚本检查 `/usr/share/fonts/opentype/noto/NotoSansCJK-{Regular,Bold}.ttc`。需要可用的 OpenGL 驱动。无 DISPLAY 自动运行 xvfb-run。无效显示连接可先 `unset DISPLAY`，软件渲染可设 `LIBGL_ALWAYS_SOFTWARE=1`。
- 预留数 GB 下载缓存和临时空间，Gradle 堆上限 6 GiB，客户端与组版器也需要内存。首次运行需能访问 GitHub、Gradle、Mojang、Fabric 和 Maven 仓库。使用上游 Gradle Wrapper 9.5.1 和 Loom，自动准备 Minecraft 26.2、Fabric Loader 0.19.3、Fabric API 0.158.0+26.2、WikiRenderer 2.5.3+26.2 等依赖。无需把 jar 放进日常游戏目录。
- 可用 `GRADLE_USER_HOME` 指定持久缓存，默认在 `~/.gradle`。预热后可执行以下命令。离线需缓存 Wrapper 发行包、插件、游戏 jar 和 assets。Gradle 的 offline 仅约束构建依赖解析，游戏仍可能尝试访问在线服务。

```bash
python3 scripts/render.py model.litematic out --repo /path/to/litematic_render --offline
```

`--repo` 指向含提交 `0640d5889ba302567e0778849ad3a61b23d61903` 的上游 Git 仓库。只用 git archive 读取该提交，忽略工作树改动。省略时自动拉取。每次在 /tmp 创建独立项目，用固定临时文件名避免 Gradle 拆分带空格的路径。客户端创建虚空世界，载入投影，WikiSpike 截图后自动退出。脚本运行上游组版器并清理临时项目。

## 交付与排错

以进程返回码和文件校验为准。成功后报告绝对路径、耗时和警告，优先展示纸图和蓝图。

- `views/*.png` 共 13 张。上游会重拍首张并覆盖，日志 total=14 正常。组版选用其中 10 张。
- `*_overview_paper.png` 为纸图，`*_overview.png` 为蓝图，各有一份带 `_no_materials` 后缀的无材料版。
- `*_materials_only.png`、`materials_detail_*.png`、`materials.json`、`icons/`、`*_备货清单.xlsx` 和 `mcoo_*.png`。工作簿模板最多填 699 行，更多材料请查看 JSON。图标缺失时核对面板。
- `render.log` 含本机路径，分享前脱敏。小样本在已缓存的 CPU 软件渲染环境实测约两分钟，大型投影可能需要十几分钟或更久。观察 `RENDER_PROGRESS`，避免重复启动。

按所有区域的联合包围盒计算 X×Y×Z，包含空气和区域间隙，支持负 Size。超过 30,000,000 格或高于 384 格会在启动前拒绝。水平跨度超过 65 个区块必定超限，更小的模型也可能因相机位置超限。客户端和内置服务器半径均设为 32 区块，上游覆盖检查另留 2 区块余量。遇到 CHUNK_COVERAGE_OUTSIDE 请按区域切小，CHUNK_LOAD_TIMEOUT 还需检查机器负载。

若下载失败，检查网络和缓存完整性。若 GLFW 初始化失败，检查 DISPLAY、Xvfb 和 Mesa。若遇到 SORT_FORCE，放大检查首视角及透明方块。客户端异常、缺图或组版失败时查看日志末尾和 RENDER_ERROR，修复后换空目录重跑，勿把部分文件当作完成结果。
