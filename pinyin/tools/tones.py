"""给词条的读音标声调：一个音节一个数字，1–4 声，轻声记 5（「没有 mei you」→ 23）。"""

import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from common import WANXIANG, read_lines

MARKS = {"\u0304": "1", "\u0301": "2", "\u030c": "3", "\u0300": "4"}
# 「一」「不」写原调，不写连读变调：不是 bù shì。查用时要变调可以按后一字推出来。
BASE = {("一", "yi"): "1", ("不", "bu"): "4"}
# 万象单字表没有的读音
EXTRA = {
    ("嗯", "en"): "4",
    ("塞", "sei"): "1",
    ("铬", "luo"): "4",
    ("娘", "nia"): "2",
    ("啪", "pia"): "1",
    ("诶", "eh"): "4",
}


def split_tone(syllable: str) -> tuple[str, str]:
    """「yǒu」→ (you, 3)。"""
    s = unicodedata.normalize("NFD", syllable.lower())
    tone = next((MARKS[c] for c in s if c in MARKS), "5")
    return "".join(c for c in s.replace("u\u0308", "v") if not unicodedata.combining(c)), tone


class Tones:
    def __init__(self, dicts: Path, wanted: set[str]):
        """`wanted` 是要标的词；只留它们和不超过四个字、能拿来拼长词的词，省内存。"""
        self.words: dict[tuple[str, str], Counter] = defaultdict(Counter)
        for name in WANXIANG + ("zi",):
            with open(dicts / f"{name}.dict.yaml") as f:
                for line in f:
                    cols = line.rstrip("\n").split("\t")
                    word = cols[0]
                    if len(cols) < 2 or line[0] == "#" or (len(word) > 4 and word not in wanted):
                        continue
                    pairs = [split_tone(s) for s in cols[1].split()]
                    if len(pairs) != len(word):
                        continue
                    weight = int(cols[2]) if len(cols) > 2 and cols[2].strip().isdigit() else 0
                    self.words[word, " ".join(p for p, _ in pairs)]["".join(t for _, t in pairs)] += weight + 1
        for key, tone in EXTRA.items():
            self.words[key][tone] += 1

    def of(self, word: str, pinyin: str) -> tuple[str, bool]:
        """(声调, 是否万象原注)。标不出来的返回空。拼出来的取段数最少的拼法。"""
        syllables = pinyin.split()
        if len(syllables) != len(word):
            return "", False
        if "嗯" in word:  # 万象注 ng / n，词库里改成了 en
            for alt in ("ng", "n"):
                old = " ".join(alt if z == "嗯" else s for z, s in zip(word, syllables))
                if len(word) > 1 and (known := self.words.get((word, old))):
                    return self.base(word, syllables, known.most_common(1)[0][0]), True
        if known := self.words.get((word, pinyin)):
            return self.base(word, syllables, known.most_common(1)[0][0]), True
        n = len(word)
        best: list[tuple[int, str] | None] = [(0, "")] + [None] * n
        for i in range(n):
            if best[i] is None:
                continue
            for j in range(i + 1, min(n, i + 4) + 1):
                if known := self.words.get((word[i:j], " ".join(syllables[i:j]))):
                    c = (best[i][0] + 1, best[i][1] + known.most_common(1)[0][0])
                    if best[j] is None or c < best[j]:
                        best[j] = c
        return (self.base(word, syllables, best[n][1]) if best[n] else ""), False

    @staticmethod
    def base(word: str, syllables: list[str], tones: str) -> str:
        return "".join(
            t if t == "5" else BASE.get((z, s), t) for z, s, t in zip(word, syllables, tones)
        )
