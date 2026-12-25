"""由参选词条与切分计数生成拼音词库。

用法: build.py <工作目录> <输出目录>
"""

import hashlib
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from common import PINYIN_DIR, read_lines, read_rime
from tones import Tones

SIZE = 760_000  # 词条总数
COMMON = 100_000  # 「常用词」收多少
# 引擎的整句打分、纠错与补全的门槛都按这个总量定，词频换算到同一总量，门槛才不必跟着改。
WORD_TOTAL = 188.6e6
CHAR_SCALE = 0.3
LONG_BOOST = 1.5  # 三字及以上的词长，切分时吃亏，补一点
MINED_MIN = 3  # 虚字开头或收尾的搭配（「了一个」），每百万字不到这个次数的不收
HEAD = set("的了着地得与和或及而且上里中下们吗吧呢啊")
READING_WORDS = 0.6  # 单字各读音的占比：词里实际读法占这么多，其余看万象单字表
TAIL = set("的了着地得与和或及而且是在不也就都把被很这那对从跟给让会要去到为向又还才再最更有我你他她它们以可")
# 多音，但凑词时照最常用的读音就行的字
STEADY = set("的了我你他是不在就都也还和有这那要会到说看去来没上个么着地得")

LIBS = {
    "char": "单字",
    "common": "常用词",
    "pair": "两字搭配（在说、都有）",
    "extended": "扩展词",
    "place": "地名",
    "person": "人名",
    "phrase": "短句搭配",
}


class Readings:
    def __init__(self, dicts: Path):
        self.words = read_rime(dicts / "jichu.dict.yaml")
        self.place = read_rime(dicts / "diming.dict.yaml")
        self.person = read_rime(dicts / "mingren.dict.yaml") | read_rime(dicts / "yiren.dict.yaml")
        for names in (self.place, self.person):
            for w, r in names.items():
                self.words.setdefault(w, r)
        self.chars = {z: r for z, r in read_rime(dicts / "zi.dict.yaml").items() if len(z) == 1}
        # 「噷 hm」「呒 m」这类没有元音的读音不收，否则它们会抢在简拼（hm 还没）前面
        for r in self.chars.values():
            for p in [p for p in r if not re.search("[aeiouv]", p)]:
                del r[p]
        self.chars = {z: r for z, r in self.chars.items() if r}
        # 「嗯」万象只注 ng / n，拼音打字习惯打 en；其余是漏掉的口语读音
        self.chars["嗯"] = {"en": 1}
        for z, p in (("塞", "sei"), ("铬", "luo"), ("娘", "nia"), ("啪", "pia"), ("诶", "eh")):
            self.chars.setdefault(z, {}).setdefault(p, 0)
        self.fixes = {}
        for line in read_lines(PINYIN_DIR / "fixes/readings.tsv"):
            if line and line[0] != "#":
                w, *r = line.split("\t")
                self.fixes[w] = {p: 1 if i == 0 else 0.5 for i, p in enumerate(r)}
        # 拼读音用：每个字、词最常用的读音，以及它占的比例
        self.top = {}
        for table in (self.chars, {w: r for w, r in self.words.items() if len(w) > 1}):
            for w, r in table.items():
                p = max(r, key=r.get)
                self.top[w] = (p, r[p] / (sum(r.values()) or 1))

    def of(self, word: str) -> dict[str, float]:
        """读音与各自的比例；拿不准的返回空。"""
        if word in self.fixes:
            return self.fixes[word]
        if word not in self.words:
            p = self.spell(word)
            return {p: 1} if p else {}
        most = max(self.words[word].values()) or 1
        share = {p: max(w / most, 0.02) if most > 1 else 1 for p, w in self.words[word].items()}
        if "嗯" in word:
            share = {re.sub(r"\b(ng|n)\b", "en", p): s for p, s in share.items()}
        return share

    def spell(self, word: str) -> str | None:
        """用已知的词以最少的段数拼出读音；要靠多音字单独成段的不算。"""
        n = len(word)
        best: list[tuple[int, str] | None] = [(0, "")] + [None] * n
        for i in range(n):
            if best[i] is None:
                continue
            for j in range(i + 1, min(n, i + 6) + 1):
                piece = word[i:j]
                if piece == word or piece not in self.top:
                    continue
                p, sure = self.top[piece]
                if sure < 0.9 and (j - i > 1 or piece not in STEADY):
                    continue
                c = (best[i][0] + 1, f"{best[i][1]} {p}".strip())
                if best[j] is None or c < best[j]:
                    best[j] = c
        return best[n][1] if best[n] else None


