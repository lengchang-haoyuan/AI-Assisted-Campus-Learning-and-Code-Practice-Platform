"""只在受限镜像内运行。stdout 只传函数返回值。"""

import json
import sys

name, args = json.loads(sys.stdin.buffer.readline())
source = sys.stdin.buffer.read()
result_stream = sys.stdout
sys.stdout = sys.stderr
try:
    program = compile(source, "submission.py", "exec")
except SyntaxError as error:
    print(error.lineno or 0, file=result_stream)
    sys.exit(20)

namespace = {"__name__": "submission"}
try:
    exec(program, namespace)
    result = namespace[name](*args)
    if type(result) not in (int, str, bool, list) or (
        type(result) is list and any(type(x) is not int for x in result)
    ):
        result = None
    print(json.dumps(result, allow_nan=False), file=result_stream)
except MemoryError:
    sys.exit(21)
except BaseException:
    sys.exit(22)
