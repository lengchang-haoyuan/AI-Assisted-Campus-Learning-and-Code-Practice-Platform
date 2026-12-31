from copy import deepcopy
import json
from pathlib import Path
from typing import Annotated

from pydantic import AfterValidator

EXERCISES = json.loads(Path(__file__).with_name("exercises.json").read_text(encoding="utf-8"))
BY_NAME = {row["name"]: row for row in EXERCISES}
EXERCISE_IDS = {row["id"] for row in EXERCISES}


def exercise_id(name: str, description: str | None) -> str | None:
    row = BY_NAME.get(name)
    return row["id"] if row and row["task"] == description else None


def published_exercise_id(name: str, description: str | None) -> str | None:
    # 公开简介可在原题之后附上学习目标，练习本身仍来自固定题库。
    return exercise_id(name, (description or "").partition("\n\n练习要点：")[0])


FUNCTION_CHECKS = [
    ("函数签名", "signature_error"), ("输入处理", "input_error"),
    ("边界条件", "boundary_error"), ("算法逻辑", "logic_error"),
    ("返回类型与结果", "return_error"), ("纯函数与静态边界", "external_io"),
]


def java_argument(value: object) -> str:
    if isinstance(value, list):
        return "new int[]{" + ", ".join(map(str, value)) + "}"
    return json.dumps(value, ensure_ascii=False)


def function_template(row: dict) -> dict:
    vectors = []
    for i, sample in enumerate(row["samples"], 1):
        vector = {"test_id": f"P{i:02}", **sample}
        # JSON 数组无法区分 list 和 tuple，明确标记题目要求的元组。
        if row["id"] in ("py-teams", "py-clock"):
            vector["tuple_result"] = True
        if row["id"] == "py-course-totals":
            vector["tuple_rows"] = True
        args = vector["args"]
        if vector.get("tuple_rows"):
            args = [list(map(tuple, args[0]))]
        expected = tuple(vector["expected"]) if vector.get("tuple_result") else vector["expected"]
        vector["call"] = row["signature"].split("(")[0] + "(" + ", ".join(map(repr, args)) + ")"
        vector["expected_repr"] = repr(expected)
        if "java_signature" in row:
            method = row["java_signature"].split("(")[0].split()[-1]
            vector["java_call"] = f"Solution.{method}({', '.join(map(java_argument, args))})"
            vector["visibility"] = "public"
        vectors.append(vector)
    task = {
        "template_id": row["id"], "template_version": "1.0", "title": row["name"],
        "function_signature": row["signature"], "task": row["task"],
        "output_fields": [], "output_contract": {"返回值": "使用 return 返回题目要求的结果。"},
        "hint": row["hint"], "source": row["source"],
        "criteria": [{"criterion_id": f"C{i:02}", "name": name, "issue_types": [issue]}
                     for i, (name, issue) in enumerate(FUNCTION_CHECKS, 1)],
        "public_output_vectors": vectors,
        "steps": [{"step_key": "understand", "title": "读题", "goal": "核对输入和预期输出。"},
                  {"step_key": "implement", "title": "编写代码", "goal": "运行样例，修改并提交代码。"}],
    }
    if "java_signature" in row:
        task["knowledge"] = row["knowledge"]
        task["test_set_version"] = row["test_set_version"]
        task["output_contract"]["双语约定"] = row["contract"]
        task["java_signature"] = row["java_signature"]
    return task

TEMPLATE_ID = "python-learning-csv"
TEMPLATE_VERSION = "1.0"

# 只发布题目与两个公开向量；评测参考代码、冻结标签及其余向量不进入运行时模板。
_TEMPLATE: dict[str, object] = {
    "template_id": TEMPLATE_ID,
    "template_version": TEMPLATE_VERSION,
    "title": "Python CSV 学习记录清洗",
    "function_signature": "summarize_records(csv_text: str) -> dict",
    "task": (
        "输入语法良好的CSV字符串；必需列record_id、duration_minutes，额外已命名列忽略。"
        "record_id须int可解析且>0；分钟空白为未知，非空须int可解析且0至1440。"
        "每行独立，不要求跨行去重，空白物理行由csv忽略。缺表头抛ValueError；"
        "非法行计invalid_count。已知0与未知分开。返回五个计数字段。"
        "函数不读写文件、不联网、不执行任意代码。平台仅静态评审，不运行学生代码。"
    ),
    "output_fields": [
        "record_count",
        "known_duration_count",
        "known_minutes",
        "missing_duration_count",
        "invalid_count",
    ],
    "output_contract": {
        "record_count": "有效行数，包括分钟未知的有效行。",
        "known_duration_count": "有效行中分钟已知的行数，包括已知的0分钟。",
        "known_minutes": "有效行中所有已知分钟的整数和。",
        "missing_duration_count": "有效行中分钟为空白、保持未知的行数。",
        "invalid_count": "未满足行有效性约束的行数，不计入有效行数和分钟。",
        "empty_valid_set": "五字段均为整数；没有有效行也返回完整五字段。",
    },
    "criteria": [
        {
            "criterion_id": "C01",
            "name": "表头约束",
            "issue_types": ["missing_header_validation"],
        },
        {
            "criterion_id": "C02",
            "name": "CSV解析与行有效性",
            "issue_types": ["row_validation", "csv_quoting"],
        },
        {
            "criterion_id": "C03",
            "name": "分类计数与NULL零值区分",
            "issue_types": ["counting", "zero_as_missing", "unknown_as_known"],
        },
        {"criterion_id": "C04", "name": "已知分钟累加", "issue_types": ["sum_error"]},
        {
            "criterion_id": "C05",
            "name": "空有效集的完整返回",
            "issue_types": ["empty_result_contract"],
        },
        {"criterion_id": "C06", "name": "纯函数与静态边界", "issue_types": ["external_io"]},
    ],
    "public_output_vectors": [
        {
            "test_id": "T01",
            "input_csv": "record_id,duration_minutes\n1,30\n2,\n3,0\n4,nope\n",
            "expected": {
                "record_count": 3,
                "known_duration_count": 2,
                "known_minutes": 30,
                "missing_duration_count": 1,
                "invalid_count": 1,
            },
        },
        {
            "test_id": "T04",
            "input_csv": "record_id,duration_minutes\n1,1440\n2,-1\n3,1441\n4,1.5\n0,30\n",
            "expected": {
                "record_count": 1,
                "known_duration_count": 1,
                "known_minutes": 1440,
                "missing_duration_count": 0,
                "invalid_count": 4,
            },
        },
    ],
    "steps": [
        {
            "step_key": "understand",
            "title": "理解题目",
            "goal": "理解表头、逐行有效性、未知与已知零，以及五个返回字段；等待本人确认理解。",
        },
        {
            "step_key": "implement",
            "title": "自行实现",
            "goal": "给出实现顺序和自查方向，等待学生提交；不代写完整函数，不代替学生确认完成。",
        },
    ],
}