def char_shares(table: dict[str, float], seen: Counter) -> dict[str, float]:
    """单字各读音的比例。万象单字表给生僻音（「蛇 yi」「思 sai」）的分量偏高，用词里实际的读法校正。"""
    total = sum(table.values()) or 1
    share = {p: w / total for p, w in table.items()}
    known = sum(seen[p] for p in table)
    if len(table) > 1 and known >= 20:
        share = {
            p: s ** (1 - READING_WORDS) * (seen[p] / known + 1e-4) ** READING_WORDS
            for p, s in share.items()
        }
    total = sum(share.values()) or 1
    return {p: s / total for p, s in share.items()}


def select(work: Path, readings: Readings):
    """按词频取前 SIZE 条，返回 [(词, 读音, 未换算的权重, 类别)] 与单字的权重。"""
    counted = {w: float(f) for w, f in (x.split("\t") for x in read_lines(work / "counted.tsv"))}
    raw, kind = {}, {}
    for line in read_lines(work / "candidates.tsv"):
        w, f, k = line.split("\t")
        raw[w], kind[w] = float(f), k
    # 切分计数为主，掺一点直接数的次数：常被并进更长的词里的字词，切分计数会偏低
    value = {w: max(counted[w], 1e-4) ** 0.7 * max(raw[w], 1e-4) ** 0.3 for w in raw}
    exclude = {x for x in read_lines(PINYIN_DIR / "fixes/exclude.txt") if x and x[0] != "#"}
    pool = [
        w
        for w, k in kind.items()
        if k != "char"
        and hashlib.sha1(w.encode()).hexdigest()[:12] not in exclude
        and not (k == "mined" and raw[w] < MINED_MIN and (w[0] in HEAD or w[-1] in TAIL))
    ]
    pool.sort(key=lambda w: -value[w])
    rows, words = [], []
    for w in pool:
        if len(words) == SIZE:
            break
        shares = readings.of(w)
        if shares:
            words.append(w)
            v = value[w] * (LONG_BOOST if len(w) > 2 else 1)
            rows += [(w, p, v * s) for p, s in shares.items()]
    common = set(sorted((w for w in words if kind[w] == "word"), key=lambda w: -raw[w])[:COMMON])

    def lib(w: str) -> str:
        if kind[w] in ("phrase", "mined"):
            return "phrase"
        if kind[w] == "pair" or w in common:
            return "pair" if kind[w] == "pair" else "common"
        return "place" if w in readings.place else "person" if w in readings.person else "extended"

    libs = defaultdict(list)
    for r in rows:
        libs[lib(r[0])].append(r)
    scale = WORD_TOTAL / sum(r[2] for r in rows)
    seen = defaultdict(Counter)
    for w, p, v in rows:
        for z, q in zip(w, p.split()):
            seen[z][q] += v * scale
    for z, r in readings.chars.items():
        libs["char"] += [(z, p, value.get(z, 0) * s) for p, s in char_shares(r, seen[z]).items()]
    return libs, scale


def main(work: Path, out: Path):
    dicts = work / "src/wanxiang/dicts"
    libs, scale = select(work, Readings(dicts))
    tones = Tones(dicts, {r[0] for rows in libs.values() for r in rows})
    how, missing = Counter(), []
    out.mkdir(parents=True, exist_ok=True)
    count = Counter()
    for name, title in LIBS.items():
        k, least = (scale * CHAR_SCALE, 0) if name == "char" else (scale, 1)
        with open(out / f"{name}.dict.yaml", "w") as f:
            f.write(f"---\n# {title}。来源与许可见 LICENSE.md\nname: {name}\nversion: \"1\"\nsort: by_weight\ncolumns: [text, code, weight, tone]\n...\n")
            for w, p, v in sorted(libs[name], key=lambda r: (-r[2], r[0], r[1])):
                tone, exact = tones.of(w, p)
                how["原注" if exact else "拼出" if tone else "缺"] += 1
                if not tone:
                    missing.append(f"{w}\t{p}")
                f.write(f"{w}\t{p}\t{max(least, round(v * k))}\t{tone}\n")
                count[name] += 1
    (work / "no_tone.tsv").write_text("".join(f"{x}\n" for x in missing))
    print("声调：" + "，".join(f"{k} {n}" for k, n in how.items()) + "；缺的列在 no_tone.tsv")
    print("，".join(f"{LIBS[k].split('（')[0]} {n}" for k, n in count.items()))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
