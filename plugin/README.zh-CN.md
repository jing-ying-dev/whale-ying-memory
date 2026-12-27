# WhaleYing 检索插件

[English](README.md) · [仓库说明](../README.zh-CN.md)

插件对预先准备好的记录运行 BM25 检索，并对照来源文本核验引句。只需 Python 3.10 以上版本的标准库。全程在内存中运行，无需密钥、模型或安装第三方包。

## 用仓库样例试跑

从仓库根目录开始。进入 `plugin/` 后，本文其余命令均在此目录执行。插件模块名是 `whale_memory`。独立的 `whaleying` 命令使用另一套流程，可能调用模型。

```sh
cd plugin
python -X utf8 -m whale_memory ingest tests/fixtures/store_sample.json
python -X utf8 -m whale_memory search tests/fixtures/store_sample.json "Dianetics author" --k 2
python -X utf8 -m whale_memory gate
```

样例有 300 行，带字符位置，但未附原始文本块。可预期出现 300 条警告、0 个硬失败。两个检索命中只显示块 ID 和「不可引用」提示。不提供决策记录时，`gate` 显示「关闭（默认）」并以 0 退出。命令帮助使用英文，状态消息保留原来的中文标签。

要试自己的 UTF-8 纯文本，可从仓库根目录运行[按行检索示例](../examples/offline_retrieval.py)。它显式选择 raw 行并关闭折叠。

## 核查一条引文

把下面的 JSON 数组保存为 `plugin/` 里的 `rows.json`。也支持带 `rows` 数组的 JSON 对象。

```json
[{"table": "facts", "source_chunk_id": "note", "抽取位置": 5, "quote": {"原文": "Meet in Room 4."}}]
```

将对应的来源文本保存为 `chunks.json`。两个文件均用 UTF-8 编码。

```json
{"note": "Memo\nMeet in Room 4."}
```

```sh
python -X utf8 -m whale_memory search rows.json "Room" --source-texts chunks.json
python -X utf8 -m whale_memory quotable rows.json --source-texts chunks.json
```

预览显示 `Meet in Room 4.`，核验结果为 1/1。只改原始文本中的房间号再运行，检索返回定位提示，`quotable` 退出码为 1。省去来源文件时，`quotable` 退出码为 2。

`抽取位置` 从解码后文本块的第 0 个字符算起。引文必须非空，且和从该位置起的切片逐字相符，包括空白。只有块 ID 可以定位线索，无法验引文。命令行预览会去除首尾空白，最多展示 80 个字符。需要完整引文时，只在 `Hit.quotable` 为真时读取 `Hit.quote`。内部的行对象仍可能包含未经核验的文本。

## 命令与退出码

| 命令 | 行为 | 输入格式正确时的退出码 |
| --- | --- | --- |
| `ingest` | 检查预制行并显示折叠后的数量。不从纯文本抽取事实，不写入数据库。 | 0 表示通过或仅有警告，1 表示硬失败 |
| `search` | 对折叠视图排序。命令行默认最多返回 5 条，Python 的 `MemoryStore.search` 默认 10 条。 | 0 表示有返回行，零分也算。1 表示无返回行 |
| `quotable` | 在折叠视图上报告来源覆盖率与重建一致率。 | 一致率达到 80% 返回 0，低于阈值返回 1，无可验行返回 2 |
| `gate` | 检查可选的抽取决策记录，不运行抽取。 | 未提供记录（关闭）和获准启用均返回 0。捕获到 `DecisionError` 时返回 2 |

参数错误也可能返回 2。文件或 JSON 解析失败可能发生在这些检查之前。程序需要判断是否允许启用时，请读取 Python 的 `decision.gate(...).allowed`，不要仅使用命令行退出码。

**覆盖率**为具备字符位置且能取得来源文本的行数除以折叠后总行数。**重建一致率**为逐字匹配行数除以可验行数。抽取器可能在同一份原文中查找引句来生成位置。所以即便一致率为 100%，也无法证明抽取准确、实体匹配正确或事实仍然有效。

## 检索配置与设计取舍

- **表与折叠。** 默认选择 `facts`、`metrics`、`cards`、`identities`。[折叠程序](whale_memory/fold.py)排除删除标记和受影响的卡片，再按表名和内容组合成签名。内容依次取行文本、逐字引文、载荷中的 text，取首个可用项。同签名保留版本号最高的一行，同版本取后出现的行。来源和引句不同的记录也可同签名。事实或度量行同键多签名时标记冲突。程序不会仅因 `invalidated_at` 非空就删行，便于后续核查竞争版本。
- **卡片删除标记。** 折叠时，程序逐项匹配[卡片内容](../ARCHITECTURE.md#record-views)。例如，删除对象为 `table` 时，正文提及 `table` 的卡片会被过滤。字段名、表名和来源编号不会触发过滤。原始记录保留。
- **排序。** [内置 BM25](whale_memory/bm25.py) 使用 ASCII 词元和中文双字切分，`k1=1.5`，`b=0.75`。优先检索逐字引文，缺失时回退到行文本。可选的 `--multi-field` 模式将主体和正文分别按 3 和 1 加权。单靠词面重合难以识别同义改写或判断哪个冲突版本可信。
- **决策记录。** [准入检查](whale_memory/decision.py)核对配置指纹、统计文件及其 SHA-256、语料与计数是否一致，以及可选的 UTC 复核日期。多跳占比至少为 0.30，或统计文件中的 `temporal_updates` 为真。审批人缺失或与决策人同名时标记 `self_approved`。显式提供的决策路径必须指向可读取的 JSON 文件。

## 离线检查与历史

```sh
python -X utf8 tests/test_core.py
python -X utf8 tests/test_cli_contract.py
python -X utf8 check_spec.py
```

[原插件说明](https://github.com/jing-ying-dev/whale-ying-memory/blob/26f3ab49b32aaed27af8be80a0a6c9c79629a5c6/plugin/README.md)保留了早期设计决策和测量记录。请按历史资料理解，尤其要区分同签名与引文逐字重复。[Lab 插件边界规格](https://github.com/jing-ying-dev/whale-ying-benchmark-lab/blob/4fa3d6dc6f5efc23582ca0864d73603745825a2b/docs/规格-插件边界-20261205.md)说明了更大系统中的分工。
