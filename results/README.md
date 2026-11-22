# Results

Raw benchmark run outputs backing the README numbers. Every score below is
**substring exact match** on **MemoryAgentBench · Conflict_Resolution**.

## Directory layout

```
results/
├── multihop-262k/        # 3 runs × {deepseek, gpt-4o-mini, direct full-context}
├── singlehop-262k/       # 6 runs (gpt-4o-mini answer model; one excluded, see below)
├── questions-singlehop-262k.md  # the 100 questions + gold answers (clean, for human verification)
└── README.md
```

## Verified numbers

### Multi-hop 262k (`multihop-262k/`)

| Answer model | Substring exact match (per run) | Mean |
|---|---|---|
| DeepSeek | 48 / 48 / 49 | **48.3%** |
| gpt-4o-mini | 26 / 25 / 25 | **25.3%** |
| Direct full context | 5 / 5 / 6 | **5.3%** |

### Single-hop 262k (`singlehop-262k/`)

Six runs with the gpt-4o-mini answer model: 93 / 86 / 93 / 93 / 94 / 93.
The **93.2% mean** is over the five valid runs (93 / 93 / 93 / 94 / 93;
exact match mean 91.0%).

The 86% run (`gpt_v3_r2.json`) is **included here for inspection** but excluded
from the mean: a mobile-hotspot connection dropped during store extraction and
left the memory store incomplete. Re-extraction over a stable connection
returned the 93–94% band (see the README for the full note).

## How to read a result file

Each JSON contains:

- `agent_config` / `dataset_config` — model, temperature, dataset, and context limits.
- `data` — one entry per question (`query`, `answer` = gold label, `parsed_output`
  = model answer, plus `substring_exact_match` / `exact_match` / `f1` per entry).
- `averaged_metrics` — the per-run aggregate.

`max_test_samples: 1` means **one long document containing 100 question-answer
pairs** (the 262k-context sample), not one question. The `data` array therefore has
100 entries per file.

## Provenance and license

The question text (`query`) and gold labels (`answer`) come from the
[MemoryAgentBench](https://github.com/yyhugo/MemoryAgentBench) dataset
(Conflict_Resolution), which is released under the MIT License
(Copyright (c) 2026 Yuanzhe Hu). The model outputs (`parsed_output`) and the
extraction/retrieval configuration are our own.
