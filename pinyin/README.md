# 拼音词库

清风输入法拼音、双拼方案的主词库，约 76 万词条，另有单字表。这里存生成脚本和人工修正表（MIT）；
**生成的词库不入库**，作为 [Release](https://github.com/huanfeng/WindInputDicts/releases) 附件发布，
用到了著佐权许可的语料，单独以 CC BY-SA 4.0 许可，来源与署名见 [LICENSE-release.md](LICENSE-release.md)。

## 做法

1. 词条和读音取自万象拼音，补上结巴词典、维基条目标题，以及语料里挖出的常用搭配。
2. 词频自己统计：会话、网页、百科三类语料按 6 : 3 : 1 加权，偏向日常会话。用候选词表自己切分语料，迭代三轮，
   每处文字只归一个词，免得短语和它里面的词重复计数。
3. 分级：词典收录的，或分类器判断为词的，按词频分成常用词和扩展词；其余是短句搭配。地名、人名单独成库。

## 生成

```sh
pinyin/tools/make.sh <工作目录> <输出目录>
pinyin/tools/package.sh <输出目录> <版本> <存放目录>    # 打成 Release 附件，打印 sha256
```

需要 g++（C++20）、Python 3.12+ 与 `requirements.txt` 里的包。要下载约 2 GB 数据，峰值内存在 20 GB 以上。
维基的条目标题只有最新版可取，重新生成时词条会有极少量出入；其余来源都固定在具体版本。

清风主仓在 `scripts/lib/pinyin-dict.env` 里写明所用的版本和 sha256。试用本地生成的词库：

```sh
WIND_PINYIN_DICT_DIR=<输出目录> ./scripts/dev.sh gen-data
```

## 人工修正

- `fixes/readings.tsv`：读音修正。词、读音，以 TAB 分隔；第一个读音为主，其余为次。
- `fixes/exclude.txt`：不随包分发的词，只记哈希。

发现读音不对或缺常用词，欢迎改这里或提 Issue。词频是统计出来的，不接受逐条调整。
