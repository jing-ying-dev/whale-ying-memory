# WhaleYing Memory

[English](README.md) · [架构与字段](ARCHITECTURE.md) · [插件指南](plugin/README.zh-CN.md) · [历史答卷](results/README.md)

**从长篇记录中检索证据，回到原文核对出处。** 可以直接检索文本，也可以先将材料整理成事实、事件、度量、实体四张表。什么时候发起检索、哪些内容长期保存、跨会话如何延续，由接入方决定。

[Memory v0.3.0 归档](https://zenodo.org/records/25657772) · [上版 v0.2.0 归档](https://zenodo.org/records/24900535) · [所有版本](https://doi.org/10.5281/zenodo.24402954)

首次使用请[下载源码](https://github.com/jing-ying-dev/whale-ying-memory/archive/refs/heads/main.zip)并解压，在含 `README.md` 的目录打开终端。以下命令可在 v0.3.0 归档或当前源码中运行。

## 先在本地找回一句原文

在仓库根目录使用 Python 3.10 或更高版本。示例只用标准库和仓库内的插件，无需安装依赖、下载模型或配置密钥。

```sh
python -X utf8 examples/offline_retrieval.py
```

```json
{"source": "sample", "start": 25, "end": 53, "quotable": true, "quote": "The telescope is in room 12."}
```

也可以在 `out/notes.txt` 准备自己的 UTF-8 文本，每行一条记录。将查询词换成文件里实际出现的词。

```sh
python -X utf8 examples/offline_retrieval.py --file out/notes.txt --query telescope
python -X utf8 examples/offline_retrieval.py --hint-only
```

[示例](examples/offline_retrieval.py)把非空行制成原文记录，关闭折叠，用 BM25 找到得分最高的正分匹配。没有正分时打印 `null`，退出码为 1。位置从零开始，按解码后的字符计数，保留原有换行。核验时检查 `text[start:end]` 是否等于引句。使用 `--hint-only` 时不向核验器提供原文，只返回定位线索。切片一致仅能核实出处，事实真假和时效要另行判断。

### 看四表如何处理一条更新

```sh
python -X utf8 examples/four_tables.py
```

[五条手工准备的记录](examples/four_tables.py)覆盖四张表。望远镜从 12 室移到了 14 室。P2 会保留两条位置记录，给两条都标上冲突，只有旧记录带有失效标记。两句都能核对到原文，它们描述的是不同时间的情况。

插件分词器会保留英文词中的句点。用 `lens` 搜索可能漏掉句末的 `lens.`，示例中用 `cleaned` 找到这条事件。

## 按用途选入口

| 用途 | 入口 | 实际行为 |
|---|---|---|
| 检索预制记录 | [插件](plugin/README.zh-CN.md) | 内存中运行 BM25。默认选取四张结构化表，`offline_retrieval.py` 显式切到原文行。 |
| 从文档生成四表 | [抽取器](extractor/) 与[独立命令行](whaleying/standalone.py) | 模型辅助抽取、结构检查及出处记录。使用前应检查输出。 |
| 用预制库回答问题 | [独立命令行](whaleying/standalone.py) | 旧折叠、多字段 BM25、可选向量检索、模型重排与作答。 |
| 检查历史分数 | [复核方法](docs/reproduction.md) | 本地重新判分，不生成新回答。 |

**不同入口的折叠策略有区别。** 独立命令行在查询时过滤有键且标为失效的事实与度量。插件按 P2 签名去重，可保留冲突值，也可能合并引文不同的记录。需要追溯历史时，请保留完整底库。具体规则见[视图说明](ARCHITECTURE.md#record-views)。

## 可选的模型流程

只有自动抽取和模型作答需要此步骤。在独立 Python 环境中，从源码根目录运行。安装可能需要较大下载。

```sh
python -X utf8 -m pip install -e .
whaleying --help
```

参照[配置样例](.env.example)在仓库根目录建立不受 Git 跟踪的 `.env`，或直接设置进程环境变量。普通安装 `python -m pip install .` 使用打包后的命令行，请通过进程环境变量传入设置。插件、示例和历史数据仍从源码目录运行。

| 用途 | 配置 |
|---|---|
| 文档抽取、候选证据重排 | `DEEPSEEK_API_KEY` 及 `DEEPSEEK_MODEL`，可按样例切换到 Ollama |
| 问题作答 | `OPENAI_API_KEY`、`OPENAI_MODEL` 和可选的 `OPENAI_BASE_URL` |

`--model` 优先于环境变量，进程环境变量优先于 `.env`。把抽取切到本地后仍要单独配置作答端。以下命令可能下载权重、向外部服务发送文档、证据或问题并产生费用。请先确认两个服务的地址。输入和输出可放在已被 Git 忽略的 `out/` 目录。准备好自己的 UTF-8 文本后使用新的输出路径。

```sh
whaleying ingest --doc out/notes.txt --out out/notes-store.json
whaleying ask --store out/notes-store.json --question "Where is the telescope?"
```

抽取为零行时退出码为 1，原文件保持不变。只有抽取成功且核对行数后再运行第二条，避免误用旧库。空库、折叠后无记录或回答为空时，命令也会以 1 退出。部分抽取可能失败，请检查错误输出和来源覆盖。[预制库说明](stores/README.md)列出了现有文件。

## 历史结果

```sh
python -X utf8 scripts/summarize_results.py
```

脚本核对 15 轮共 1,500 条保存的回答。262k 单跳任务的 GPT-4o-mini 六轮子串精确匹配均值为 **92.0%**。早期强调的 **93.2%** 排除了第 2 轮。详见[全部轮次与限制](results/README.md)。

[WhaleYing Benchmark Lab](https://github.com/jing-ying-dev/whale-ying-benchmark-lab) 保存另一组多跳实验，包括按 Lab 归一化精确匹配评分的 [3B 三轮历史答卷](https://github.com/jing-ying-dev/whale-ying-benchmark-lab/blob/4fa3d6dc6f5efc23582ca0864d73603745825a2b/results/README.md)。两边输入和判分规则不同。包含 91/48 表格的[历史首页](https://github.com/jing-ying-dev/whale-ying-memory/blob/26f3ab49b32aaed27af8be80a0a6c9c79629a5c6/README.md#benchmark-results)保留供追溯。

## 演示与测试

[单题](assets/demo-single-question.gif)和[批量](assets/demo-batch-questions.gif)录像来自早期接入模型的界面。题目和答案来自 [MemoryAgentBench](https://github.com/yyhugo/MemoryAgentBench)，MIT，© 2026 Yuanzhe Hu。录像展示了显式调用后的流程，无法说明模型会不会主动检索。

安装依赖后运行主测试和插件检查。

```sh
python -X utf8 -m unittest discover -s tests -v
python -X utf8 plugin/tests/test_core.py
python -X utf8 plugin/tests/test_cli_contract.py
python -X utf8 plugin/check_spec.py
```

DeepSeek 参与了代码实现和文档编写。2026 年 12 月 24 日至 26 日，ChatGPT 与 Codex 协助完成检索说明、打包修复和回归测试。

[变更与兼容说明](CHANGELOG.md) · [贡献者](CONTRIBUTORS.md) · [发布版引用信息](CITATION.cff) · [Apache-2.0](LICENSE)
