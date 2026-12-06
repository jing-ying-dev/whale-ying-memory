# 贡献者 / Contributors

## 作者 / Author

- **Huang Jianying** ([@jing-ying-dev](https://github.com/jing-ying-dev)) —— 设计、实现、评测与文档。

## AI 协作者 / AI collaborators

这个项目是「人 ＋ 模型」一起做出来的。模型不是被动工具：它们参与过设计讨论、代码与文档的起草与审阅，
也在评测里当过基线。

- **DeepSeek**（`deepseek-chat` / `deepseek-flash`）—— 协作实现与文档；同时是本项目的主要评测基线模型。

> GitHub 的 Contributors 页只统计**提交作者**（按 commit 的邮箱匹配），AI 协作者不会自动出现在那里 ——
> 所以单独列在本文件里。

## 外部评审 / Outside review

- 多轮外部评审（记录里以 `P8xx` 编号引用）：字段形状、符号、判据口径的挑错与加严。

## 贡献约定 / How to contribute

- **报数字必须带三样**：折叠策略（`none` / `latest` / `P2`）· 折叠前还是折叠后 · 语料名；
- **报检索分必须写实现**：k1 / b / 分词 / CJK 处理，否则分数不可比；
- 改动门槛见各仓库的 `check_spec.py` 与 `docs/`；拿不准就先开 issue，把判据说清再动手。
