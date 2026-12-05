"""check.py 的用例：每类错误各造一例，确认都能报出。运行：python3 -I -m unittest discover tools"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check import check  # noqa: E402

HEAD = "# t\n---\nname: t\ncolumns: [{}]\n...\n"


def make_repo(files: dict[str, tuple[str, str]]) -> Path:
    root = Path(tempfile.mkdtemp())
    base = {
        "schemes/wubi86/chars/level1.dict.yaml": ("text, code, weight", "工\taaaa\t30\n期\tadwe\t30\n"),
        "schemes/wubi86/extra_codes.dict.yaml": ("text, code", ""),
        "words/base.dict.yaml": ("text, weight", "工期\t10\n"),
    }
    base.update(files)
    for rel, (cols, body) in base.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes((HEAD.format(cols) + body).encode("utf-8"))
    return root


class CheckTest(unittest.TestCase):
    def assert_reports(self, files, needle):
        errors = check(make_repo(files), None, None)
        self.assertTrue(any(needle in e for e in errors), errors)

    def test_clean_repo_has_no_errors(self):
        self.assertEqual(check(make_repo({}), None, None), [])

    def test_duplicate_row(self):
        self.assert_reports({"words/base.dict.yaml": ("text, weight", "工期\t10\n工期\t20\n")}, "重复条目")

    def test_word_with_unknown_char(self):
        self.assert_reports({"words/base.dict.yaml": ("text, weight", "工厂\n")}, "单字分级里缺少: 厂")

    def test_word_with_override_code_is_exempt(self):
        errors = check(make_repo({
            "words/extra.dict.yaml": ("text, weight", "U盘\n"),
            "schemes/wubi86/extra_codes.dict.yaml": ("text, code", "U盘\tutel\n"),
        }), None, None)
        self.assertEqual(errors, [])

    def test_invalid_code(self):
        self.assert_reports({"schemes/wubi86/overrides.dict.yaml": ("text, code, weight", "工期\taaaD\t10\n")},
                            "编码不合法")

    def test_non_integer_weight(self):
        self.assert_reports({"words/base.dict.yaml": ("text, weight", "工期\t高\n")}, "权重不是整数")

    def test_char_in_two_tiers(self):
        self.assert_reports({"schemes/wubi86/chars/level2.dict.yaml": ("text, code, weight", "工\taaaa\t1\n")},
                            "同时出现在多个分级")

    def test_wrong_tier(self):
        repo = make_repo({"schemes/wubi86/chars/level2.dict.yaml": ("text, code, weight", "戈\tagnt\t1\n")})
        errors = check(repo, {"工": 1, "期": 1, "戈": 1}, set())
        self.assertTrue(any("应在 level1" in e for e in errors), errors)

    def test_crlf_and_missing_columns(self):
        root = make_repo({})
        p = root / "words/extra.dict.yaml"
        p.write_bytes("---\nname: t\r\n...\n工期\n".encode())
        errors = check(root, None, None)
        self.assertTrue(any("CR" in e for e in errors), errors)
        self.assertTrue(any("columns" in e for e in errors), errors)

    def test_too_many_columns(self):
        self.assert_reports({"words/base.dict.yaml": ("text, weight", "工期\t10\t多余\n")}, "列数")


if __name__ == "__main__":
    unittest.main()
