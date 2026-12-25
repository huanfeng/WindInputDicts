"""各步骤共用：语料配比、文件读法、注音整理。"""

import unicodedata
from collections import OrderedDict
from pathlib import Path

# 各类文字在词频里占的份额。以日常会话为主，百科、网页只用来补会话里少见的词。
SHARES = {("lccc", "dialogue"): 0.6, ("web",): 0.3, ("wiki",): 0.1}
CORPORA = ("wiki", "web", "lccc", "dialogue")
WANXIANG = ("jichu", "diming", "mingren", "yiren")
# OpenCC 的繁转简不动、但简体里不用的写法。语料里换成通行字，词条里带这些字的不收。
VARIANTS = str.maketrans("妳伱牠馀砲舖嚒羨衞讚谘揹拚姪暱劵", "你你它余炮铺么羡卫赞咨背拼侄昵券")
PINYIN_DIR = Path(__file__).resolve().parents[1]


def is_han(s: str) -> bool:
    return bool(s) and all("一" <= c <= "鿿" for c in s)


def plain(pinyin: str) -> str:
    """去掉声调，ü 写成 v。"""
    s = unicodedata.normalize("NFD", pinyin).replace("u\u0308", "v")
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def read_rime(path: Path) -> dict[str, dict[str, int]]:
    """rime 词典 → {词: {读音: 权重}}。"""
    out: dict[str, dict[str, int]] = OrderedDict()
    with open(path) as f:
        for line in f:
            cols = line.rstrip("\n").split("\t")
            if len(cols) < 2 or line[0] == "#":
                continue
            w = int(cols[2]) if len(cols) > 2 and cols[2].strip().isdigit() else 0
            readings = out.setdefault(cols[0], {})
            p = plain(cols[1])
            readings[p] = readings.get(p, 0) + w
    return out


def read_lines(path: Path) -> list[str]:
    return path.read_text().split("\n")[:-1]
