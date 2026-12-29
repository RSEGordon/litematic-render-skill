"""Local combined service client. Default operation is read-only."""
import argparse
from pathlib import Path
import re
import sys
import time
import zipfile

import requests

BASE = "http://127.0.0.1:19995/tools/litematic_render/"
session = requests.Session()
session.trust_env = False


def call(path, **kwargs):
    response = session.request("POST" if "files" in kwargs else "GET", BASE + path,
                               allow_redirects=False, timeout=(5, 120), **kwargs)
    if response.status_code != 200:
        try:
            reason = response.json().get("error")
        except ValueError:
            reason = response.reason
        raise RuntimeError(f"HTTP {response.status_code} {reason}")
    return response


def status(task):
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", task):
        raise ValueError("无效任务 ID")
    data = call(f"{task}/status").json()
    print("GET status 200", data["status"], flush=True)
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--upload", type=Path)
    group.add_argument("--task")
    parser.add_argument("--zip", type=Path)
    args = parser.parse_args()
    task = args.task
    if not task and not args.upload:
        page = call("?_hf_content=1")
        print("GET list 200")
        match = re.search(r'"id"\s*:\s*"([a-f0-9]{12,16})"', page.text)
        if not match:
            sys.exit("未找到已有任务，无法验证状态接口")
        status(match[1])
        return
    if args.zip and args.zip.exists():
        parser.error("ZIP 已存在，请换路径")
    if args.upload:
        if args.upload.suffix.lower() != ".litematic":
            parser.error("请选择 .litematic 文件")
        with args.upload.open("rb") as stream:
            task = call("upload", files={"litematic": (args.upload.name, stream)}).json()["task_id"]
        print("task_id", task, flush=True)
    deadline = time.monotonic() + 3600
    while True:
        data = status(task)
        if data["status"] == "failed":
            sys.exit(data.get("error") or "渲染失败，请查任务日志")
        if not args.zip:
            return
        if data["status"] == "complete":
            break
        if time.monotonic() >= deadline:
            sys.exit("等待超过一小时，请用 --task 续查")
        time.sleep(10)
    with call(f"{task}/download/zip", stream=True) as response, args.zip.open("xb") as out:
        try:
            for block in response.iter_content(1024 * 1024):
                out.write(block)
            out.flush()
            with zipfile.ZipFile(args.zip) as archive:
                if not archive.namelist() or archive.testzip():
                    raise ValueError("ZIP 空或损坏")
        except BaseException:
            args.zip.unlink()
            raise
    print(args.zip)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        sys.exit(f"服务请求失败：{exc}")
