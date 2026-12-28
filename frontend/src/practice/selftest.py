"""在独立命名空间运行草稿，结果仅供浏览器显示。"""

import contextlib
import io
import json
import sys
import traceback


class Console(io.StringIO):
    def write(self, text):
        if self.tell() + len(text) > 16000:
            raise RuntimeError("控制台输出已超过 16000 字符，请减少打印内容。")
        return super().write(text)


def show_error(exc):
    frames = traceback.extract_tb(exc.__traceback__)
    user_frames = [frame for frame in frames if frame.filename == "main.py"]
    return "".join(traceback.format_list(user_frames) + traceback.format_exception_only(exc))[-3000:]


def run_case(program, case, function_name):
    try:
        # 按模块加载，跳过脚本入口，并让各样例拥有各自的全局变量。
        scope = {"__name__": "practice_solution", "__file__": "main.py"}
        exec(program, scope)
        function = scope.get(function_name)
        if not callable(function):
            raise ValueError(f"请定义 {function_name} 函数，或选择「运行脚本」。")
        if "args" in case:
            args = case["args"]
            if case.get("tuple_rows"):
                args = [list(map(tuple, args[0]))]
            actual = function(*args)
        else:
            actual = function(case["input_csv"])
        text = json.dumps(actual, ensure_ascii=False, indent=2, allow_nan=False)
        if len(text) > 8000:
            raise ValueError("返回值过长，请只返回题目要求的结果。")
        if "args" in case:
            expected = case["expected"]
            expected_type = tuple if case.get("tuple_result") else type(expected)
            # 避免 Python 将 True 和 1 视为相同，也检查嵌套列表的元素类型。
            matched = type(actual) is expected_type and json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True)
            return {"actual": repr(actual), "matched": matched}
        valid = isinstance(actual, dict) and all(type(v) is int for v in actual.values())
        if not valid:
            return {"actual": text, "error": "请返回由整数组成的字典。"}
        if "expected" not in case:
            return {"actual": text}
        return {"actual": text, "matched": actual == case["expected"]}
    except EOFError as exc:
        return {"error": show_error(exc) + '请使用函数参数读取样例，把 input() 放在 if __name__ == "__main__": 中。'}
    except BaseException as exc:
        return {"error": show_error(exc)}


def run(request):
    console = Console()
    result = {"cases": []}
    previous_stdin = sys.stdin
    with contextlib.redirect_stdout(console), contextlib.redirect_stderr(console):
        try:
            program = compile(request["code"], "main.py", "exec")
            sys.stdin = io.StringIO(request["stdin"])
            if request["cases"]:
                result["cases"] = [run_case(program, case, request["functionName"]) for case in request["cases"]]
            else:
                exec(program, {"__name__": "__main__", "__file__": "main.py"})
        except BaseException as exc:
            result["error"] = show_error(exc)
        finally:
            sys.stdin = previous_stdin
    result["console"] = console.getvalue()
    return json.dumps(result, ensure_ascii=False)


run(json.loads(request_json))
