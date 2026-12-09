<div align="center">

# 🐋 WhaleYing Memory

### Structured long-term memory for AI agents

**Extract facts. Resolve updates. Retrieve evidence. Answer across long histories.**

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24402954.svg)](https://doi.org/10.5281/zenodo.24402954)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB.svg?logo=python&logoColor=white)](#quick-start)
[![Built with DeepSeek](https://img.shields.io/badge/built%20with-DeepSeek-4D6BFE.svg)](https://platform.deepseek.com/)
[![MemoryAgentBench](https://img.shields.io/badge/MemoryAgentBench-262k-orange.svg)](#benchmark-results)

**91% single-hop** · **48% multi-hop** on MemoryAgentBench Conflict_Resolution at 262k context (v0.2.0 config: P2 folding · BM25-only · benchmark query template · n = 100)

</div>

WhaleYing Memory turns conversations and long documents into a structured memory store. Instead of treating every retrieved chunk as equally current, it tracks which facts supersede older versions, folds memory to the latest state, retrieves evidence with hybrid search, and passes that evidence to an answer model.

It is built for the failure cases that plain long context and ordinary RAG handle poorly: **conflicting fact versions, stale retrieval, and questions that require multiple retrieval hops**.

## Demo

The demos query a prebuilt 262k memory store from an agent interface. WhaleYing loads the structured store, retrieves evidence, and sends the relevant evidence to DeepSeek for answering. The timings printed by the system are the original measured timings.

Demo questions and answer keys are from [MemoryAgentBench](https://github.com/yyhugo/MemoryAgentBench) (MIT License, © 2026 Yuanzhe Hu).

### 1. Single question: retrieve, answer, verify

<div align="center">
  <img src="assets/demo-single-question.gif" alt="Single-question retrieval, answering, timing, and answer-key verification" width="1100">
</div>

One question is sent to the agent. The interface reports store loading, retrieval, and answer time; the returned answer is then searched in the benchmark answer key to verify that it matches the labeled answer. Playback is accelerated to 1.5×.

### 2. Multiple questions: batch answer, per-question timing, verify every answer

<div align="center">
  <img src="assets/demo-batch-questions.gif" alt="Batch question answering with per-question timing and verification of every returned answer" width="1100">
</div>

Three questions are sent in one message. WhaleYing returns the three answers with retrieval and answer time for each question. Each returned answer is then searched in the benchmark answer key to verify all three against their labeled answers. Playback is accelerated to 2×.

## Why WhaleYing

| Capability | What it changes |
|---|---|
| **Structured extraction** | Converts source text into assertions, events, measurements, and identities instead of storing only opaque chunks. |
| **Supersession chains** | Marks older versions with `invalidated_at`, giving retrieval an explicit notion of what is current. |
| **Evidence-grounded records** | Deterministic validation requires extracted quotations to be substrings of the source. |
| **Hybrid retrieval** | Combines multi-field BM25, `all-MiniLM-L6-v2` vectors, and reciprocal rank fusion (RRF). |
| **Iterative multi-hop answering** | Decomposes a question into subquestions, retrieves each hop, and assembles an evidence chain. |
| **Answer-model flexibility** | Uses an OpenAI-compatible answer endpoint; tested with DeepSeek, gpt-4o-mini, and a local Qwen2.5-Coder 7B. |

## How it works

```mermaid
flowchart LR
    A[Conversation or long document] --> B[Extractor]
    B --> C[(facts · cards · metrics · identities)]
    C --> D[Supersession + fold]
    D --> E[BM25 · optional vector + RRF]
    E --> F{Question type}
    F -->|Single-hop| G[Evidence]
    F -->|Multi-hop| H[Self-Ask iteration]
    H --> G
    G --> I[Answer model]
```

1. **Extract** — An LLM converts source text into four tables: `facts` for assertions, `cards` for events, `metrics` for measurements, and `identities` for entities. Deterministic gates validate the result and its source quotations.
2. **Resolve** — Records for the same subject form a supersession chain, so the store keeps every value (and the version that superseded it). Folding removes only **verbatim duplicates** and keeps the newest copy of each duplicate; it never deletes a row by version or timestamp. Deciding *which* value is current is left to retrieval and answering — see [folding](#folding-p2).
3. **Retrieve** — BM25 over the verbatim text (CJK bigram + ASCII tokens) is the default. An optional multi-field BM25 + vector + RRF mode fuses subject/body scores; its embeddings are built once and cached (≈**1,340×** retrieval speedup in the measured cache test).
4. **Answer** — Retrieved evidence is passed to an LLM. Optional Self-Ask-style iteration retrieves and composes evidence one hop at a time.

For implementation details and terminology, see [ARCHITECTURE.md](ARCHITECTURE.md).

**Model configuration.** Extraction uses DeepSeek-flash; reranking uses DeepSeek at temperature 0 with thinking disabled; answering disables thinking for DeepSeek models (gpt-4o-mini runs use temperature 0.7, which has no thinking toggle). The current extractor disables DeepSeek-flash thinking (it otherwise consumes `max_tokens` with its default thinking stream); extraction-thinking ablation is reported in Ablations.

## Benchmark results

> **Two arms, two names — please read before quoting anything.** `Pre-extraction` means the four-table store plus folding; that is the pipeline this repository ships, and it is what every 262k number below measures. The lean arm (formerly called "zero-extraction") is **not** "no four tables": its rows are still the extractor's **verbatim assertion sentences** — what it drops is the structured fields (keys, relations, `invalidated_at`) and the folding, **not the extractor itself**. Only the LoCoMo comparison below has an arm with genuinely no extraction step, because there the corpus is raw dialogue turns. The lean arm's 262k numbers (77 single-hop / 33 multi-hop) live in the benchmark lab, not in this repository, since this repository ships only the structured pipeline.

The metric is **substring exact match** on **MemoryAgentBench · Conflict_Resolution**. One configuration is reported as current: four-table extraction, **P2 folding** (verbatim duplicates only — versions stay in the store), **BM25-only retrieval**, and the benchmark's **query template** injected at answer time. Rows labelled `v0.1.x` were measured under the previous release's configuration (keep-latest folding, hybrid BM25 + vector + RRF, no query template) and are **not** comparable to the current rows — they are kept because the ablation and cross-model conclusions were drawn from them.

**Prebuilt stores are shipped in [`stores/`](stores/)** — load them and run retrieval + answering directly, without re-running the expensive extraction stage. The stores' facts are extracted from the MemoryAgentBench dataset (MIT License, © 2026 Yuanzhe Hu); see [`stores/README.md`](stores/README.md) for provenance and extraction/retrieval timing.

### 262k context

| Task | WhaleYing (v0.2.0) | Config | Answer model and runs | Reported comparison |
|---|---:|---|---|---|
| Single-hop | **91%** (91/100) | P2 fold · BM25-only · query template | deepseek-chat · n = 100 | GPT-4o 60 · BM25 56 · gpt-4o-mini 45 |
| Multi-hop | **48%** (48/100) | P2 fold · BM25-only · query template | deepseek-chat · n = 100 | BM25 3 · HippoRAG-v2 5 · Mem0 2 · MemGPT 3 · CAR with gpt-4o 41 |

Both rows are single runs over the same 100-question sets (`tmp/单跳262k-deepseek-模板.py`, `tmp/多跳-模板-deepseek.py`), temperature 0.7 and `max_tokens` 100. **The query template is a hard prerequisite**: dropping it takes multi-hop to 24/100 with 52% abstention. The exact configuration (retrieval switches, template, folding) is written down in [`评测配置与数字-20261207.md`](https://github.com/jing-ying-dev/whale-ying-benchmark-lab/blob/main/docs/评测配置与数字-20261207.md); do not quote these numbers without stating that configuration.

### Memory system vs. direct full-context reading

| Task at 262k | Direct full context | With WhaleYing (v0.2.0) | Gain |
|---|---:|---:|---:|
| Single-hop | 64% — DeepSeek | **91% — deepseek-chat** | **+27pp** |
| Multi-hop | 5.3% — DeepSeek | **48% — deepseek-chat** | **+43pp** |

Direct full-context numbers come from the earlier answer-model setup (DeepSeek, thinking disabled). With n = 100 the gains carry roughly ±2pp of sampling noise.

At 6k context (`v0.1.x` configuration), WhaleYing scored **98% single-hop** and **66% multi-hop substring match** (65% exact), both with DeepSeek and thinking disabled.

The v0.1.x single-hop result sat in a 92–93% band across gpt-4o-mini, DeepSeek and a local Qwen2.5-Coder 7B, and multi-hop was answer-model dependent (DeepSeek 48.3% vs gpt-4o-mini 25.3%). Under v0.2.0, with the benchmark query template injected, the same deepseek-chat configuration reaches 91% / 48%; without the template multi-hop collapses to 24%. **The answer model is no longer the dominant variable — the query template is.** Answer-model temperature was 0.7 for the MemoryAgentBench runs.

### Ablations

The headline gains decompose into a few measured effects:

| Change | Config | Effect (substring exact match) |
|---|---|---|
| **Query template on/off (262k multi-hop)** | v0.2.0 | **48% → 24%** without the template (52% abstention) — the template is a hard prerequisite |
| Memory system on/off (262k) | v0.2.0 | Single-hop 64% → 91% (+27pp); multi-hop 5.3% → 48% (+43pp) |
| Self-Ask iteration on/off (mh_6k) | v0.1.x | 27% → 66% (+39pp) |
| Answer model (single-hop 262k) | v0.1.x | gpt-4o-mini 93.2% ≈ DeepSeek 93.0% ≈ Qwen2.5-Coder 7B 92.0% |
| Answer model (multi-hop 262k) | v0.1.x | DeepSeek 48.3% vs gpt-4o-mini 25.3% (model-dependent) |
| Folding on/off (LoCoMo) | v0.1.x | 38.6% (no folding) vs 36.3% (folding) — superseded by the v0.2.0 re-run below |

Thinking mode was ablated on DeepSeek 262k single-hop under the `v0.1.x` configuration. With reranking and answering thinking disabled, disabling extraction thinking as well measured 90.0% on the first run and 92% on a re-test, versus 93.0% with extraction thinking on — a −1~3pp swing inside the temperature-0.7 single-run noise band.

The `v0.1.x` single-hop 93.2% was the mean of five runs (93/93/93/94/93). One additional run (86%) was excluded because a mobile-hotspot connection dropped during store extraction and left the memory store incomplete; that run's raw output is still shipped in [`results/singlehop-262k/`](results/singlehop-262k/) for inspection.

Single-hop baselines come from [MemoryAgentBench (arXiv:2507.05257)](https://arxiv.org/abs/2507.05257). Multi-hop baselines and CAR come from [CAR (arXiv:2606.01435)](https://arxiv.org/abs/2606.01435). Raw multi-hop and single-hop run outputs are included in [`results/`](results/) (see [`results/README.md`](results/README.md) for the verified numbers and provenance).

<details open>
<summary><strong>LoCoMo results and what they show</strong></summary>

LoCoMo uses the official F1 string-match metric and official QA prompt, with DeepSeek at temperature 0 and thinking disabled.

> **`v0.2.0` numbers, measured 2026-12-08 (n = 1,986, same questions on both sides).** Configuration: P2 fold (verbatim duplicates only), **BM25-only** retrieval, `deepseek-chat`, retrieval cut-off 10. Both columns are end-to-end pipelines measured under that single configuration; they differ only in what is stored (raw turns vs. the 4-table store). This is a whole-system calibration change, not a fold-only ablation — the fold, the retriever, the answer model and the cut-off all moved together, so the difference between the columns should not be attributed to folding alone. The `v0.1.x` figures in the ablation table above (38.6% / 36.3%) come from an earlier pipeline and are not directly comparable.

| LoCoMo task | n | Raw turns (no extraction step) | Pre-extraction (4-table + P2 fold) |
|---|---:|---:|---:|
| Multi-hop | 282 | 26.2% | 26.2% |
| Temporal | 321 | 17.9% | **23.6%** |
| Open-domain | 96 | 24.5% | 24.9% |
| Single-hop | 841 | **50.3%** | 49.2% |
| Adversarial / abstention | 446 | 83.4% | **86.8%** |
| **Overall F1** | **1,986** | 47.8% | **49.1%** |

On the conservative LLM judge (v2, ours) the same two pipelines score **67.3%** (raw turns) and **65.8%** (pre-extraction): the two metrics disagree in sign, and both gaps are within sampling noise at this sample size. On **judge v1** — the prompt published in DeferMem, appendix B.4.3, `gpt-4o-mini` at temperature 0, i.e. the instrument other LoCoMo reports use — they score **87.5%** and **87.1%**. The two rubrics differ by about 20 pp on identical answers, so a LoCoMo number is meaningless unless the judge is named; both judge scripts and their exact settings are published in the benchmark lab (`docs/judge-config-locomo.md`). On conversational memory the structured pipeline is therefore **not measurably better**, while on the memory-agent benchmark it is (+14pp single-hop, +15pp multi-hop).

Temporal questions remain the weakest category under both pipelines (17.9–23.6%), and they are the one category where pre-extraction is clearly ahead (+5.7pp). Note that the earlier explanation for the temporal gap — that keep-latest folding discards superseded values — no longer applies: the current fold (P2) keeps every row and only marks conflicts. Temporal normalisation and time-aware retrieval are therefore the direct development targets, not historical-state retention.

Only the reported LoCoMo scores are cited here; the LoCoMo data is CC BY-NC 4.0 (non-commercial), so its data files are not redistributed in this repository.

</details>

## Quick start

### 1. Install

```bash
git clone https://github.com/jing-ying-dev/whale-ying-memory.git
cd whale-ying-memory
python -m pip install -r requirements.txt
```

Python 3.10+ is required. Extraction can use the DeepSeek API or a local Ollama-compatible endpoint.

To install the `whaleying` CLI (optional), use an editable install so the CLI can locate the extractor and memory modules from the source tree:

```bash
python -m pip install -e .
whaleying --help
```

Note: an editable install is supported; a non-editable wheel build would need the `memory/` and `extractor/` directories packaged as well, which is not done yet.

### 2. Configure an extraction model

DeepSeek:

```bash
export DEEPSEEK_API_KEY="your-api-key"
```

PowerShell:

```powershell
$env:DEEPSEEK_API_KEY = "your-api-key"
```

Or use Ollama through its OpenAI-compatible endpoint:

```bash
export DEEPSEEK_API_PROVIDER=ollama
export DEEPSEEK_MODEL=qwen2.5-coder:7b
```

### 3. Extract structured memory

```bash
python extractor/extract.py \
  --chunk examples/sample_chunk.json \
  --out output/entities.json \
  --log-dir output
```

The output contains the four structured tables. The build log records validation, coverage, source-grounding, retry, and density information.

### 4. Run the standalone CLI (no benchmark needed)

The repository can build a memory store and answer questions on its own, without MemoryAgentBench:

```bash
# Build a store from one or more documents (extraction + supersession/folding)
python examples/build_store.py --doc document.txt --out memory.json

# Ask a question (P2 fold → BM25 retrieval → answer)
python examples/answer.py --store memory.json --question "What is the current value of X?"

# Multi-hop question (Self-Ask iteration)
python examples/answer.py --store memory.json --question "..." --iterative
```

- Extraction and reranking read `DEEPSEEK_API_KEY` (see step 2); answering reads the standard OpenAI environment variables `OPENAI_API_KEY` / `OPENAI_BASE_URL` / `OPENAI_MODEL` (default `gpt-4o-mini`).
- Large documents can be split for parallel extraction with `--chunk-chars 4000`.
- The same entry points are available as `python -m whaleying.standalone` (subcommands `ingest` / `ask`).

### 5. Use the MemoryAgentBench adapter

[`memory/whale_ying.py`](memory/whale_ying.py) exposes the benchmark integration hooks:

- `initialize_our_agent(...)`
- `handle_our_agent(...)`
- `WHALE_YING_ITERATIVE=1` to enable multi-hop iteration
- `WHALE_YING_STORE_SAVE` / `WHALE_YING_STORE_LOAD` to separate extraction and evaluation stages

The answer model is supplied by the host agent/benchmark through an OpenAI-compatible interface.

## Repository structure

```text
.
├── extractor/
│   ├── extract.py          # Four-table extraction and deterministic gates
│   ├── deepseek_api.py     # DeepSeek / Ollama-compatible LLM adapter
│   ├── schema.json         # Structured memory schema
│   └── extract_rules.json  # Field production and validation rules
├── memory/
│   └── whale_ying.py       # Folding, retrieval, reranking, and multi-hop adapter
├── whaleying/
│   └── standalone.py       # Standalone CLI (ingest / ask), no benchmark dependency
├── assets/                 # README demo and social-preview artwork
├── results/                # Raw benchmark run outputs (multi-hop + single-hop)
├── docs/
│   ├── project-story.md
│   ├── development-cost.md
│   └── reproduction.md
├── examples/
│   ├── build_store.py      # Document → memory store
│   ├── answer.py           # Question → retrieval → answer
│   └── sample_chunk.json
├── ARCHITECTURE.md
└── LICENSE
```

## Development direction

- **Historical-state retrieval** — preserve and query superseded values when the question asks about the past.
- **Stronger temporal normalization** — improve relative-time extraction and cross-event timelines.
- **Local-first memory** — keep extraction and retrieval deployable with local models for high-privacy environments.
- **One memory server, many lightweight agents** — centralize expensive extraction while keeping retrieval clients inexpensive.
- **Packaged agent API and reproducible evaluation** — make integration and independent benchmark reproduction easier.

## Built from scratch on a laptop

WhaleYing Memory was started by a 21-year-old third-year Traditional Chinese Medicine student with no formal computer science or AI background. Development began with API experiments on 14 October 2026 and shifted to agent long-term memory on 22 October. The current benchmark results were reached on 18–19 November.

The system was developed and evaluated on a Windows 11 laptop with an Intel i5-13420H, 16 GB RAM, and no discrete GPU. The goal of open-sourcing it is to turn the work already invested into the compute, collaboration, and feedback needed for the next stage.

Read the longer [project story](docs/project-story.md) and the recorded [development cost](docs/development-cost.md).

## Contributors

See [CONTRIBUTORS.md](CONTRIBUTORS.md) — including the **AI collaborator** (DeepSeek). GitHub's contributor sidebar only counts commit authors, so AI collaboration is recorded there instead.

## License

[Apache-2.0](LICENSE)
