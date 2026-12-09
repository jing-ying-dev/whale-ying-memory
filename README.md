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

> **Default vs reported configuration — read this first.** The released plugin (`v0.9`, release `v0.2.0`) **defaults to pre-extraction OFF**: ingestion stores verbatim text only, retrieval is plain BM25 over that text, and extraction has to be switched on explicitly with a decision record (`plugin/README.md`, D1/C3). The numbers below are measured with **extraction ON**, because that is the configuration the 262k benchmark favours — and the extraction-off arm is reported beside it, so the cost of the default is visible rather than hidden. *The default is a product decision; the tables show what the switch buys and costs.*

> **Two arms, two names.** `Pre-extraction` = four-table store + P2 folding. `Raw retrieval` (formerly called "zero-extraction") is **not** "no four tables": on 262k its rows are still the extractor's **verbatim assertion sentences** — it drops the structured fields (keys, relations, `invalidated_at`) and the folding, **not the extractor**. Only the LoCoMo arm has genuinely no extraction step, because there the corpus is raw dialogue turns.

The metric is **substring exact match** on **MemoryAgentBench · Conflict_Resolution**. Rows labelled `v0.1.x` were measured under the previous release's configuration (keep-latest folding, hybrid BM25 + vector + RRF, no query template) and are **not** comparable to the current rows — they are kept because the ablation and cross-model conclusions were drawn from them.

**Why the v0.2.0 row is *lower* than the `v0.1.x` row (91% vs 93.2%) — a deliberate trade, not a regression.** v0.2.0 swaps keep-latest folding for verbatim-dedup folding and drops the hybrid BM25 + vector + RRF retriever for BM25-only, which costs ~2 pp on single-hop; what it buys is a much smaller pipeline plus a *documented* multi-hop gain from injecting the benchmark's query template (48% vs 24% without it). If you compare the two rows, compare them as two points on a cost/accuracy curve — and note that the v0.1.x single-hop figure is the mean of five runs (93/93/93/94/93), while the v0.2.0 rows are single runs.

### 262k context

| Task | Pre-extraction (v0.2.0) | Raw retrieval (v0.2.0) | Answer model · n | Reported comparison |
|---|---:|---:|---|---|
| Single-hop | **91%** (91/100) | 77% (77/100) | deepseek-chat · 100 | GPT-4o 60 · BM25 56 · gpt-4o-mini 45 |
| Multi-hop | **48%** (48/100) | 33% (33/100) | deepseek-chat · 100 | BM25 3 · HippoRAG-v2 5 · Mem0 2 · MemGPT 3 · CAR with gpt-4o 41 |

Both arms are single runs over the same 100-question sets, temperature 0.7, `max_tokens` 100, with the benchmark **query template** injected. **The template is a hard prerequisite for either arm**: dropping it takes multi-hop to 24/100 (extraction on) or 20/100 (raw), both with ~52% abstention. The answer model matters less than that — under the `v0.1.x` calibration gpt-4o-mini reached 91% single-hop and 51/50/54% multi-hop across three runs, against 91% / 48% for deepseek-chat under v0.2.0. The exact switch list (retrieval, template, folding, cut-off) is written down in [`评测配置与数字-20261207.md`](https://github.com/jing-ying-dev/whale-ying-benchmark-lab/blob/main/docs/评测配置与数字-20261207.md); do not quote these numbers without stating that configuration.

### Memory system vs. direct full-context reading

| Task at 262k | Direct full context | With WhaleYing (v0.2.0) | Gain |
|---|---:|---:|---:|
| Single-hop | 64% — DeepSeek | **91% — deepseek-chat** | **+27pp** |
| Multi-hop | 5.3% — DeepSeek | **48% — deepseek-chat** | **+43pp** |

Direct full-context numbers come from the earlier answer-model setup (DeepSeek, thinking disabled). At n = 100 the binomial standard error is about ±3 pp, and these are **single runs at temperature 0.7** — cross-run variance is not reported here, so treat the gains as directional rather than exact.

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

LoCoMo uses the official F1 string-match metric and the official QA prompt. Every row below is an end-to-end run over the same **1,986 questions**; only the answer model and what is stored change.

| Answer model | Arm | token-F1 | judge v1 (DeferMem B.4.3) | judge v2 (ours) |
|---|---|---:|---:|---:|
| **gpt-4o-mini** (LoCoMo's official answer model) | Raw turns (no extraction) | 0.4433 | **0.8998** | **0.6360** |
| **gpt-4o-mini** (LoCoMo's official answer model) | Pre-extraction (4-table + P2 fold) | 0.4424 | 0.8787 | 0.6098 |
| deepseek-chat | Raw turns | 0.4781 | 0.8751 | 0.6732 |
| deepseek-chat | Pre-extraction | **0.4906** | 0.8711 | 0.6576 |
| `v0.1.x` (gpt-4o-mini, old calibration) | No folding | 0.4544 | 0.8922 | 0.6546 |
| `v0.1.x` (gpt-4o-mini, old calibration) | Full config | 0.4519 | 0.8927 | 0.6234 |

Per-category token-F1, deepseek-chat (pre / raw): multi-hop 26.2 / 26.2, temporal 23.6 / 17.9, open-domain 24.9 / 24.5, single-hop 49.2 / 50.3, adversarial 86.8 / 83.4. With gpt-4o-mini the same categories read 21.7 / 21.7, 5.1 / 9.5, 12.9 / 13.4, 44.5 / 46.2, 93.1 / 86.8 — the answer model moves category scores by far more than the storage arm does.

**Read the table with the judge named.** The two rubrics differ by ~20 points on *identical* answers, which is larger than any architecture difference here, so a LoCoMo number without its judge is meaningless. Both judges are published with their exact prompts and a one-command reproduction in the benchmark lab (`docs/judge-config-locomo.md`); judge v1 is the external anchor (the prompt published in DeferMem, appendix B.4.3), judge v2 is our stricter reading (same task, tighter time clause, plus a mechanical rule forcing WRONG when a non-empty gold is answered with a bare abstention).

**What the numbers say.** Under LoCoMo's official answer model (gpt-4o-mini) the raw-retrieval arm is ahead on all three metrics (+0.001 F1, +2.1 pp judge v1, +2.6 pp judge v2); under deepseek-chat pre-extraction wins token-F1 by 1.3 pp but trails both judges. In neither pairing is the gap outside sampling noise at n = 1,986. On conversational memory, therefore, the structured pipeline is **not measurably better** — while on the 262k fact benchmark it is (+14 pp single-hop, +15 pp multi-hop). The earlier, fold-based explanation for the temporal gap no longer applies (P2 keeps every row and only marks conflicts), so temporal remains the weak category for *both* arms: normalisation and time-aware retrieval are the direct targets, not historical-state retention.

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
