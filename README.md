# 清风输入法词库源数据

[清风输入法](https://github.com/huanfeng/WindInput)的词库数据，整仓 [MIT](LICENSE) 许可，来源见 [NOTICE](NOTICE.md)：

- **拼音词库**：生成脚本和修正表，见 [pinyin/](pinyin/README.md)。生成的词库在
  [Release](https://github.com/huanfeng/WindInputDicts/releases) 里，许可另计（CC BY-SA 4.0）。
- **五笔 86 码表**的源数据，派生自 [rime-wubi86-jidian](https://github.com/KyleBing/rime-wubi86-jidian)，在本仓独立维护。
  以下各节说的都是它。

> **五笔部分的状态：建设中。** 清风当前发行版的五笔词库仍直接取自 rime-wubi86-jidian；本仓数据达到可替换的程度后才会切换。

五笔部分存的是**源数据**，不是输入法直接加载的词库。清风构建时由 `wind-tools/gen_dict` 读取本仓，
按词频赋权、做简码分层后生成发行词库。

## 目录结构

```
words/                    方案无关的词表：只有文字和可选的权重档位，不带编码
  base.dict.yaml            主词组
  extra.dict.yaml           扩展词：新词、网络用语等（按 ## 分组）
  district.dict.yaml        行政区域：省市县区（行序即层级，第 3 列为行政区划代码）
schemes/wubi86/           五笔 86 专属数据
  chars/                    单字全码与简码，按字集分级，每个字只出现在一个级别里
    level1.dict.yaml          《通用规范汉字表》一级
    level2.dict.yaml          二级
    level3.dict.yaml          三级
    gbk.dict.yaml             GBK 中不属于通规表的字
    gb18030.dict.yaml         GB18030-2000 其余字（主要是 CJK 扩展 A），发行时单独成库、默认关闭
  overrides.dict.yaml       主表里规则推不出的条目：容错码、简码词、非汉字
  extra_codes.dict.yaml     扩展词在五笔 86 下替换规则码的编码
  emoji / english / symbols 自带编码的扩展条目
pinyin/                   拼音词库的生成脚本，见其中的 README
tools/                    迁移、导入与校验脚本（只用 Python 3 标准库）
```

## 文件格式

沿用 rime `.dict.yaml` 外形：`---` 到 `...` 是文件头，头里必须有单行的 `columns: [...]`；
之后每行一条，列之间用 **TAB** 分隔；`## 名称` 是分组行，`#` 开头的行是注释。

- 词表（`words/`）：`text, weight`。权重可空，表示默认档。
- 方案层：`text, code, weight[, stem]`。权重沿用 jidian 的优先级档位（10/20/30…，越大越靠前）；
  **空权重有含义**：表示该条排在同码最前（jidian 的容错码词即如此），不要随手补成数字。

## 五笔 86 出码规则

词组编码由单字**全码**（每字的最长码）按下列规则生成：

| 词长 | 取码 |
|---|---|
| 2 字 | 字1 前两码 + 字2 前两码 |
| 3 字 | 字1 首码 + 字2 首码 + 字3 前两码 |
| 4 字及以上 | 字1、字2、字3 首码 + 末字首码 |

所以补词只需写文字。词里的字必须已在 `chars/` 里，否则构建报错。

## 补词

- 新词写进 `words/extra.dict.yaml` 对应分组，只写文字，可选权重。
- 规则推不出、需要特殊编码的，在 `schemes/wubi86/extra_codes.dict.yaml` 写「文字 + 编码」。
- 只接受自行整理或宽松许可（MIT、BSD、Apache-2.0、CC0 等）的数据；GPL、CC BY-SA 等著佐权许可、
  或来源不明的数据不收。

## 验证

在清风主仓的 `feat/wubi-dict-source` 分支里用本仓生成词库（尚未合入 main）：

```sh
WIND_DICTS_DIR=/path/to/WindInputDicts ./scripts/dev.sh gen-data
```

或直接调用生成工具：

```sh
cargo run -p wind-tools --bin gen_dict -- --source /path/to/WindInputDicts --cache .cache --out <输出目录>
```
