"""Ubuntu 判题进程专用。只通过标准输入交付源码、编译产物和单个用例。"""

import os
import re
import selectors
import subprocess
import time
from uuid import uuid4

from judge.protocol import case_input, compare_output

IMAGES = {"python": "scholarhub-python:3.12.12", "java": "scholarhub-java:21.0.9-10"}
LABEL = "org.scholarhub.judge=stage02"
LIMITS = [
    "--pull=never", "--network=none", "--read-only", "--user=65534:65534",
    "--cap-drop=ALL", "--security-opt=no-new-privileges", "--pids-limit=64",
    "--cpus=1", "--memory=384m", "--memory-swap=384m",
    "--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=32m,mode=1777",
    "--ipc=none", "--ulimit=nofile=128:128", "--log-driver=none",
]


def docker(*args: str) -> str:
    result = subprocess.run(["docker", *args], capture_output=True, check=True, timeout=15)
    return result.stdout.decode().strip()


def ready() -> None:
    docker("image", "inspect", "--format", "{{.Id}}", *IMAGES.values())


def cleanup() -> None:
    for container in docker("ps", "-aq", "--filter", "label=" + LABEL).splitlines():
        docker("rm", "-f", container)


def exchange(process, payload, seconds, max_output):
    deadline = time.monotonic() + seconds
    output, errors = bytearray(), bytearray()
    remaining = memoryview(payload)
    with selectors.DefaultSelector() as pipes:
        pipes.register(process.stdin, selectors.EVENT_WRITE)
        pipes.register(process.stdout, selectors.EVENT_READ, output)
        pipes.register(process.stderr, selectors.EVENT_READ, errors)
        while pipes.get_map():
            events = pipes.select(max(0, deadline - time.monotonic()))
            if not events or time.monotonic() >= deadline:
                return "timeout", b"", b""
            for key, _ in events:
                if key.fileobj == process.stdin:
                    try:
                        remaining = remaining[os.write(key.fd, remaining[:4096]):]
                    except BrokenPipeError:
                        remaining = b""
                    if not remaining:
                        pipes.unregister(key.fd)
                        process.stdin.close()
                    continue
                chunk = os.read(key.fd, 8192)
                if not chunk:
                    pipes.unregister(key.fd)
                else:
                    key.data.extend(chunk)
                    if len(output) > max_output or len(errors) > 16384:
                        return "resource_limit", b"", b""
    return None, bytes(output), bytes(errors)


def execute(language: str, payload: bytes, *, compile_java=False):
    name = "scholarhub-judge-" + uuid4().hex
    mode = ["compile" if compile_java else "run"] if language == "java" else []
    docker("create", "-i", "--name", name, "--label", LABEL, *LIMITS, IMAGES[language], *mode)
    try:
        start = time.monotonic()
        with subprocess.Popen(["docker", "start", "-ai", name], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
            try:
                kind, output, errors = exchange(proc, payload, 12 if compile_java else 4,
                                                512 * 1024 if compile_java else 16384)
                if not kind:
                    proc.wait(timeout=2)
            finally:
                if proc.poll() is None:
                    proc.kill()
        ms = round((time.monotonic() - start) * 1000)
        if kind:
            return kind, b"", ms
        state = docker("inspect", "-f", "{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}", name)
        status, code, oom = state.split()
        if status != "exited" or int(code) != proc.returncode:
            raise RuntimeError("容器未正常启动")
        if oom == "true" or code == "21":
            return "resource_limit", b"", ms
        if code == "20" and (compile_java or language == "python"):
            return "compile_error", errors if compile_java else output, ms
        if code != "0":
            return "runtime_error", b"", ms
        return "ok", output, ms
    finally:
        docker("rm", "-f", name)


def grade(job: dict) -> dict:
    language = job["language"]
    source = job["code"].encode()
    compile_ms = None
    if language == "java":
        kind, source, compile_ms = execute(language, source, compile_java=True)
        if kind != "ok":
            if kind == "runtime_error":
                raise RuntimeError("编译工具异常")
            line = re.search(rb"Solution.java:(\d{1,6}):", source)
            diagnostic = "Java 编译失败，请检查 Solution 类、语法和方法签名"
            if line:
                diagnostic = f"Solution.java 第 {int(line[1])} 行编译失败，请检查语法"
            if kind != "compile_error":
                diagnostic = "resource_limit"
            return dict(elapsed_ms=0, compile_ms=compile_ms, compile_error=diagnostic, results=None)
    results, actual = {}, {}
    elapsed = 0
    for case in job["cases"]:
        data = case_input(job["entrypoint"], case["args"])
        payload = data + (b"\n" if language == "python" else b"") + source
        kind, output, ms = execute(language, payload)
        elapsed += ms
        if kind == "compile_error":
            return dict(elapsed_ms=0, compile_ms=ms, compile_error="Python 语法错误，请检查函数定义和缩进", results=None)
        if kind == "ok":
            kind, display = compare_output(output, case)
            if display is not None:
                actual[case["test_id"]] = display
        results[case["test_id"]] = (kind, ms)
    return dict(elapsed_ms=elapsed, compile_ms=compile_ms, results=results, actual=actual)
