"""校验本仓数据，发现问题时逐条列出（文件:行号）并以非零状态退出。

用法:
  python3 -I tools/check.py [--repo <仓库根>] [--common-han <通规字表 yaml> --gb18030 <GB 18030-2000 字表>]

给了字表时，额外检查单字是否放在了正确的分级文件里。
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dictfmt import build_full_codes, encode_phrase  # noqa: E402

CODE_RE = re.compile(r"[a-z]{1,4}")
WEIGHT_RE = re.compile(r"-?\d+")


class Checker:
    def __init__(self, repo: Path):
        self.repo = repo
        self.errors: list[str] = []

    def err(self, path: Path, line: int, msg: str) -> None:
        self.errors.append(f"{path.relative_to(self.repo)}:{line}: {msg}")

    def rows(self, path: Path):
        """逐行读正文，返回 (行号, 各列)；同时检查文件头与编码。"""
        raw = path.read_bytes()
        if b"\r" in raw:
            self.err(path, 1, "含 CR（须用 LF 换行）")
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as e:
            self.err(path, 1, f"不是 UTF-8: {e}")
            return [], []
        columns: list[str] = []
        out = []
        in_body = False
        for no, line in enumerate(text.split("\n"), 1):
            line = line.rstrip("\r")
            if not in_body:
                if line.strip() == "...":
                    in_body = True
                elif line.strip().startswith("columns:"):
                    inner = line.split(":", 1)[1].split("#")[0].strip()
                    columns = [c.strip() for c in inner.strip("[]").split(",") if c.strip()]
                continue
            if not line.strip() or line.startswith("#"):
                continue
            cols = line.split("\t")
            if len(cols) > len(columns):
                self.err(path, no, f"列数 {len(cols)} 多于声明的 columns {columns}")
            if any(c != c.strip() for c in cols):
                self.err(path, no, "列首尾有空白")
            out.append((no, cols))
        if not columns:
            self.err(path, 1, "缺少单行 columns: [...] 声明")
        if not in_body:
            self.err(path, 1, "缺少头部结束标记 ...")
        return columns, out


def check(repo: Path, levels: dict[str, int] | None, gb18030: set[str] | None) -> list[str]:
    ck = Checker(repo)
    singles: list[tuple[str, str, int | None]] = []
    char_home: dict[str, list[str]] = defaultdict(list)
    tables = sorted(repo.glob("schemes/**/*.dict.yaml")) + sorted(repo.glob("words/*.dict.yaml"))
    parsed = {}
    for p in tables:
        columns, rows = ck.rows(p)
        parsed[p] = (columns, rows)
        idx = {c: i for i, c in enumerate(columns)}
        seen = set()
        for no, cols in rows:
            if cols and cols[0].startswith("##"):
                continue
            get = lambda name: cols[idx[name]] if name in idx and idx[name] < len(cols) else ""  # noqa: E731
            text, code, w = get("text"), get("code"), get("weight")
            if not text:
                ck.err(p, no, "缺文字")
                continue
            key = (text, code, get("comment"))  # 行政区域重名靠行政区划代码区分
            if key in seen:
                ck.err(p, no, f"重复条目 {text} {code}".rstrip())
            seen.add(key)
            if w and not WEIGHT_RE.fullmatch(w):
                ck.err(p, no, f"权重不是整数: {w!r}")
            if "code" in idx:
                if not CODE_RE.fullmatch(code):
                    ck.err(p, no, f"编码不合法: {code!r}")
                if len(text) == 1 and p.parent.name in ("chars", "wubi86") and p.name != "extra_codes.dict.yaml":
                    singles.append((text, code, int(w) if w and WEIGHT_RE.fullmatch(w) else None))
                    if p.parent.name == "chars":
                        if p.stem.split(".")[0] not in char_home[text]:
                            char_home[text].append(p.stem.split(".")[0])

    for c, homes in char_home.items():
        if len(homes) > 1:
            ck.errors.append(f"单字「{c}」同时出现在多个分级: {', '.join(homes)}")

    if levels is not None and gb18030 is not None:
        from charsets import tier_of
        for c, homes in char_home.items():
            want = tier_of(c, levels, gb18030)
            if want and homes and homes[0] != want:
                ck.errors.append(f"单字「{c}」应在 {want}，实际在 {homes[0]}")

    full = build_full_codes(singles)
    # 有方案层替换码的扩展词不需要能按规则出码
    coded_words = set()
    for p in repo.glob("schemes/*/extra_codes.dict.yaml"):
        columns, rows = parsed[p]
        coded_words.update(cols[0] for _, cols in rows)
    for p in sorted(repo.glob("words/*.dict.yaml")):
        columns, rows = parsed[p]
        it = columns.index("text") if "text" in columns else 0
        for no, cols in rows:
            if cols[0].startswith("##"):
                continue
            text = cols[it] if it < len(cols) else ""
            if text and text not in coded_words and encode_phrase(text, full) is None:
                missing = "".join(ch for ch in text if ch not in full)
                ck.err(p, no, f"「{text}」无法出码，单字分级里缺少: {missing}")
    return ck.errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, default=Path(__file__).resolve().parent.parent)
    ap.add_argument("--common-han", type=Path)
    ap.add_argument("--gb18030", type=Path)
    a = ap.parse_args()
    levels = gb = None
    if a.common_han and a.gb18030:
        from charsets import load_charlist, load_levels
        levels, gb = load_levels(a.common_han), load_charlist(a.gb18030)
    errors = check(a.repo.resolve(), levels, gb)
    for e in errors:
        print(e)
    print(f"{'✗' if errors else '✓'} {len(errors)} 个问题")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
