"""从 backend 在 Ubuntu 运行，Windows 子进程仅负责本机数据库协议。"""

import argparse
import json
import signal
import subprocess
import sys
import time

from judge.sandbox import cleanup, grade, ready


def stop(*_):
    raise KeyboardInterrupt


def run(once: bool):
    signal.signal(signal.SIGTERM, stop)
    with subprocess.Popen(
        [".venv/Scripts/python.exe", "-X", "utf8", "-m", "judge.bridge"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8",
    ) as client:
        if client.stdout.readline().strip() != "ready":
            sys.exit("未取得判题库连接或独占锁。")
        offline = True
        while True:
            try:
                ready()
                if offline:
                    cleanup()
                    offline = False
            except (OSError, subprocess.SubprocessError):
                if once:
                    sys.exit("Docker 或本地镜像不可用，未领取任务。")
                if not offline:
                    print("Docker 暂不可用，任务保留在队列中。", flush=True)
                offline = True
                time.sleep(5)
                continue
            client.stdin.write("claim\n")
            client.stdin.flush()
            line = client.stdout.readline()
            if not line:
                sys.exit("判题库连接已关闭。")
            job = json.loads(line)
            if job:
                print(f"run={job['run_id']} running", flush=True)
                try:
                    result = grade(job)
                except (subprocess.SubprocessError, OSError, RuntimeError, ValueError):
                    # 引擎中断时保留 running，由下次持锁启动恢复。
                    try:
                        ready()
                    except (OSError, subprocess.SubprocessError):
                        sys.exit("引擎中断，重启进程后自动恢复。")
                    result = {"elapsed_ms": 0, "results": None}
                client.stdin.write(json.dumps(result) + "\n")
                client.stdin.flush()
                status = client.stdout.readline().strip()
                if not status:
                    sys.exit("判题结果未确认，重启后检查任务。")
                print(f"run={job['run_id']} {status}", flush=True)
            if once:
                return
            if not job:
                time.sleep(2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true", help="最多处理一个任务")
    try:
        run(parser.parse_args().once)
    except KeyboardInterrupt:
        print("已停止，未完成任务将在下次启动时恢复。")
