"""收集候选词条，并算出判断「是词还是短句」要用的切分与词性。

万象的词条写进 entries.txt；jieba 词典、维基词典与维基百科标题里有而万象没有的写进 extra.tsv（带来源）；
entries.pkl 是万象每个词条的切分、词性、有没有词典收录。

用法: lexicon.py <工作目录>
"""

import gzip
import math
import pickle
import sys
from multiprocessing import Pool, cpu_count
from pathlib import Path

import opencc

from common import PINYIN_DIR, VARIANTS, WANXIANG, is_han, read_lines, read_rime

DICT, PROB, POS = {}, {}, {}


def segment(word: str):
    """最优切分，不许整条自成一词。返回 (各段, 各段词性, 对数概率)。"""
    n = len(word)
    best, prev = [0.0] + [-1e9] * n, [0] * (n + 1)
    for i in range(n):
        for j in range(i + 1, n + 1):
            piece = word[i:j]
            p = None if j - i == n else PROB.get(piece, -18 if j - i == 1 else None)
            if p is not None and best[i] + p > best[j]:
                best[j], prev[j] = best[i] + p, i
    parts, j = [], n
    while j > 0:
        parts.append(word[prev[j] : j])
        j = prev[j]
    parts.reverse()
    return parts, [POS.get(x, "?") for x in parts], best[n]


def titles(path: Path) -> set[str]:
    with gzip.open(path, "rt") as f:
        names = [line.strip().split("_(")[0] for line in f]
    text = "\n".join(x for x in names if is_han(x) and 2 <= len(x) <= 12)
    return set(opencc.OpenCC("t2s").convert(text).split("\n"))


def standard_chars() -> set[str]:
    """《通用规范汉字表》的字，取自本仓的五笔单字表。"""
    chars = set()
    for level in (1, 2, 3):
        chars |= read_rime(PINYIN_DIR.parent / f"schemes/wubi86/chars/level{level}.dict.yaml").keys()
    return chars


def main(work: Path):
    src = work / "src"
    for line in read_lines(src / "jieba.txt"):
        w, c, p = line.split()
        DICT[w], POS[w] = float(c) + 0.5, p
    total = math.log(sum(DICT.values()))
    PROB.update((w, math.log(c) - total) for w, c in DICT.items())

    entries = sorted(
        {w for name in WANXIANG for w in read_rime(src / f"wanxiang/dicts/{name}.dict.yaml") if w == w.translate(VARIANTS)}
    )
    with Pool(max(1, cpu_count() // 2)) as pool:
        jobs = pool.map_async(titles, [src / "zhwiktionary-titles.gz", src / "zhwiki-titles.gz"])
        segs = pool.map(segment, entries, chunksize=4000)
        wiktionary, wikipedia = jobs.get()
    listed = [(e in DICT) | (e in wiktionary) << 1 | (e in wikipedia) << 2 for e in entries]
    (work / "entries.txt").write_text("".join(e + "\n" for e in entries))
    with open(work / "entries.pkl", "wb") as f:
        pickle.dump((segs, listed), f)

    # 标题里混有日文汉字（単体）、罕用异体字，补充的词只收全由规范字组成的
    have, standard, extra = set(entries), standard_chars(), {}
    for names, tag in ((DICT, "jieba"), (sorted(wiktionary), "wiktionary"), (sorted(wikipedia), "wikipedia")):
        for w in names:
            if 2 <= len(w) <= 12 and w not in have and standard.issuperset(w):
                extra.setdefault(w, tag)
    (work / "extra.tsv").write_text("".join(f"{w}\t{t}\n" for w, t in extra.items()))
    print(f"万象 {len(entries)} 条，补充 {len(extra)} 条")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
