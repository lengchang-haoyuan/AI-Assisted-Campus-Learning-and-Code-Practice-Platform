"""在 Ubuntu 的 backend 目录运行 python3 -m tests.verify_judge_images。"""

import json
import subprocess
import sys


def fixtures():
    from app.practice.judge_cases import judge_cases
    from app.practice.templates import public_template
    from tests.judge_samples import SOLUTIONS, sample

    for key in SOLUTIONS:
        task = public_template(key, "1.0")
        for lang, spec in task["languages"].items():
            for wrong in (False, True):
                yield key, wrong, dict(language=lang, code=sample(key, lang, wrong),
                                       entrypoint=spec["entrypoint"],
                                       cases=judge_cases(key, "1.0", task["test_set_version"]))


def verify():
    from judge.protocol import case_input
    from judge.sandbox import LABEL, docker, execute, grade, ready

    ready()
    jobs = json.loads(subprocess.check_output(
        [".venv/Scripts/python.exe", "-X", "utf8", "-m", "tests.verify_judge_images", "--cases"]
    ))
    for key, wrong, job in jobs:
        if sys.argv[1:] and key not in sys.argv[1:]:
            continue
        result = grade(job)
        points = result["results"]
        assert points and all(kind in ("passed", "wrong_answer") for kind, _ in points.values()), (key, result)
        passed = sum(kind == "passed" for kind, _ in points.values())
        assert (passed != len(points)) == wrong, (key, job["language"], wrong)
        assert all(k.startswith("P") for k in result["actual"])
        print(key, job["language"], "wrong" if wrong else "correct", f"{passed}/{len(points)}",
              result["compile_ms"], result["elapsed_ms"], flush=True)
    if not sys.argv[1:] or "limits" in sys.argv:
        error = grade(dict(language="java", code="public class Solution { broken }"))
        assert error["results"] is None and "编译失败" in error["compile_error"]
        probe = case_input("probe", []) + b"\n"
        code = b"""
def probe():
    import os, socket
    assert os.getuid() == 65534 and os.statvfs('/').f_flag & os.ST_RDONLY
    assert [name for _, name in socket.if_nameindex()] == ['lo']
    status = open('/proc/self/status').read()
    assert 'NoNewPrivs:\\t1' in status and 'Seccomp:\\t2' in status and 'CapEff:\\t0000000000000000' in status
    assert int(open('/sys/fs/cgroup/memory.max').read()) == 384 * 1024**2
    assert int(open('/sys/fs/cgroup/pids.max').read()) == 64
    quota, period = open('/sys/fs/cgroup/cpu.max').read().split()
    assert int(quota) == int(period)
    print('passed')
    return 3
"""
        assert execute("python", probe + code)[:2] == ("ok", b"3\n")
        assert execute("python", probe + b"def probe(): print('x'*20000)")[0] == "resource_limit"
        assert execute("python", probe + b"def probe(): raise ValueError()")[0] == "runtime_error"
        assert execute("python", probe + b"def probe():\n    while True: pass")[0] == "timeout"
        print("compile error, isolation, output, runtime error, timeout OK")
    assert not docker("ps", "-aq", "--filter", "label=" + LABEL)


if __name__ == "__main__":
    if sys.argv[1:] == ["--cases"]:
        print(json.dumps(list(fixtures())))
    else:
        verify()
