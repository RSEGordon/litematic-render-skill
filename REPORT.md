# 投影渲染技能验收记录

2026-12-29 · [RSEGordon/litematic-render-skill](https://github.com/RSEGordon/litematic-render-skill) · MIT

## 路线与隔离

山风科技提出的纯 Python / ModernGL 方案适合探索大范围预览，但按建议中的说明，方块实体、光照和告示牌文字会有取舍。本次保留 Minecraft 26.2、Fabric、WikiRenderer 2.5.3 和上游 2.0.1 组版器，未测试替代渲染器。

客户端技能免去 combined 部署、HTTP 上传大小限制和服务队列。上游 Git 仓库只用来读取已公开提交，临时项目独立构建和运行。生产工作树另有未提交的图标分页与蓝图缩放修改，未复制或发布。服务技能只访问本机回环地址。本次没有修改生产项目、正式任务或服务进程。公开 main 从独立根提交开始，交接文件未进入公开历史。

## A · 真实客户端

在仓库根目录运行。样本为 556 字节。验收使用已有 Gradle 缓存的独立副本，JDK 25.0.1、Python 3.11.15、Xvfb 和 Mesa llvmpipe。复现时将路径换为自己的输入和缓存，输出目录必须为空。

```bash
export JAVA_HOME=/opt/java/jdk-25.0.1 GRADLE_USER_HOME="$HOME/.cache/lrs-test"
unset DISPLAY
time python3 skills/litematic-client/scripts/render.py \
  "$HOME/litematic_render_tasks/raw/极简3X3电梯_电梯.litematic" \
  /tmp/lrs-final --repo ../litematic_render --offline
```

首次试跑在 /tmp/lrs-check1 用时 134.5 秒，出现 SORT_FORCE，随后 SORT_DONE，首张重拍。检查纸图、蓝图缩略图可见电梯结构和材料面板。第二次在 /tmp/lrs-acceptance 用时 81.4 秒。额外读取工作簿发现上游公式重复等号、旧缓存和总计范围过短，现由客户端脚本规范化公式、清除公式缓存并开启打开时重算。以下为修正后重新实跑的输出。

```text
尺寸 (5, 7, 5)，Xvfb，日志 /tmp/lrs-final/render.log
提示：上游触发排序等待上限，请核对透明方块和首视角
完成 13/13，纸图、蓝图、材料面板及备货清单已验证，耗时 136.9s

real	2m17.171s
user	0m11.850s
sys	0m0.528s
```

最终日志出现 SORT_FORCE 后一秒即为 SORT_DONE。人工检查了首视角和纸图缩略图，玻璃可见。以下附加校验需要 openpyxl。逐行比对材料名、数量和 JSON，并检查公式及重算标志。

```console
$ python3 tests/check_sample.py /tmp/lrs-final
views 13 {(1362, 1770), (1124, 1399), (1904, 1904), (1124, 1540)}
materials 6 56 C2 =B2/64 I2 =SUM(B2:B700) recalc True
$ (cd /tmp/lrs-final && ls *_overview*.png *_materials_only.png *.xlsx)
极简3X3电梯_电梯_materials_only.png
极简3X3电梯_电梯_overview.png
极简3X3电梯_电梯_overview_no_materials.png
极简3X3电梯_电梯_overview_paper.png
极简3X3电梯_电梯_overview_paper_no_materials.png
极简3X3电梯_电梯_备货清单.xlsx
$ grep -E 'BUILD SUCCESSFUL|CHUNK_DISTANCE_CONFIG|sheets written' /tmp/lrs-final/render.log
CHUNK_DISTANCE_CONFIG clientRender=32 serverView=32 serverSimulation=32 effectiveView=32 safety=2
BUILD SUCCESSFUL in 2m 8s
[assemble] sheets written ((2539, 2665))
 ```

## B · 生产服务只读

```console
$ python3 skills/litematic-service/scripts/service.py
GET list 200
GET status 200 failed
```

两次 GET 都成功。failed 是抽到的历史任务本身的状态。没有发起上传、重试或下载。上传、轮询、ZIP 下载和 413 处理仅用模拟响应测试。

## 限制与测试

```console
$ python3 -m unittest discover -s tests 2>&1 | tail -5
..
----------------------------------------------------------------------
Ran 6 tests in 0.006s

OK
$ for s in skills/*; do python3 ~/.codex/skills/.system/skill-creator/scripts/quick_validate.py "$s"; done
Skill is valid!
Skill is valid!
$ PYTHONPATH=skills/litematic-client/scripts python3 -c 'from render import check_size; check_size((194,201,770))'
```

最后一条的异常末行如下。

```text
ValueError: 194×201×770 共 30,025,380 格，超过 30,000,000 格上限，请分区导出
```

保留联合包围盒 3000 万格、高度 384 格和 32 区块半径限制。大样本仅复现尺寸判断，没有实际载入 3000 万格世界。运行时覆盖通过只验证了小样本，未实测超视距的大投影。没有在空缓存主机完整下载游戏资产。另用脚本 project() 验证 GitHub 固定提交可拉取并提取 gradlew 和 fabric.mod.json。工作簿经 openpyxl 校验，未在 Excel 桌面端重算。

## 发布检查

第一次推送后执行以下命令，后续提交补充了工作簿修正、测试和本报告。

```console
$ gh repo view RSEGordon/litematic-render-skill --json url,visibility
{"url":"https://github.com/RSEGordon/litematic-render-skill","visibility":"PUBLIC"}
$ gh api repos/RSEGordon/litematic-render-skill/commits/main --jq '.sha'
9463bbc65d419b77ec3e1021f5cb179c6252dc60
$ gh api repos/RSEGordon/litematic-render-skill/contents --jq '.[].name'
.gitignore
LICENSE
README.md
skills
tests
```

公开仓库只跟踪源码、说明、依赖清单、测试和许可。用 `git ls-tree -rl HEAD` 可复核路径和字节数，用 `git status --short` 检查工作树。未提交游戏资源、样本、输出、日志、缓存或凭据。
