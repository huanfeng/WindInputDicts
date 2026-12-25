#!/usr/bin/env bash
# make.sh <工作目录> <输出目录>：从头生成拼音词库。已有的中间结果不重做；要重做哪一步，删掉它的输出再跑。
# 需要 g++（C++20）与 Python 3.12+，依赖见 requirements.txt。峰值内存在 20 GB 以上，工作目录约 3 GB。
# PYTHON 指定解释器，JOBS 指定计数线程数（默认为核数的一半）。
set -euo pipefail
tools="$(cd "$(dirname "$0")" && pwd)"
work="$(mkdir -p "${1:?用法: make.sh <工作目录> <输出目录>}" && cd "$1" && pwd)"
out="$(mkdir -p "${2:?用法: make.sh <工作目录> <输出目录>}" && cd "$2" && pwd)"
py="${PYTHON:-python3}"
corpora=(wiki web lccc dialogue)
cd "$work"

need() { [[ ! -s "$1" ]] && echo "→ $1"; }
all() { local p rc=0; for p in "$@"; do wait "$p" || rc=1; done; return $rc; }

"$tools/fetch.sh" "$work"
for t in count mine em; do
    [[ $t -nt "$tools/$t.cc" && $t -nt "$tools/textscan.h" ]] || g++ -std=c++20 -O2 -pthread -o $t "$tools/$t.cc"
done

pids=()
for c in "${corpora[@]}"; do
    if need $c.txt; then "$py" "$tools/corpus.py" . $c & pids+=($!); fi
done
if need entries.pkl; then "$py" "$tools/lexicon.py" . & pids+=($!); fi
all "${pids[@]}"

if need mined.txt; then ./mine src/jieba.txt 60 mined.txt "${corpora[@]/%/.txt}"; fi
if need more.tsv; then
    # 词典、标题补充的在前，挖出来的去掉已有的接在后面
    awk -F'\t' 'FILENAME == "mined.txt" { if (!($1 in had)) print $1 "\tmined"; next }
                { had[$1] = 1 } FILENAME == "extra.tsv"' entries.txt extra.tsv mined.txt > more.tsv
    cut -f1 more.tsv > more.txt
fi
if need chars.txt; then
    awk -F'\t' '!/^#/ && NF >= 2 { print $1 }' src/wanxiang/dicts/zi.dict.yaml | LC_ALL=C sort -u |
        "$py" -I -c 'import sys; sys.stdout.writelines(l for l in sys.stdin if len(l) == 2)' > chars.txt
fi
for c in "${corpora[@]}"; do
    for k in entries more chars; do
        if need ${k}_$c.npy; then
            ./count $k.txt src/jieba.txt $c.txt ${k}_$c.tsv
            "$py" -I -c 'import sys, numpy as np
np.save(sys.argv[2], np.array([l.rstrip("\n").split("\t")[1:] for l in open(sys.argv[1])], np.int32))' ${k}_$c.tsv ${k}_$c.npy
            rm ${k}_$c.tsv
        fi
    done
done
if need prob.npy; then OMP_WAIT_POLICY=PASSIVE "$py" "$tools/classify.py" .; fi
if need candidates.tsv; then "$py" "$tools/candidates.py" .; fi
if need counted.tsv; then ./em candidates.tsv 3 counted.tsv lccc.txt,dialogue.txt=.6 web.txt=.3 wiki.txt=.1; fi
"$py" "$tools/build.py" . "$out"
