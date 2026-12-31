"""可信进程负责比较。每次只传一个用例的参数，不发送答案。"""

import base64
import json


def case_input(entrypoint: str, args: list) -> bytes:
    if entrypoint.startswith("Solution."):
        # Java 入口按签名解码字符串、整数或整数数组，无需外部 JSON 包。
        def encode(value):
            if isinstance(value, list):
                return ",".join(map(str, value))
            return str(value)

        fields = [base64.b64encode(encode(arg).encode()).decode() for arg in args]
        return ("\t".join([entrypoint, *fields]) + "\n").encode()
    return json.dumps([entrypoint, args], ensure_ascii=False).encode()


def compare_output(data: bytes, case: dict) -> tuple[str, str | None]:
    try:
        actual = json.loads(data)
    except (ValueError, RecursionError):
        return "runtime_error", None
    expected = case["expected"]
    matches = type(actual) is type(expected) and actual == expected
    if isinstance(actual, list):
        matches = matches and all(type(item) is int for item in actual)
    if matches:
        return "passed", None
    # 不回显日志、任意嵌套对象或隐藏点的实际返回值。
    if case["visibility"] != "public" or isinstance(actual, dict):
        return "wrong_answer", None
    return "wrong_answer", json.dumps(actual, ensure_ascii=True)[:160]