_GROUP = deepcopy(_TEMPLATE)
_GROUP.update(
    template_id="python-group-csv",
    title="Python CSV 分组时长统计",
    function_signature="group_minutes(csv_text: str) -> dict",
    task=(
        "输入语法良好的 CSV。缺少 category 或 duration_minutes 表头时抛出 ValueError。"
        "逐行去除两列首尾空白，类别只接受 study 和 practice。分钟留空为未知，"
        "否则须可用 int 解析且在 0 至 1440 之间。类别或分钟非法的行只计一次无效，"
        "其余行按类别累计已知分钟，并统计已知和未知行数。重复行独立处理。"
        "只返回以下五个整数字段，无有效行时全部为 0。函数不读写文件、不联网。"
    ),
    output_contract={
        "study_minutes": "study 类别的已知分钟之和。",
        "practice_minutes": "practice 类别的已知分钟之和。",
        "known_count": "两类有效行中分钟已知的行数，包含 0 分钟。",
        "missing_count": "两类有效行中分钟为空白的行数。",
        "invalid_count": "类别或分钟不符合要求的行数。",
    },
    public_output_vectors=[
        {"test_id": "G01", "input_csv": "category,duration_minutes\nstudy,15\npractice,20\nstudy,5\npractice,0\nstudy,\n",
         "expected": {"study_minutes": 20, "practice_minutes": 20, "known_count": 4, "missing_count": 1, "invalid_count": 0}},
        {"test_id": "G02", "input_csv": "category,duration_minutes\nother,5\npractice,-1\nstudy,1441\n practice ,1440\n",
         "expected": {"study_minutes": 0, "practice_minutes": 1440, "known_count": 1, "missing_count": 0, "invalid_count": 3}},
    ],
)
_GROUP["output_fields"] = list(_GROUP["output_contract"])
_GROUP["criteria"][1]["name"] = "CSV 解析、类别与分钟校验"
_GROUP["criteria"][3]["name"] = "按 study 和 practice 分别累加有效分钟，检查类别串算或漏算"
_GROUP["steps"][0]["goal"] = "理解类别约束、分组累加规则和未知分钟的处理。"

# 已有会话按原版本回放。停用时只从可选目录移除，保留历史定义。
_TEMPLATES = {(t["template_id"], t["template_version"]): t for t in (_TEMPLATE, _GROUP)}
_TEMPLATES.update({(row["id"], "1.0"): function_template(row) for row in EXERCISES})
ACTIVE_TEMPLATES = tuple(_TEMPLATES)


def known_template(value: str) -> str:
    if (value, TEMPLATE_VERSION) not in _TEMPLATES:
        raise ValueError("未知的练习题号")
    return value


TemplateId = Annotated[str, AfterValidator(known_template)]


def get_template(template_id: str = TEMPLATE_ID, template_version: str = TEMPLATE_VERSION) -> dict:
    return deepcopy(_TEMPLATES[template_id, template_version])


def public_template(template_id: str, template_version: str) -> dict:
    task = get_template(template_id, template_version)
    body = "raise NotImplementedError('请在这里实现函数')" if template_id in EXERCISE_IDS else "pass"
    task["starter_code"] = f"def {task['function_signature']}:\n    {body}\n"
    if "java_signature" in task:
        signature = task.pop("java_signature")
        task["languages"] = {
            "python": {"signature": task["function_signature"], "starter_code": task["starter_code"],
                       "entrypoint": task["function_signature"].split("(")[0]},
            "java": {"signature": signature,
                     "starter_code": "public class Solution {\n    " + signature +
                                     " {\n        throw new UnsupportedOperationException();\n    }\n}\n",
                     "entrypoint": "Solution." + signature.split("(")[0].split()[-1]},
        }
    return task
