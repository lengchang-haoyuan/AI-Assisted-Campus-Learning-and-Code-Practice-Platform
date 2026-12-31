from unittest import TestCase

from app.practice.judge_cases import judge_cases
from judge.protocol import case_input, compare_output


class JudgeProtocolTests(TestCase):
    def test_types_and_untrusted_output(self):
        leap = judge_cases("py-leap", "1.0", "1")[0]
        self.assertEqual(compare_output(b"true", leap), ("passed", None))
        for value in (b"1", b'"passed"', b'{"passed":true}', b"passed\ntrue"):
            self.assertNotEqual(compare_output(value, leap)[0], "passed")
        self.assertEqual(compare_output(b"[true]", {"visibility": "public", "expected": [1]})[0], "wrong_answer")

    def test_only_public_failures_have_actual_values(self):
        cases = judge_cases("py-trim-total", "1.0", "1")
        self.assertEqual(compare_output(b"6", cases[0]), ("wrong_answer", "6"))
        self.assertEqual(compare_output(b"6", cases[-1]), ("wrong_answer", None))
        self.assertEqual(compare_output(b"14", cases[0]), ("passed", None))
        self.assertEqual(case_input("Solution.normalize", [""]), b"Solution.normalize\t\n")
        self.assertEqual(case_input("Solution.below", [[], 2]), b"Solution.below\t\tMg==\n")
