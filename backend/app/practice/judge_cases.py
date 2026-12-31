"""仅由判题端加载。公开模板、练习快照和 AI 输入不依赖此模块。"""

from copy import deepcopy

from app.practice.templates import public_template


# (题号, 题目版本, 测试集版本) -> (测试点编号, 主要知识点, 参数列表, 预期返回值)
_HIDDEN = {
    ("py-leap", "1.0", "1"): [
        ("H01", "year", [2023], False),
        ("H02", "century", [2100], False),
        ("H03", "century", [2400], True),
    ],
    ("py-mask", "1.0", "1"): [
        ("H01", "min_length", ["0123"], "0123"),
        ("H02", "leading_zero", ["0001234"], "00***34"),
        ("H03", "mask", ["A𠮷123BC"], "A𠮷***BC"),
    ],
    ("py-normalize", "1.0", "1"): [
        ("H01", "whitespace", ["\tcs\t1\n0\u00a01 "], "CS101"),
        ("H02", "whitespace", [" \t\u3000"], ""),
        ("H03", "uppercase", ["i-09z"], "I-09Z"),
    ],
    ("py-below", "1.0", "1"): [
        ("H01", "strict_less", [[7, 8, 9], 8], [7]),
        ("H02", "duplicates", [[3, 1, 3, 9, 3], 5], [3, 1, 3, 3]),
        ("H03", "order", [[2, -4, 0], 3], [2, -4, 0]),
    ],
    ("py-trim-total", "1.0", "1"): [
        ("H01", "duplicates", [[4, 4, 4, 4]], 8),
        ("H02", "duplicates", [[-2, 7, -2, 7, 1]], 6),
        ("H03", "one_left", [[-9, 0, -3]], -3),
        ("H04", "sum", [[0, 1500000000, 1600000000, 2000000000]], 3100000000),
    ],
}


def judge_cases(template_id: str, template_version: str, test_set_version: str) -> list[dict]:
    """两种语言共享同一参数与结果，调用入口取自公开模板的 languages。"""
    hidden = _HIDDEN[template_id, template_version, test_set_version]
    task = public_template(template_id, template_version)
    if task["test_set_version"] != test_set_version:
        raise ValueError("公开样例与测试集版本不一致")
    identity = dict(template_id=template_id, template_version=template_version,
                    test_set_version=test_set_version)
    public = [
        {**identity, **{k: sample[k] for k in ("test_id", "visibility", "knowledge_id", "args", "expected")}}
        for sample in task["public_output_vectors"]
    ]
    return public + [
        dict(identity, test_id=test_id, visibility="hidden", knowledge_id=knowledge_id,
             args=args, expected=expected)
        for test_id, knowledge_id, args, expected in deepcopy(hidden)
    ]
