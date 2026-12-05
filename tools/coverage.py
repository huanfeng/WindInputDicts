"""单字覆盖报告：各字集里有多少字在本仓有五笔 86 编码。

用法:
  python3 -I tools/coverage.py --common-han <通规字表 yaml> --gb18030 <GB 18030-2000 字表> --repo <仓库根>
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from charsets import is_gbk, load_charlist, load_levels  # noqa: E402
from import_chars import existing_chars  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--common-han", type=Path, required=True)
    ap.add_argument("--gb18030", type=Path, required=True)
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--show-missing", action="store_true")
    a = ap.parse_args()

    levels = load_levels(a.common_han)
    gb = load_charlist(a.gb18030)
    have = existing_chars(a.repo)
    sets = {
        "通规一级": {c for c, l in levels.items() if l == 1},
        "通规二级": {c for c, l in levels.items() if l == 2},
        "通规三级": {c for c, l in levels.items() if l == 3},
        "通规 8105": set(levels),
        "GBK": {c for c in gb if is_gbk(c)},
        "GB18030-2000": gb,
    }
    print(f"{'字集':<14}{'总数':>8}{'已覆盖':>8}{'缺失':>6}{'覆盖率':>9}")
    for name, s in sets.items():
        miss = sorted(s - have)
        print(f"{name:<14}{len(s):>8}{len(s) - len(miss):>8}{len(miss):>6}{100 * (1 - len(miss) / len(s)):>8.2f}%")
        if a.show_missing and miss:
            print("  缺:", "".join(miss))
    return 0


if __name__ == "__main__":
    sys.exit(main())
