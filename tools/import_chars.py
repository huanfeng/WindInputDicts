"""从五笔 86 拆字库补全单字分级里缺的字。

用法:
  python3 -I tools/import_chars.py --chaizi <wubi86_chaizi.txt> \
      --common-han <通规字表 yaml> --gb18030 <GB 18030-2000 字表> --repo <仓库根>

拆字库每行 `字<TAB>字根<TAB>五笔86全码`。只补各级里还没有的字，已有的字不动；
补进的字权重写 1，低于 jidian 最低档 10：与同码原有条目同为保底权重时排在它们后面，
也不会抢走原有单字的简码位。不能留空——空权重表示「排在同码最前」。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from charsets import TIERS, load_charlist, load_levels, tier_sets  # noqa: E402
from dictfmt import Row, canonical_key, parse_weight, read_rime, write_rime  # noqa: E402

CODE_RE = re.compile(r"[a-y]{1,4}")


def tier_path(repo: Path, tier: str) -> Path:
    return repo / f"schemes/wubi86/chars/{tier}.dict.yaml"


def existing_chars(repo: Path) -> set[str]:
    have = set()
    for p in list((repo / "schemes/wubi86/chars").glob("*.dict.yaml")) + [
            repo / "schemes/wubi86/overrides.dict.yaml"]:
        if p.exists():
            have.update(r.col(0) for r in read_rime(p).rows if r.group is None and len(r.col(0)) == 1)
    return have


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--chaizi", type=Path, required=True)
    ap.add_argument("--common-han", type=Path, required=True)
    ap.add_argument("--gb18030", type=Path, required=True)
    ap.add_argument("--repo", type=Path, required=True)
    a = ap.parse_args()

    sets = tier_sets(load_levels(a.common_han), load_charlist(a.gb18030))
    have = existing_chars(a.repo)

    chaizi: dict[str, str] = {}
    bad = []
    for line in a.chaizi.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        p = line.split("\t")
        if len(p) < 3:
            continue
        code = p[2].strip()
        if CODE_RE.fullmatch(code):
            chaizi.setdefault(p[0], code)
        else:
            bad.append(line)

    unresolved: dict[str, list[str]] = {}
    for tier in TIERS:
        missing = sorted(sets[tier] - have)
        add = [Row([c, chaizi[c], "1"]) for c in missing if c in chaizi]
        unresolved[tier] = [c for c in missing if c not in chaizi]
        if not add:
            print(f"{tier}: 无需补充（缺 {len(missing)}，拆字库无码 {len(unresolved[tier])}）")
            continue
        path = tier_path(a.repo, tier)
        if path.exists():
            d = read_rime(path)
            columns, rows = d.columns, [r for r in d.rows if r.group is None]
        else:
            columns, rows = ["text", "code", "weight", "stem"], []
        merged = rows + add
        order = sorted(range(len(merged)),
                       key=lambda i: canonical_key(merged[i].col(0), merged[i].col(1),
                                                   parse_weight(merged[i].col(2)), i))
        write_rime(path, f"wubi86_chars_{tier}", f"五笔86 单字 · {tier}", columns,
                   [merged[i] for i in order], ['version: "2026.12.05"'])
        print(f"{tier}: 补 {len(add)}，仍缺 {len(unresolved[tier])} {''.join(unresolved[tier])}")
    if bad:
        print(f"拆字库中编码不合法、已跳过 {len(bad)} 行", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
