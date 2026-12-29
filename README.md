# Litematic Render Skills

让 agent 把 Minecraft Java 版的 `.litematic` 投影做成多视角工程图和备货清单。

| 场景 | 选用 | 数据去向 |
| --- | --- | --- |
| 自己的电脑能启动 Minecraft，想拿到全部 13 张原图 | [本地客户端](skills/litematic-client/SKILL.md) | 本机临时世界，结果写入指定目录 |
| 本机已部署 combined，想复用队列或取回已有任务 | [本地服务](skills/litematic-service/SKILL.md) | 上传后进入本机服务的持久任务列表 |

两条路线都保留原游戏渲染。客户端版无需部署 Web 服务，仍有 3000 万格、世界高度和 32 区块视距限制。超大投影请先分区导出。

## 安装

```bash
git clone https://github.com/RSEGordon/litematic-render-skill.git
cd litematic-render-skill
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r skills/litematic-client/requirements.txt requests
```

将需要的 `skills/litematic-*` 子目录整体复制或链接到 agent 的技能目录，如 `~/.codex/skills/`。让 agent 使用安装了相应依赖的 Python。只用服务版时只需安装 requests。

## 运行

在 Linux 上准备 JDK 25、Git、tar、Noto CJK 字体和 OpenGL。无显示器时安装 Xvfb、xauth 和 Mesa。按[客户端说明](skills/litematic-client/SKILL.md)设置 JAVA_HOME，首次运行需要联网获取上游项目、Gradle 和游戏资产。

```bash
python skills/litematic-client/scripts/render.py ./example.litematic ./output
# 以下为独立的服务检查，只读
python skills/litematic-service/scripts/service.py
```

两个目录各自包含 SKILL.md 和入口脚本。边界测试在 `tests/`，运行 `python -m unittest discover -s tests`。实测结果见 [REPORT.md](REPORT.md)。

## 来源和许可

本仓库使用 [MIT](LICENSE)。[litematic_render](https://github.com/RSEGordon/litematic_render/tree/0640d5889ba302567e0778849ad3a61b23d61903) 由 RSEGordon 开发，采用 MIT。脚本从该提交提取 Fabric 项目及 2.0.1 组版器。

- [WikiRenderer](https://modrinth.com/project/7x65n82E) 由 Pigicial 开发，MIT，提供离屏渲染 API。其上游 [Isometric Renders](https://github.com/gliscowo/isometric-renders) 由 gliscowo 开发，MIT。
- [Litematica](https://github.com/maruohon/litematica) 由 masaruohon / maruohon 开发，LGPL-3.0。本工具读取其文件格式，未包含其代码。
- Minecraft 及资产归 Mojang 所有，使用须遵守 [Minecraft EULA](https://www.minecraft.net/eula)。本仓库不分发游戏、模组、Gradle 二进制文件或样本。第三方组件沿用各自许可。
