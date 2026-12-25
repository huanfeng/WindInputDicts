#!/usr/bin/env bash
# fetch.sh <工作目录>：下载生成拼音词库要用的数据（约 2 GB）。各来源固定到具体提交，重跑会续传、跳过已有的。
# 维基标题表只有「最新」可取，不能固定；它只决定哪些词算有词典收录，影响很小。
set -euo pipefail
src="${1:?用法: fetch.sh <工作目录>}/src"
mkdir -p "$src"
cd "$src"

get() { # 目标 地址
    [[ -s "$1" ]] && return
    curl -fsSL --retry 8 --retry-all-errors -C - -o "$1.part" "$2"
    mv "$1.part" "$1"
    echo "已下载 $1"
}
repo() { # 目录 仓库 提交
    [[ -e "$1/.git" ]] && [[ "$(git -C "$1" rev-parse HEAD)" == "$3" ]] && return
    git init -q "$1"
    git -C "$1" fetch -q --depth 1 "https://github.com/$2" "$3"
    git -C "$1" checkout -q FETCH_HEAD
    echo "已下载 $1"
}

hf=https://huggingface.co/datasets
pids=()
repo wanxiang amzxyz/rime_wanxiang 1cfd0b0aef6f1be3cdf31b9240370135eb77ebc0 & pids+=($!)
repo KdConv thu-coai/KdConv 653db76432de09a004ba708a68f8bbd5500e6bec & pids+=($!)
repo CrossWOZ thu-coai/CrossWOZ df82c9fdff91b9b130f2d6b89110d3870ba6260e & pids+=($!)
repo CPED scutcyr/CPED 1e4b81c28a123f22387e06664f37e5dc9322380f & pids+=($!)
get jieba.txt https://raw.githubusercontent.com/fxsjy/jieba/67fa2e36e72f69d9134b8a1037b83fbb070b9775/jieba/dict.txt & pids+=($!)
get lccc.jsonl.gz "$hf/silver/lccc/resolve/5bd582fa28cd7143f2f9c852e08e23089d677c44/lccc_base_train.jsonl.gz" & pids+=($!)
get wiki.parquet "$hf/0xDing/wikipedia-cn-20230720-filtered/resolve/f7289c141c0ca9430ae3ae537d596ad57f5f2916/default/train/0000.parquet" & pids+=($!)
for p in zhwiki zhwiktionary; do
    get "$p-titles.gz" "https://dumps.wikimedia.org/$p/latest/$p-latest-all-titles-in-ns0.gz" & pids+=($!)
done
for p in "${pids[@]}"; do wait "$p"; done
