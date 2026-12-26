# WhaleYing Memory

[简体中文](README.zh-CN.md) · [Architecture](ARCHITECTURE.md) · [Plugin](plugin/README.md) · [Archived scores](results/README.md)

**Find evidence in long notes and inspect the source behind each hit.** WhaleYing provides a text retrieval path and a structured path for facts, events, measurements and entities. The application decides when to search, what to persist and how to carry context across sessions.

[Memory v0.3.0 archive](https://zenodo.org/records/25657772) · [Previous v0.2.0 archive](https://zenodo.org/records/24900535) · [All versions](https://doi.org/10.5281/zenodo.24402954)

[Download the source](https://github.com/jing-ying-dev/whale-ying-memory/archive/refs/heads/main.zip), unzip it and open a terminal in the folder containing `README.md`. The commands below work with the v0.3.0 source archive or the current checkout.

## Quick start

From a source checkout, run this with Python 3.10 or later. The example uses only the standard library and the bundled plugin. It does not download a model or read an API key.

```sh
python -X utf8 examples/offline_retrieval.py
```

```json
{"source": "sample", "start": 25, "end": 53, "quotable": true, "quote": "The telescope is in room 12."}
```

Create `out/notes.txt` as a UTF-8 file with one piece of evidence per line. Replace the search term with a word in the file.

```sh
python -X utf8 examples/offline_retrieval.py --file out/notes.txt --query telescope
python -X utf8 examples/offline_retrieval.py --hint-only
```

The [example](examples/offline_retrieval.py) makes a raw row for each nonblank line and runs BM25 with folding off. It returns the highest positive match or prints `null` and exits 1. The half-open offsets count characters in the decoded text, including original line breaks. A verified quote equals the source slice `text[start:end]`. With `--hint-only`, the source is withheld from the verifier and the quote is omitted. A matching slice establishes where the text came from. It cannot establish whether a claim is true or current.

### Try the four tables

```sh
python -X utf8 examples/four_tables.py
```

[Five hand-prepared rows](examples/four_tables.py) cover all four tables.
The telescope moved from room 12 to room 14. P2 preserves both source sentences
and flags their conflict. Only the earlier record is marked invalidated. Both
quotations can be verified, even though they describe different points in time.

The plugin tokenizer keeps periods inside ASCII tokens. For instance, a search
for `lens` can miss `lens.` at the end of a sentence. The example uses `cleaned`
to find that event.

## Choose a workflow

| Need | Entry point | What to expect |
|---|---|---|
| Search prepared records | [Plugin](plugin/README.md) | In-memory BM25. The default configuration selects four structured tables. `offline_retrieval.py` explicitly selects raw rows. |
| Organize a document into four tables | [Extractor](extractor/) and [standalone CLI](whaleying/standalone.py) | Model-assisted extraction, schema checks and source references. Inspect the output before using it. |
| Answer from a prepared store | [Standalone CLI](whaleying/standalone.py) | A latest-version view, field-weighted BM25, optional dense retrieval, model reranking and answering. |
| Check an archived score | [Reproduction guide](docs/reproduction.md) | Local checks on saved answers. No generation. |

**Folding depends on the entry point.** The CLI filters invalidated keyed facts and measurements at query time. The plugin uses P2 signatures and can retain conflicting values. P2 can merge records with distinct quotations. Keep the original rows if you need history. See [the policy table](ARCHITECTURE.md#record-views).

## Optional model workflow

For extraction and model-backed answers, run these commands from the checkout in a fresh Python environment. Dependencies may be large.

```sh
python -X utf8 -m pip install -e .
whaleying --help
```

Use the [example configuration](.env.example) to create a Git-ignored `.env` in the checkout root, or set process environment variables. For a regular `python -m pip install .` installation, configure the packaged CLI through the environment. The plugin, examples and historical data remain in the checkout.

| Task | Configuration |
|---|---|
| Extract rows and rerank candidates | `DEEPSEEK_API_KEY` and `DEEPSEEK_MODEL`, with an Ollama option in the sample |
| Answer questions | `OPENAI_API_KEY`, `OPENAI_MODEL` and optional `OPENAI_BASE_URL` |

`--model` overrides the environment, which takes precedence over `.env`. A local extractor still needs a separately configured answer provider. The commands below may download weights, send documents, evidence or questions to providers and incur charges. Check both endpoints first. Put your own UTF-8 text in the Git-ignored `out/` directory and choose a fresh output path.

```sh
whaleying ingest --doc out/notes.txt --out out/notes-store.json
whaleying ask --store out/notes-store.json --question "Where is the telescope?"
```

If extraction produces no rows, the CLI exits 1 and leaves the output untouched. Run the second command only after checking the first command succeeded and the row count makes sense. An empty store, empty folded view or blank answer also exits 1. Check stderr and source coverage for partial extraction failures. See the [prebuilt stores](stores/README.md) for other inputs.

## Benchmark results

```sh
python -X utf8 scripts/summarize_results.py
```

This checks 1,500 saved answers across 15 runs. On the 262k single-hop task, the six archived GPT-4o-mini runs average **92.0%** substring exact match. The previously highlighted **93.2%** excludes run 2. [All runs and their limits](results/README.md) are listed together.

[WhaleYing Benchmark Lab](https://github.com/jing-ying-dev/whale-ying-benchmark-lab) maintains the separate multi-hop archive, including [three original 3B runs](https://github.com/jing-ying-dev/whale-ying-benchmark-lab/blob/4fa3d6dc6f5efc23582ca0864d73603745825a2b/results/README.md) scored by the Lab's normalized exact match. Those scores have different inputs and scoring rules. Older release summaries, including the 91/48 table, remain in the [historical README](https://github.com/jing-ying-dev/whale-ying-memory/blob/26f3ab49b32aaed27af8be80a0a6c9c79629a5c6/README.md#benchmark-results).

## Demo

The [single-question recording](assets/demo-single-question.gif) and [batch recording](assets/demo-batch-questions.gif) show an earlier model-backed interface. Questions and answer keys are from [MemoryAgentBench](https://github.com/yyhugo/MemoryAgentBench), MIT, © 2026 Yuanzhe Hu. The recordings illustrate the workflow and do not establish autonomous tool use.

## Development

Run the main suite after installing dependencies. The plugin has its own checks.

```sh
python -X utf8 -m unittest discover -s tests -v
python -X utf8 plugin/tests/test_core.py
python -X utf8 plugin/tests/test_cli_contract.py
python -X utf8 plugin/check_spec.py
```

DeepSeek collaborated on implementation and documentation. From 24 to 26 December 2026, ChatGPT and Codex helped with retrieval documentation, packaging and regression tests.

[Changes and compatibility](CHANGELOG.md) · [Contributors](CONTRIBUTORS.md) · [Release citation](CITATION.cff) · [Apache-2.0](LICENSE)
