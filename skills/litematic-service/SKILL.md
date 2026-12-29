---
name: litematic-service
description: 通过本机 combined 服务上传 .litematic 投影、查询已有任务、轮询并下载工程图 ZIP。适用于用户明确要走本机服务或取回队列结果时。
---

# 使用本机投影服务

在本技能目录执行，需 Python 3.11+ 和 `python3 -m pip install requests`。固定访问 `http://127.0.0.1:19995/tools/litematic_render/`，禁用代理和重定向。该服务须已在同一机器上运行。

## 只读检查

```bash
python3 scripts/service.py
python3 scripts/service.py --task TASK_ID
python3 scripts/service.py --task TASK_ID --zip ./result.zip
```

无参数时 GET `?_hf_content=1` 读取任务列表，从内嵌 JSON 选一个已有 ID，再 GET `<id>/status`。HTTP 200 表示接口可用，任务本身可能是 failed。列表为空或页面结构改变时，用已知 ID 查状态。只做连通性测试时不要上传文件。

## 提交并取回

用户要求通过服务渲染时才执行上传。投影和产物将留在服务中。

```bash
python3 scripts/service.py --upload "/path/to/model.litematic" --zip "./result.zip"
```

1. POST `upload`，multipart 文件字段为 `litematic`，接口另支持可选表单字段 `name`、`author`、`version`。保存返回的 `task_id`。连接中断时先查任务列表，避免重复提交。
2. GET `<id>/status`。省略 `--zip` 只查一次。指定 ZIP 时每 10 秒查询，queued 和 rendering 继续等，failed 读取 error，必要时 GET `<id>/log_tail`。超过一小时改用 `--task` 续查。
3. complete 后 GET `<id>/download/zip`，保存并校验压缩包。指定已存在的父目录和新文件名。服务打包顶层产物，ZIP 不含 views 子目录。如需 13 张原始截图，选本地客户端技能。

连接被拒绝时确认地址和部署位置，不要自行重启服务。400 检查扩展名和表单，404 检查 ID 与产物是否存在。413 检查文件是否超过 100 MiB、联合包围盒是否超过 30,000,000 格、Y 是否超过 384 格。先拆分再提交。上传通过后仍可能因 32 区块视距失败，查看区块覆盖日志。不要向无关人员转发任务列表、服务内部路径和原始日志。
