"""合并各语料的次数，定出参选词条及类别，写 candidates.tsv（词、每百万字次数、类别）。

类别：word 词，phrase 短句，pair 两字搭配，mined 语料里挖出的搭配，char 单字。

用法: candidates.py <工作目录>
"""

import pickle
import sys
from pathlib import Path

import numpy as np

from common import CORPORA, SHARES, is_han, read_lines, read_rime

RAW, ALIGNED, DOCS, LEFT, RIGHT = range(5)
SPOKEN = ("lccc", "dialogue")


def main(work: Path):
    size = {c: (work / f"{c}.txt").stat().st_size / 3 for c in CORPORA}

    def load(kind: str) -> dict[str, np.ndarray]:
        return {c: np.load(work / f"{kind}_{c}.npy").astype(float) for c in CORPORA}

    def rate(t: dict[str, np.ndarray], names) -> np.ndarray:
        """每百万字次数。同一篇里反复出现的最多按两次算，免得被个别长文带偏。"""
        got = sum(np.maximum(np.minimum(t[c][:, ALIGNED], 2 * t[c][:, DOCS]) - 0.5, 0) for c in names)
        return got / sum(size[c] for c in names) * 1e6

    def blend(t: dict[str, np.ndarray]) -> np.ndarray:
        web, other = rate(t, ("web",)), rate(t, ("dialogue",))
        elsewhere = np.maximum(web, other)
        total = 0
        for names, share in SHARES.items():
            r = rate(t, names)
            if "lccc" in names:  # LCCC 滤掉了敏感词：那里一次没有、别处常见的，按别处算
                r = np.where((t["lccc"][:, ALIGNED] == 0) & (elsewhere > 0.3), elsewhere, r)
            total = total + share * r
        return total

    def clean(t: dict[str, np.ndarray]) -> np.ndarray:
        """两端多半落在切词边界上，不是从别的词中间截出来的。"""
        return sum(t[c][:, ALIGNED] for c in CORPORA) >= 0.3 * sum(t[c][:, RAW] for c in CORPORA)

    out = []
    entries, t = read_lines(work / "entries.txt"), load("entries")
    with open(work / "entries.pkl", "rb") as f:
        listed = np.array(pickle.load(f)[1])
    prob, freq = np.load(work / "prob.npy"), blend(t)
    basic = read_rime(work / "src/wanxiang/dicts/jichu.dict.yaml")
    in_dict, in_wikipedia = (listed & 3) > 0, (listed & 4) > 0
    name = np.array([e not in basic for e in entries])  # 只在地名、人名表里的
    word = in_dict | name | (prob >= 0.35) | (in_wikipedia & (prob >= 0.2))
    for i in np.nonzero((freq > 0) & (word | clean(t)))[0]:
        e = entries[i]
        if len(e) > 1 and is_han(e):
            out.append((e, freq[i], "word" if word[i] else "phrase" if len(e) > 2 else "pair"))

    t = load("more")
    freq, ok = blend(t), clean(t)
    total = sum(t[c][:, ALIGNED] for c in CORPORA)
    spoken, web = sum(t[c][:, ALIGNED] for c in SPOKEN), t["web"][:, ALIGNED]
    variety = np.maximum(t["web"][:, [LEFT, RIGHT]], t["lccc"][:, [LEFT, RIGHT]]).min(1)
    for i, line in enumerate(read_lines(work / "more.tsv")):
        w, source = line.split("\t")
        if not ok[i]:
            continue
        if source == "mined":
            if len(w) > 2 and variety[i] >= 16 and spoken[i] >= 8 and web[i] >= 8:
                out.append((w, freq[i], "mined"))
        elif total[i] >= 5 and (source != "wikipedia" or total[i] >= 20 and variety[i] >= 8):
            out.append((w, freq[i], "word"))

    freq = blend(load("chars"))
    out += [(c, freq[i], "char") for i, c in enumerate(read_lines(work / "chars.txt"))]
    (work / "candidates.tsv").write_text("".join(f"{w}\t{f:.5f}\t{k}\n" for w, f, k in out))
    print(f"参选 {len(out)} 条")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
