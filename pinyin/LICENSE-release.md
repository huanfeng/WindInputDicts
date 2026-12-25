# 清风输入法拼音词库

本词库由 [WindInputDicts](https://github.com/huanfeng/WindInputDicts) 的 `pinyin/` 目录里的脚本生成，
采用 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.zh-hans) 许可（知识共享 署名—相同方式共享 4.0 国际）。
转载或修改时请注明「清风输入法拼音词库」、附上本文件，并以相同许可发布修改后的版本。

词库里只有文字、拼音和词频，不含任何语料原文。

## 文件

| 文件 | 内容 |
|---|---|
| `char.dict.yaml` | 单字 |
| `common.dict.yaml` | 常用词 |
| `pair.dict.yaml` | 两字搭配（在说、都有） |
| `extended.dict.yaml` | 扩展词 |
| `phrase.dict.yaml` | 短句搭配 |
| `place.dict.yaml` | 地名 |
| `person.dict.yaml` | 人名 |

格式为 rime 的 `.dict.yaml`：文字、拼音、词频，以 TAB 分隔。

## 来源

词条与读音：

- [万象拼音 rime_wanxiang](https://github.com/amzxyz/rime_wanxiang)，作者 amzxyz，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。
  取基础、地名、名人、艺人与单字表的词条和读音；做了筛选、分级、读音修正，词频重新统计，没有使用原来的权重。
- [结巴分词 jieba](https://github.com/fxsjy/jieba) 的词典，Copyright (c) 2013 Sun Junyi，[MIT](https://github.com/fxsjy/jieba/blob/master/LICENSE)。用来补充词条和切分。
- [中文维基百科](https://zh.wikipedia.org)与[维基词典](https://zh.wiktionary.org)的条目标题，作者为各自的贡献者，CC BY-SA 4.0。用来补充词条。

只用来统计词频和发现常用搭配的语料：

- [LCCC](https://github.com/thu-coai/CDial-GPT)（A Large-Scale Chinese Short-Text Conversation Dataset，Wang et al., 2020），MIT
- [KdConv](https://github.com/thu-coai/KdConv)、[CrossWOZ](https://github.com/thu-coai/CrossWOZ)、[CPED](https://github.com/scutcyr/CPED) 的训练划分，Apache-2.0
- [FineWeb-2](https://huggingface.co/datasets/HuggingFaceFW/fineweb-2) 中文部分的抽样，[ODC-BY 1.0](https://opendatacommons.org/licenses/by/1-0/)，另受 Common Crawl 使用条款约束
- [中文维基百科](https://zh.wikipedia.org)正文（2023-07-20 快照，经 [wikipedia-cn-20230720-filtered](https://huggingface.co/datasets/0xDing/wikipedia-cn-20230720-filtered) 整理），CC BY-SA 4.0
