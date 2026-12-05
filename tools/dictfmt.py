"""本仓词库文件的读写与五笔 86 取码规则（只用标准库）。

文件外形沿用 rime `.dict.yaml`：首行自述注释，`---` 到 `...` 是头，之后每行一条，列用 TAB 分隔。
`## 名称` 行是分组标记，原样保留。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

BANNER = "# 清风输入法词库源数据 · MIT 许可（见仓库根目录 LICENSE / NOTICE.md）"

CJK_RANGES = [(0x3400, 0x4DBF), (0x4E00, 0x9FFF), (0xF900, 0xFAFF), (0x20000, 0x3FFFF)]
EMOJI_RANGES = [
    (0x2300, 0x23FF), (0x2600, 0x27BF), (0xFE00, 0xFE0F), (0x1F000, 0x1F02F),
    (0x1F0A0, 0x1F0FF), (0x1F300, 0x1F9FF), (0x1FA00, 0x1FAFF),
]


def _in(c: str, ranges) -> bool:
    v = ord(c)
    return any(lo <= v <= hi for lo, hi in ranges)


def is_han(c: str) -> bool:
    return _in(c, CJK_RANGES)


def classify(text: str) -> str:
    """与 WindInput gen_dict 的 `extra::classify` 同规则：emoji > cjk > english > symbols。"""
    if any(_in(c, EMOJI_RANGES) for c in text):
        return "emoji"
    if any(_in(c, CJK_RANGES) for c in text):
        return "cjk"
    if all(" " <= c <= "~" for c in text) and any(c.isascii() and c.isalpha() for c in text):
        return "english"
    return "symbols"


@dataclass
class Row:
    cols: list[str]          # 原始各列（已去掉行尾换行，不做 trim）
    group: str | None = None  # 分组行（`## xxx`）时为分组名，此时 cols 为空

    def col(self, i: int) -> str:
        return self.cols[i] if i < len(self.cols) else ""


@dataclass
class DictFile:
    header: dict[str, str] = field(default_factory=dict)
    columns: list[str] = field(default_factory=list)
    rows: list[Row] = field(default_factory=list)


def read_rime(path: Path) -> DictFile:
    """读 rime 词库，返回头部键值（仅顶层标量）、columns 与正文行。注释与空行丢弃。"""
    d = DictFile()
    in_header = None  # None=尚未见 ---，True=头内，False=正文
    in_columns = False
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.rstrip("\r")
        if in_header is None:
            if line.strip() == "---":
                in_header = True
            elif line.strip() == "...":
                in_header = False
            continue
        if in_header:
            s = line.strip()
            if s == "...":
                in_header = False
                continue
            if in_columns:
                m = re.match(r"^-\s*([A-Za-z_]+)", s)
                if m:
                    d.columns.append(m.group(1))
                    continue
                if s and not s.startswith("#"):
                    in_columns = False
            if s.startswith("columns:"):
                in_columns = True
                inline = s[len("columns:"):].split("#")[0].strip()
                if inline.startswith("["):
                    d.columns = [x.strip() for x in inline.strip("[]").split(",") if x.strip()]
                    in_columns = False
                continue
            m = re.match(r"^([A-Za-z_]+):\s*(.*?)\s*(#.*)?$", line)
            if m and not line.startswith((" ", "\t")):
                d.header[m.group(1)] = m.group(2).strip('"')
            continue
        if not line.strip():
            continue
        if line.startswith("##"):
            d.rows.append(Row([], group=line[2:].strip()))
            continue
        if line.lstrip().startswith("#"):
            continue
        d.rows.append(Row(line.split("\t")))
    return d


def write_rime(path: Path, name: str, note: str, columns: list[str], rows: list[Row],
               extra_header: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    out = [BANNER, "---", f"name: {name}", f'note: "{note}"', f"columns: [{', '.join(columns)}]"]
    out += extra_header or []
    out.append("...")
    n = len(columns)
    for r in rows:
        if r.group is not None:
            out.append(f"## {r.group}")
            continue
        cols = (r.cols + [""] * n)[:n]
        while cols and cols[-1] == "":
            cols.pop()
        out.append("\t".join(cols))
    path.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")


def parse_weight(s: str) -> int | None:
    s = s.strip()
    if not s:
        return None
    try:
        return int(s)
    except ValueError:
        return None


def build_char_codes(chars: list[tuple[str, str, int | None]]) -> dict[str, str]:
    """单字 → 首选码：权重最高者（空权重按 10 计），平权取先出现者。

    `chars` 须已是规范序（见 `canonical_key`），与 gen_dict 的 `build_char_code_map` 同规则。
    """
    best: dict[str, tuple[str, int]] = {}
    for text, code, w in chars:
        if len(text) != 1:
            continue
        w = w if w is not None and w > 0 else 10
        cur = best.get(text)
        if cur is None or w > cur[1]:
            best[text] = (code, w)
    return {k: v[0] for k, v in best.items()}


def build_full_codes(chars: list[tuple[str, str, int | None]]) -> dict[str, str]:
    """单字 → 全码：最长码；同长取权重高者（空权重按 10 计），再平取先出现者。词组出码用它。

    `chars` 须已是规范序。与首选码（`build_char_codes`）不同：「为」首选是一级简码 o，全码是 ylyi。
    """
    best: dict[str, tuple[str, int]] = {}
    for text, code, w in chars:
        if len(text) != 1:
            continue
        w = w if w is not None and w > 0 else 10
        cur = best.get(text)
        if cur is None or (len(code), w) > (len(cur[0]), cur[1]):
            best[text] = (code, w)
    return {k: v[0] for k, v in best.items()}


def encode_phrase(text: str, codes: dict[str, str]) -> str | None:
    """五笔 86 词组取码（与 gen_dict `reverse::encode_phrase` 相同，不足 2 码补 l）。"""
    if not text:
        return None
    try:
        cs = [codes[c] for c in text]
    except KeyError:
        return None

    def p(code: str, n: int) -> str:
        return (code[:n] + "l" * n)[:n]

    if len(cs) == 1:
        return cs[0]
    if len(cs) == 2:
        return p(cs[0], 2) + p(cs[1], 2)
    if len(cs) == 3:
        return p(cs[0], 1) + p(cs[1], 1) + p(cs[2], 2)
    return p(cs[0], 1) + p(cs[1], 1) + p(cs[2], 1) + p(cs[-1], 1)


def canonical_key(text: str, code: str, weight: int | None, seq: int):
    """规范序：编码升序 → 空权重最前 → 权重降序 → 单字先于词组 → 读入序。

    空权重在 jidian 里只出现在容错码词上，且上游把它们放在同码最前；按此排序可逐字节
    复现旧产物（已用 gen_dict 对拍验证）。
    """
    return (code, 0 if weight is None else 1, -(weight or 0), 0 if len(text) == 1 else 1, seq)
