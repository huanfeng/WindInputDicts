"""给万象的每个词条打分：有多像一个词（而不是短句、搭配）。写出 prob.npy。

拿「有没有词典收录」当标签训练，特征是切分后的词性、首尾词与语料里的次数。分两折互相预测，
每条的分数都来自没见过它的模型——词典没收、但长得像词的，就能凭分数认出来。

用法: classify.py <工作目录>
"""

import pickle
import sys
import zlib
from pathlib import Path

import numpy as np
import torch

from common import read_lines

BUCKETS = 1 << 20


def features(entry: str, seg) -> list[int]:
    parts, pos, _ = seg
    names = (
        "P" + "-".join(pos),
        "Q" + "-".join(p[0] for p in pos),
        "F" + parts[0],
        "L" + parts[-1],
        "f" + entry[0],
        "l" + entry[-1],
        f"n{len(entry)}_{len(parts)}",
        f"fp{pos[0]}{len(entry)}",
        f"lp{pos[-1]}{len(entry)}",
        f"FL{parts[0]}|{pos[-1]}",
        f"LF{pos[0]}|{parts[-1]}",
    )
    return [zlib.crc32(x.encode()) % BUCKETS for x in names]


def numeric(counts: np.ndarray, chars: float, logp: np.ndarray) -> list[np.ndarray]:
    raw, aligned = counts[:, 0], counts[:, 1]
    cohesion = np.log((aligned + 0.5) / chars) - logp  # 比各段凑巧连在一起常见多少
    return [np.log1p(aligned) / 5, aligned / (raw + 1), cohesion / 10, counts[:, 3] / 64, counts[:, 4] / 64]


def main(work: Path):
    torch.set_num_threads(6)
    torch.manual_seed(1)
    entries = read_lines(work / "entries.txt")
    with open(work / "entries.pkl", "rb") as f:
        segs, listed = pickle.load(f)
    n = len(entries)
    logp = np.array([s[2] for s in segs])
    x = torch.tensor([features(e, s) for e, s in zip(entries, segs)])
    z = []
    for c in ("wiki", "lccc"):
        z += numeric(np.load(work / f"entries_{c}.npy").astype(float), (work / f"{c}.txt").stat().st_size / 3, logp)
    z = torch.tensor(np.stack(z, 1), dtype=torch.float32)
    z = (z - z.mean(0)) / z.std(0)
    label = np.array([float(bool(s)) for s in listed])
    y = torch.tensor(label, dtype=torch.float32)
    fold = torch.tensor(np.random.RandomState(1).randint(0, 2, n))
    score = torch.zeros(n)
    for k in (0, 1):
        train, test = (fold != k).nonzero()[:, 0], (fold == k).nonzero()[:, 0]
        train = train[torch.randperm(len(train))[:400000]]
        emb = torch.nn.EmbeddingBag(BUCKETS, 1, mode="sum")
        torch.nn.init.zeros_(emb.weight)
        mlp = torch.nn.Sequential(torch.nn.Linear(z.shape[1], 32), torch.nn.ReLU(), torch.nn.Linear(32, 1))
        opt = torch.optim.Adam([{"params": emb.parameters(), "lr": 0.02}, {"params": mlp.parameters(), "lr": 0.003}])
        for _ in range(2):
            for b in train[torch.randperm(len(train))].split(8192):
                logit = (emb(x[b]) + mlp(z[b]))[:, 0]
                loss = torch.nn.functional.binary_cross_entropy_with_logits(logit, y[b])
                loss = loss + 1e-5 * (emb.weight[x[b]] ** 2).sum()
                opt.zero_grad()
                loss.backward()
                opt.step()
        with torch.no_grad():
            score[test] = torch.sigmoid(emb(x[test]) + mlp(z[test]))[:, 0]
    score = score.numpy()
    np.save(work / "prob.npy", score)
    rank = np.empty(n)
    rank[np.argsort(score)] = np.arange(n)
    pos = label == 1
    auc = (rank[pos].mean() - (pos.sum() - 1) / 2) / (n - pos.sum())
    print(f"分得开的程度 AUC {auc:.3f}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
