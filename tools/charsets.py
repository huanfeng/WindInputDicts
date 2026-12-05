"""字集定义：《通用规范汉字表》分级、GBK、GB18030-2000，以及按集合差切出的单字分级。

分级按顺序依次切开，每个字只属于一级：level1 → level2 → level3 → gbk → gb18030。
"""

from __future__ import annotations

from pathlib import Path

from dictfmt import is_han

TIERS = ["level1", "level2", "level3", "gbk", "gb18030"]


def load_levels(common_han: Path) -> dict[str, int]:
    """读清风主仓的 data/charsets/common_han.yaml（按「# 一级/二级/三级」分段，一行一字）。"""
    lv, cur = {}, 0
    for line in common_han.read_text(encoding="utf-8").splitlines():
        if line.startswith("# 一级"):
            cur = 1
        elif line.startswith("# 二级"):
            cur = 2
        elif line.startswith("# 三级"):
            cur = 3
        elif cur and line and not line.startswith("#"):
            lv[line.strip()] = cur
    return lv


def load_charlist(path: Path) -> set[str]:
    """读字表文件里的全部汉字（`#` 开头的行是说明，跳过）。"""
    s = set()
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("#"):
            continue
        s.update(c for c in line if is_han(c))
    return s


def is_gbk(c: str) -> bool:
    try:
        return len(c.encode("gbk")) == 2
    except UnicodeEncodeError:
        return False


def tier_of(c: str, levels: dict[str, int], gb18030: set[str]) -> str | None:
    if c in levels:
        return f"level{levels[c]}"
    if is_gbk(c):
        return "gbk"
    if c in gb18030:
        return "gb18030"
    return None


def tier_sets(levels: dict[str, int], gb18030: set[str]) -> dict[str, set[str]]:
    """各分级应含的全部字。"""
    out: dict[str, set[str]] = {t: set() for t in TIERS}
    for c in set(levels) | gb18030:
        t = tier_of(c, levels, gb18030)
        if t:
            out[t].add(c)
    return out
