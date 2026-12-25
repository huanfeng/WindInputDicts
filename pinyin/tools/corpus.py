"""把下载来的语料整理成统一格式：每行一篇（或一段对话），篇内换行用 \\x01 代替，繁体转为简体。

用法: corpus.py <工作目录> <wiki|web|lccc|dialogue>
"""

import csv
import gzip
import io
import json
import re
import sys
import time
import urllib.request
import zipfile
from collections import OrderedDict
from multiprocessing import Pool, cpu_count
from pathlib import Path

import opencc
import pyarrow.parquet as pq

from common import VARIANTS

FINEWEB = (
    "https://huggingface.co/datasets/HuggingFaceFW/fineweb-2/resolve/"
    "af9c13333eb981300149d5ca60a8e9d659b276b9/data/cmn_Hani/train/000_0000{}.parquet"
)
SEP = "\x01"
JOBS = max(1, cpu_count() // 2)


def flat(text: str) -> str:
    return re.sub(r"\s*\n\s*", SEP, text).strip().translate(VARIANTS)


def simplify(docs: list[str]) -> list[str]:
    conv = opencc.OpenCC("t2s")
    return [flat(conv.convert(d)) for d in docs]


def wiki(src: Path):
    docs = pq.read_table(src / "wiki.parquet", columns=["completion"]).column(0).to_pylist()
    with Pool(JOBS) as pool:
        for part in pool.imap(simplify, [docs[i : i + 5000] for i in range(0, len(docs), 5000)]):
            yield from part


class HttpFile(io.RawIOBase):
    """按需取一段的远程文件：FineWeb-2 单个文件有几 GB，只要其中几个行组。"""

    def __init__(self, url: str):
        self.url, self.pos = url, 0
        head = self._get(0, 0, header=True)
        self.size = int(head.split("/")[1])

    def _get(self, a: int, b: int, header: bool = False):
        for wait in (1, 2, 4, 8, 0):
            try:
                req = urllib.request.Request(self.url, headers={"Range": f"bytes={a}-{b}"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    return r.headers["Content-Range"] if header else r.read()
            except OSError:
                if not wait:
                    raise
                time.sleep(wait)

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = off + (0, self.pos, self.size)[whence]
        return self.pos

    def read(self, n=-1):
        n = self.size - self.pos if n < 0 else n
        data = self._get(self.pos, self.pos + n - 1) if n else b""
        self.pos += len(data)
        return data


def fineweb(job: tuple[int, int, int]) -> list[str]:
    part, first, count = job
    f = pq.ParquetFile(HttpFile(FINEWEB.format(part)))
    return simplify([t for g in range(first, first + count) for t in f.read_row_group(g, columns=["text"]).column(0).to_pylist()])


def web(_: Path):
    """中文网页样本：四个文件各取四处，共约 500 MB（压缩后）正文。"""
    meta = pq.ParquetFile(HttpFile(FINEWEB.format(0))).metadata.row_group(0)
    text = next(c for c in map(meta.column, range(meta.num_columns)) if c.path_in_schema == "text")
    count = max(1, int(500e6 / text.total_compressed_size) // 16)
    with Pool(16) as pool:
        for part in pool.imap(fineweb, [(p, g, count) for p in range(4) for g in (50, 500, 950, 1400)]):
            yield from part


def lccc(src: Path):
    """LCCC 是切好词的，词间空格去掉。"""
    with gzip.open(src / "lccc.jsonl.gz", "rt") as f:
        for line in f:
            yield flat(SEP.join(json.loads(line)).replace(" ", ""))


def dialogue(src: Path):
    """CPED、KdConv、CrossWOZ，只用训练划分。"""
    talks = OrderedDict()
    with open(src / "CPED/data/CPED/train_split.csv", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            talks.setdefault(row["Dialogue_ID"], []).append(row["Utterance"])
    out = list(talks.values())
    for topic in ("film", "music", "travel"):
        for talk in json.loads((src / f"KdConv/data/{topic}/train.json").read_text()):
            out.append([m["message"] for m in talk["messages"]])
    with zipfile.ZipFile(src / "CrossWOZ/data/crosswoz/train.json.zip") as z:
        for talk in json.loads(z.read(z.namelist()[0])).values():
            out.append([m["content"] for m in talk["messages"]])
    for talk in out:
        yield flat(SEP.join(talk))


if __name__ == "__main__":
    work, name = Path(sys.argv[1]), sys.argv[2]
    path = work / f"{name}.txt"
    with open(path.with_suffix(".part"), "w") as out:
        for doc in {"wiki": wiki, "web": web, "lccc": lccc, "dialogue": dialogue}[name](work / "src"):
            out.write(doc + "\n")
    path.with_suffix(".part").rename(path)
