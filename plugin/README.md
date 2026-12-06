# WhaleYing Memory

> 四表记忆插件 **v0.9**（2026-12-07）：**默认纯 BM25 over 逐字原文**；抽取默认关（D1）。
> 边界规格：`whale-ying-benchmark-lab` 的 `docs/规格-插件边界-20261205.md`（v6）。本仓库只实现规格 §1；规格不在本仓库里，别在这里改架构决定。

## v0.9 变更（2026-12-06 → 12-07，**语义有变，读一下**）

1. **折叠改成 P2**：只去逐字重复，**不按 `_version` / `invalidated_at` 删行**；同键多值全留、标 `conflict`。
   实测同一份 262k store：金标在库 90/100 → **100/100**，覆盖@10 不变（15）。来回退用 git（见 `docs` 那侧的说明）。
2. **`deleted` 表排除补进插件侧**（旧版只有 demo 侧有），且 `object` 改成**按词匹配**（裸子串会把 `object="a"` 打成一片）。
3. **`is_quotable` 拒空 `verbatim`**（`text[0:0] == ""` 恒真，空行会被误判成「验过」）。
4. **`config.tables` 真的生效**（原先只进指纹、从不用于过滤）；默认取全四表 = 与改前行为一致。
5. **`decision.gate`**：`approved_by == decided_by` 现在标 `self_approved`（原先只判空）。
6. `Row.conflict` 从动态属性改成**声明字段**，折叠时先清零再标。
7. 重建一致率/覆盖率按 P2 重测：**18,110 行，可验率 100%、覆盖率 100%**（口径见 README 下文）。

## 它做什么

- **入行**：读抽取器导出的四表行（facts / metrics / cards / identities），归一化成 `Row`。
- **C1（分级）**：`verbatim`（`quote.原文`，真·原话）＋ `source_span`，且 span 分三级：
  - `level=char`：`start + end`；**给了原文就必须通过 `text[start:end] == verbatim`**，否则硬失败；
  - `level=chunk`：只有 chunk id —— 粗粒度，记**警告**、不算合格定位、禁止进入逐字引用结果；
  - `level=none`：硬失败。
  **`chunk` 与 `char` 不混为一谈**（混了就是把「假精确」当精确）；没有原文可回查的 char 标 `unverifiable`，也不当成验过。
- **C1 输出侧**：检索命中带 `quotable` —— **只有 `char` 级且 `text[start:end] == verbatim` 验过的命中才给 `quote`**；`chunk` 级 / 无原文可查的只给 `hint`（chunk id / 表名+行号），**不给原文**。检查层说「不可验」、输出层就不能照样递原文。
- **折叠（P2，2026-12-06 起）**：只去**逐字重复**（同 table + 同内容），不按 `_version` / `invalidated_at` 删行；同键多值全留、标 `conflict`（只是提示，不是删除依据）。
- **检索**：BM25（CJK bigram ＋ ASCII 词）over 逐字原文；**多字段默认关（C2）**——Memora A/B 已证不增益。
- **抽取开关（D1/C3）**：默认 `false`；要开必须有 decision record ＋ 统计产物 ＋ sha256，且：
  - `config_fingerprint` 必须与当前配置一致（**决定要有对象**，配置一改旧记录失效）；
  - `review_after` 过期即视为无记录（回到默认关；**按 UTC 日期**算，换机器不差一天）；
  - `approved_by` 为空 ⇒ 允许但标 `self_approved`（自测自批要看得见）；
  - 多跳阈值在 **config**（`multi_hop_ratio`，暂定 0.30），改阈值改配置、不改代码，也会让旧记录失效。
- **有界确认层（C4）**：输入候选列表、输出所选 id；空候选直接拒。

## 用法

```bash
py -3 -m whale_memory ingest tests/fixtures/store_sample.json
py -3 -m whale_memory search tests/fixtures/store_sample.json "Dianetics author" --k 3
py -3 -m whale_memory search ... "Dianetics author" --source-texts chunks.json   # 给了原文才能验 char 级、才给 quote
py -3 -m whale_memory quotable tests/fixtures/store_sample.json --source-texts chunks.json   # 重建一致率
py -3 -m whale_memory gate            # 不给 decision 文件 ⇒ 抽取关（默认）
```

## 接线前判据（真实语料已实测；extractor 仍未接）

`quotable` 要真能落地，**语料（chunk 原文）必须跟行进同一个库**；否则 `text[start:end] == verbatim` 永远验不了。

- **真实语料实测（262k / factconsolidation_mh）**：chunk 由 `demo系统/build_corpus.py` 从数据集重建（67 块；句子边界 + 4096 token，和 benchmark 同一切法）
  - 全量 18,121 行：**覆盖率 100%、重建一致率 100%（失配 0）**；
  - 折叠后 11,354 行：**重建一致率 100.0%（11354/11354）、覆盖率 100.0%**，`quotable` 退出码 0。
