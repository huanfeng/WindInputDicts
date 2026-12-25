# 数据来源与许可

本仓库入库的内容全部采用 [MIT](LICENSE) 许可。作为 Release 附件发布的拼音词库不在此列，
采用 CC BY-SA 4.0，来源见 [pinyin/LICENSE-release.md](pinyin/LICENSE-release.md)。

## rime-wubi86-jidian

- 仓库：https://github.com/KyleBing/rime-wubi86-jidian ，作者 Kyle Bing
- 许可：MIT（2026-10-29 起；此前为 Apache-2.0）
- 使用：`wubi86_jidian.dict.yaml`、`wubi86_jidian_extra.dict.yaml`、`wubi86_jidian_extra_district.dict.yaml`
  经 `tools/migrate_from_jidian.py` 一次性拆分为本仓结构，此后在本仓独立维护
- 加工：
  - 单字按《通用规范汉字表》一二三级、GBK、GB18030-2000 分级存放
  - 能按五笔 86 规则出码的词组只保留文字和原始优先级，编码由构建工具重新生成；推不出的保留原编码
  - 剔除符号快捷码（`co` 开头）、反查占位码、emoji、纯 ASCII 等在清风构建中本就不用的条目
  - 剔除同一词既有规则码、又有明显错码的错码行（如「远焦 fqwg」）
- 出处说明：jidian 码表源自极点五笔（闭源免费软件），上游的许可只覆盖其贡献者的工作

## 社区补全的单字编码

- 来源：清风输入法论坛用户整理（论坛帖 t222），结合 AI 辅助校对
- 范围：通规 8105、GBK、CJK 扩展 A 中 jidian 未收录单字的五笔 86 全码
- 许可：经整理者同意按 MIT 发布

## 清风输入法维护者与贡献者的补充

后续新增与修订以 MIT 许可提供。贡献者提交即视为同意以 MIT 许可发布其贡献。

## 不收录的数据

GPL、LGPL、CC BY-SA 等著佐权许可的数据，以及来源或许可不明的数据，**不得**进入本仓库。
`pinyin/` 只收生成脚本和自行整理的修正表，用到的语料在生成时下载，产物只放 Release。
清风输入法中基于白霜拼音（GPL-3.0）派生的五笔补充词库、按白霜词频重新赋权的产物，都在
清风主仓构建时生成，不在本仓库中。
