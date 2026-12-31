"""仅供隔离验收的合成源码，不能加入镜像或公开模板。"""

from app.practice.templates import public_template


# 每种语言一组正确实现和针对同一边界的错误实现。
SOLUTIONS = {
    "py-leap": (
        ("return year % 400 == 0 or (year % 4 == 0 and year % 100 != 0)", "return year % 4 == 0"),
        ("return year % 400 == 0 || (year % 4 == 0 && year % 100 != 0);", "return year % 4 == 0;"),
    ),
    "py-mask": (
        ("return code[:2] + '*' * (len(code) - 4) + code[-2:]", "return code[:2] + '*' + code[-2:]"),
        ("""int n = code.codePointCount(0, code.length());
            return code.substring(0, code.offsetByCodePoints(0, 2)) + "*".repeat(n - 4)
                + code.substring(code.offsetByCodePoints(0, n - 2));""",
         'return code.substring(0, 2) + "*" + code.substring(code.length() - 2);'),
    ),
    "py-normalize": (
        ("return ''.join(code.split()).upper()", "return code.replace(' ', '').upper()"),
        (r'return code.replaceAll("[\\p{javaWhitespace}\\p{Z}\\x85]", "").toUpperCase(java.util.Locale.ROOT);',
         'return code.replace(" ", "").toUpperCase(java.util.Locale.ROOT);'),
    ),
    "py-below": (
        ("return [n for n in nums if n < limit]", "return [n for n in nums if n <= limit]"),
        ("return java.util.Arrays.stream(nums).filter(n -> n < limit).toArray();",
         "return java.util.Arrays.stream(nums).filter(n -> n <= limit).toArray();"),
    ),
    "py-trim-total": (
        ("return sum(scores) - min(scores) - max(scores)",
         "return sum(n for n in scores if n != max(scores)) - min(scores)"),
        ("""java.util.IntSummaryStatistics s = java.util.Arrays.stream(scores).summaryStatistics();
            return s.getSum() - s.getMin() - s.getMax();""",
         """java.util.IntSummaryStatistics s = java.util.Arrays.stream(scores).summaryStatistics();
            return java.util.Arrays.stream(scores).filter(n -> n != s.getMax()).asLongStream().sum() - s.getMin();"""),
    ),
}


def sample(template_id: str, language: str, wrong: bool = False) -> str:
    template = public_template(template_id, "1.0")["languages"][language]
    python, java = SOLUTIONS[template_id]
    if language == "python":
        return f"def {template['signature']}:\n    {python[wrong]}\n"
    return "public class Solution {\n    " + template["signature"] + " {\n        " + java[wrong] + "\n    }\n}\n"
