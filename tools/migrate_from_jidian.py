"""一次性迁移：把 rime-wubi86-jidian 拆成本仓结构。

用法:
  python3 -I tools/migrate_from_jidian.py --jidian <含 wubi86_jidian*.dict.yaml 的目录> \
      --common-han <通规字表 yaml> --gb18030 <GB 18030-2000 字表> --out <仓库根>

产物见 README「目录结构」。脚本末尾做分区自检：jidian 每一条（构建期会被过滤的除外）
都恰好落进一个输出文件，否则非零退出。
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from charsets import load_charlist, load_levels, tier_of  # noqa: E402
from dictfmt import (Row, build_char_codes, build_full_codes, canonical_key, classify, encode_phrase, is_han,  # noqa: E402
                     parse_weight, read_rime, write_rime)

CHAR_COLS = ["text", "code", "weight", "stem"]


def char_tier(c: str, levels: dict[str, int], gb18030: set[str]) -> str:
    return tier_of(c, levels, gb18030) or "other"


def dedup(items: list[tuple[int, Row]], key, weight) -> list[tuple[int, Row]]:
    """同键只留权重最高的一条（平权留先出现者），其余位置不变。"""
    best: dict = {}
    for i, (_, r) in enumerate(items):
        k = key(r)
        w = parse_weight(weight(r)) or 0
        if k not in best or w > best[k][1]:
            best[k] = (i, w)
    keep = {i for i, _ in best.values()}
    return [x for i, x in enumerate(items) if i in keep]


def build_dropped(code: str, text: str) -> str | None:
    """构建期必被 gen_dict 过滤的行（见 gen_dict.toml 的 filter 与 drop_rules），不迁入本仓。"""
    if code.startswith("z"):
        return "z_code"
    if len(code) > 4:
        return "code_too_long"
    if not re.fullmatch(r"[a-y]+", code):
        return "code_invalid_chars"
    if classify(text) == "emoji":
        return "emoji"
    if all(" " <= c <= "~" for c in text):
        return "pure_latin"
    if code.startswith("co") and code not in ("cogw", "coqh", "coaw"):
        return "co_shortcut"
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jidian", type=Path, required=True)
    ap.add_argument("--common-han", type=Path, required=True)
    ap.add_argument("--gb18030", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()

    levels = load_levels(a.common_han)
    gb18030 = load_charlist(a.gb18030)
    out = a.out
    version_hdr = ['version: "2026.12.05"']

    # ── 主表 ──────────────────────────────────────────────
    main_rows = [r for r in read_rime(a.jidian / "wubi86_jidian.dict.yaml").rows if r.group is None]
    kept, dropped = [], Counter()
    for r in main_rows:
        text, code = r.col(0).strip(), r.col(1).strip()
        reason = build_dropped(code, text)
        if reason:
            dropped[reason] += 1
            continue
        kept.append((text, code, r.col(2).strip(), r.col(3).strip()))

    seq_kept = [(t, c, w, s, i) for i, (t, c, w, s) in enumerate(kept)]
    seq_kept.sort(key=lambda x: canonical_key(x[0], x[1], parse_weight(x[2]), x[4]))
    triples = [(t, c, parse_weight(w)) for t, c, w, _, _ in seq_kept]
    char_codes = build_char_codes(triples)   # 首选码：只用于复现 gen_dict 对 extra 错码的修正
    full_codes = build_full_codes(triples)   # 全码：词组出码

    tiers: dict[str, list[Row]] = {k: [] for k in ("level1", "level2", "level3", "gbk", "gb18030")}
    overrides: list[Row] = []
    base: list[tuple[int, Row]] = []
    for t, c, w, s, i in seq_kept:
        if len(t) == 1 and is_han(t):
            tier = char_tier(t, levels, gb18030)
            if tier == "other":
                overrides.append(Row([t, c, w, s]))
            else:
                tiers[tier].append(Row([t, c, w, s]))
        elif len(t) > 1 and not s and encode_phrase(t, full_codes) == c:
            base.append((i, Row([t, w])))
        else:
            overrides.append(Row([t, c, w, s]))
    # 词表按 jidian 原行序存放：它是方案无关的，不该带着五笔编码序
    base.sort(key=lambda x: x[0])
    n_base = len(base)
    base = dedup(base, key=lambda r: r.col(0), weight=lambda r: r.col(1))
    base_dups = n_base - len(base)

    for tier, rows in tiers.items():
        if rows:
            write_rime(out / f"schemes/wubi86/chars/{tier}.dict.yaml", f"wubi86_chars_{tier}",
                       f"五笔86 单字 · {tier}", CHAR_COLS, rows, version_hdr)
    write_rime(out / "schemes/wubi86/overrides.dict.yaml", "wubi86_overrides",
               "五笔86 规则推不出的主表条目：容错码、简码词、非汉字", CHAR_COLS, overrides, version_hdr)
    write_rime(out / "words/base.dict.yaml", "base", "主词组（方案无关）", ["text", "weight"],
               [r for _, r in base], version_hdr)

    # ── 扩展库 ────────────────────────────────────────────
    extra_rows = read_rime(a.jidian / "wubi86_jidian_extra.dict.yaml").rows
    # 先解出每行的最终编码（复现 gen_dict 对错填编码列的修正），再决定去向
    parsed: list[Row | tuple[str, str, str]] = []
    extra_dropped = []
    n_extra = 0
    for r in extra_rows:
        if r.group is not None:
            parsed.append(r)
            continue
        if len(r.cols) < 2:
            continue
        text, code = r.col(0).strip(), r.col(1).strip().lower()
        if not text or not code:
            continue
        n_extra += 1
        if not code.isascii() or not code.isalpha() or not code.islower():
            fixed = encode_phrase(text, char_codes)
            if fixed and re.fullmatch(r"[a-y]+", fixed):
                code = fixed
            else:
                extra_dropped.append((text, code, "无法取码"))
                continue
        parsed.append((text, code, r.col(2).strip()))
    # 同一词既有规则码行、又有非规则码行：非规则码行是上游错码（如「远焦 fqwg」，焦全码 wyou）
    has_rule = {t for x in parsed if not isinstance(x, Row)
                for t, c, _ in [x] if classify(t) == "cjk" and encode_phrase(t, full_codes) == c}
    words_extra: list[Row] = []
    extra_codes: dict[str, str] = {}
    coded: dict[str, list[Row]] = {"emoji": [], "english": [], "symbols": []}
    for x in parsed:
        if isinstance(x, Row):
            words_extra.append(x)
            continue
        text, code, w = x
        cat = classify(text)
        if cat != "cjk":
            coded[cat].append(Row([text, code, w]))
            continue
        if encode_phrase(text, full_codes) != code:
            if text in has_rule:
                extra_dropped.append((text, code, "同词另有规则码行，疑似错码"))
                continue
            if extra_codes.get(text, code) != code:
                print(f"✗ extra 中同一词有多个非规则码: {text}", file=sys.stderr)
                return 1
            extra_codes[text] = code
        words_extra.append(Row([text, w]))
    extra_codes_rows = [Row([t, c]) for t, c in extra_codes.items()]
    # 词表里不留空分组
    write_rime(out / "words/extra.dict.yaml", "extra", "扩展词：新词、网络用语等（方案无关）",
               ["text", "weight"], words_extra, version_hdr)
    write_rime(out / "schemes/wubi86/extra_codes.dict.yaml", "wubi86_extra_codes",
               "五笔86 下替换规则码的扩展词编码", ["text", "code"], extra_codes_rows, version_hdr)
    # emoji 同码同字（忽略 FE0F）只留权重最高的一条，与 gen_dict 的 dedup_emoji_entries 相同
    n_emoji = len(coded["emoji"])
    coded["emoji"] = [r for _, r in dedup(list(enumerate(coded["emoji"])),
                                          key=lambda r: (r.col(1), r.col(0).replace("\ufe0f", "")),
                                          weight=lambda r: r.col(2))]
    emoji_dups = n_emoji - len(coded["emoji"])
    for cat, rows in coded.items():
        write_rime(out / f"schemes/wubi86/{cat}.dict.yaml", f"wubi86_{cat}", f"五笔86 扩展 · {cat}",
                   ["text", "code", "weight"], rows, version_hdr)

    # ── 行政区域 ──────────────────────────────────────────
    dist_rows = read_rime(a.jidian / "wubi86_jidian_extra_district.dict.yaml").rows
    words_dist: list[Row] = []
    n_dist = 0
    for r in dist_rows:
        if r.group is not None:
            words_dist.append(r)
            continue
        n_dist += 1
        text, code = r.col(0), r.col(1)
        if encode_phrase(text, full_codes) != code:
            print(f"✗ 行政区域词码不符合规则: {text} {code}", file=sys.stderr)
            return 1
        words_dist.append(Row([text, r.col(2), r.col(3)]))
    write_rime(out / "words/district.dict.yaml", "district", "行政区域：省市县区（方案无关，行序即层级）",
               ["text", "weight", "comment"], words_dist, version_hdr)

    # ── 分区自检 ──────────────────────────────────────────
    n_chars = sum(len(v) for v in tiers.values())
    total = n_chars + len(base) + base_dups + len(overrides)
    ok = total == len(kept)
    n_extra_out = sum(1 for r in words_extra if r.group is None) + sum(len(v) for v in coded.values())
    ok &= n_extra_out + emoji_dups + len(extra_dropped) == n_extra
    print(f"主表: 原 {len(main_rows)}，构建期过滤 {sum(dropped.values())} {dict(dropped)}")
    print(f"  单字 {n_chars} {{{', '.join(f'{k}: {len(v)}' for k, v in tiers.items())}}}")
    print(f"  词组(规则码) {len(base)}（去重 {base_dups}）  overrides {len(overrides)}")
    print(f"扩展: 原 {n_extra} → 词 {n_extra_out - sum(len(v) for v in coded.values())}"
          f"（替换码 {len(extra_codes_rows)}）+ " + ", ".join(f"{k} {len(v)}" for k, v in coded.items())
          + f"（emoji 去重 {emoji_dups}），剔除 {len(extra_dropped)} {extra_dropped}")
    print(f"行政区域: {n_dist}")
    print("partition OK" if ok else "✗ partition FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