- 300 行夹具（只有行、没有 chunk）仍是 0% —— 保留它当**「没原文时是什么样」的对照**；退出码 2（未就绪）。
- ⚠️ **这个 100% 只能叫「重建一致率」，不是「位置正确率」**（鲸鲸 P827）：`抽取位置` 的唯一来源是 extractor 的 `find_offset(chunk, quote.原文)`，而这里的校验又是 `text[start:end] == verbatim` —— **同一个 needle、同一段 text，恒成立**。它证明的是「重建的 chunk 与抽取时的输入一致」＋「verbatim 没被改写」；**不证明**抽取质量，也不证明位置独立正确（位置根本不来自 LLM）。benchmark 没有第三方 span，本仓不提供独立校验。
- **折叠去重 18,121 → 18,110（−11）**：2026-12-06 起改用 **P2 语义**——**只去逐字重复，不按版本/时间删行**。
  旧策略（`invalidated_at` 非空就丢、每键留最新）会系统性删掉真值：实测同一份 262k store 折叠后金标在库
  **90/100**，P2 后 **100/100**，而覆盖@10 两者都是 15 ⇒ 删行零收益（流水 `1205-25`/`1206-5`，脚本 `tmp\fold_policy_ab.py`）。
  与 VersionRAG（arXiv 2510.08109）/ bitemporal 一致：**版本留在库里，判真、判新放到检索与作答侧**；
  同键多值不删，只标 `conflict=True`（这份语料里 13,514/18,110 条带冲突标记 —— 语料本身就是成对冲突句，别把它当异常信号）。
- ⚠️ 下面「折叠后 11,354 行」那一组 quotable 数字是**旧 fold 策略下测的**，P2 之后需重测（行数变了，分母也跟着变）。
- **两个数分开报**：重建一致率（验过 ÷ 有原文可查，C1 判据 ≥80%）；覆盖率（有原文可查 ÷ 全部，单报）。
- **不许 strip `verbatim`**：真实语料里有 5 行 `quote.原文` 首尾带空白；一 strip 长度变、`text[start:end]` 全错（实测折叠后 4 条失配）。
- **退出码三态**：`0` 过 / `1` 不合格 / `2` 未就绪；CI 要显式允许 2、把 1 当红灯。
- **还没做的**：extractor 调用（真抽取）与作答都还没接；上面验的是「行 + chunk 能对上」，不是「抽取质量」。

## 检查

```bash
py -3 check_spec.py        # D1 / C1–C4（离线，用 tests/fixtures 的真实行）
py -3 tests\test_core.py   # 单测：归一化 / 折叠 / 分词 / 打分 / 确认层 / 闸门
```

## 已知边界（不藏）

- 检索是**纯词面**（CJK bigram）：同义、改写召回不了。这是词面法的天花板，不是 bug。
- **中文用 bigram**（不是词典/模型），中英混排吃亏。
- **本体不调 LLM**：抽取、作答都在外面接；v0 只做存储 / 折叠 / 检索 / 闸门。
- **折叠只做「同内容去重」**：措辞变了（同一事实换句话写）压不住 —— 已知缺口，v0 不加语义去重。旧版按 `_item_key` + 版本删行，会系统性删掉真值（金标在库 90→100），已废弃。
- **chunk 级 span 是粗粒度**：300 行的 chunk 里定位等于没定位；这类行**不能**进逐字引用结果。要升级就得补「chunk → 原文」的映射，让 `text[start:end] == verbatim` 能真验。
- **报检索分必须写实现**（k1/b/分词/CJK 处理），否则不可比（手搓 BM25 与 rank_bm25 同参数能差 5pp，鲸鲸 P802）。
- v0 没有向量腿；要接也得先有判据（≥30 张卡量 top-3 recall，同义掉 >20% 才当 rerank）。

## 目录

```
whale_memory/
  model.py    行归一化 + C1 分级报告（char / chunk / none）
  config.py   配置（tables / fold / multi_field）—— D1 的「决定对象」指纹
  fold.py     折叠去重（只去逐字重复、不按版本删行；同键多值标 conflict）
  bm25.py     BM25（CJK bigram + ASCII 词，自实现）
  store.py    入行 / 折叠 / 检索（多字段默认关，C2）
  decision.py 抽取闸门（D1 / C3：产物 + sha256 + 配置指纹 + 复核期 + 复核人）
  confirm.py  有界确认层（C4）
  cli.py      ingest / search / quotable / gate
check_spec.py 规格 §5 的记忆插件检查（D1 / C1–C4）
tests/        离线单测 + 真实行夹具（300 行，取自 262k store）
```

## 出处

- 规格：`whale-ying-benchmark-lab` 的 `docs/规格-插件边界-20261205.md`（v6）
- 参考实现：`demo系统/our_system.py`（`_fold_latest` / `_subject_body` / BM25 3:1）
- 中文分词坑：鲸鲸 P797（英文 tokenizer 把中文整段切空）
