# MemoryAgentBench result archive

These 15 historical runs cover the 262k single-hop and multi-hop tasks in
**Conflict_Resolution**. Each run answers 100 questions about one long document
(`max_test_samples: 1`). Runs repeat the same questions within a task. The
1,500 answer records cover 200 task-specific question IDs.

From the repository root, check the saved answers using only Python 3.10+.

```bash
python scripts/summarize_results.py
```

## Substring exact match (SubEM)

Every run score below is the number of hits out of 100 in run-number order.
The last column is the arithmetic mean of the run percentages.

| Task | Filename group | Recorded answer model and mode | Hits by run | Mean |
|---|---|---|---|---:|
| [Single-hop](singlehop-262k/) | `gpt_v3` | gpt-4o-mini, retrieval | 93 / 86 / 93 / 93 / 94 / 93 | **92.0%** |
| [Multi-hop](multihop-262k/) | `deepseek` | deepseek-flash, retrieval | 48 / 48 / 49 | **48.3%** |
| Multi-hop | `gpt` | gpt-4o-mini, retrieval | 26 / 25 / 25 | **25.3%** |
| Multi-hop | `direct` | deepseek-flash, direct long context | 5 / 5 / 6 | **5.3%** |

### Why the older single-hop figure is 93.2%

All six saved runs give 552 hits in 600 answers, or **92.0%**. The
[earlier report](https://github.com/jing-ying-dev/whale-ying-memory/blob/26f3ab49b32aaed27af8be80a0a6c9c79629a5c6/results/README.md)
excluded [r2](singlehop-262k/factconsolidation_sh_262k_unknown_in300000_size10_shots0_max_samples1_results_gpt_v3_r2.json)
and attributed its 86 hits to an extraction interruption on a mobile hotspot.
The five retained runs (r1, r3, r4, r5, r6) give 466 hits in 500 answers, or
**93.2%**. The answer files cannot verify the reported interruption or store
completeness. The checker always reports the full set and the historical subset.

## How to interpret the records

- `agent_config` and `dataset_config` contain the recorded settings. The model
  identifiers above are historical labels.
- `data` contains each rendered query, reference (`answer`), prediction
  (`output`, `parsed_output`) and metric flags. The [single-hop question
  list](questions-singlehop-262k.md) is also available for inspection.
- `metrics` stores the per-item flags and `averaged_metrics` stores the run
  summary. The [offline checker](../docs/reproduction.md) independently scores
  the saved answer text and compares both levels. It does not run inference.
- The direct and retrieval agents differ in prompt format and configuration.
  Their means alone cannot isolate an effect of retrieval. The separate
  [Benchmark Lab](https://github.com/jing-ying-dev/whale-ying-benchmark-lab/tree/4fa3d6dc6f5efc23582ca0864d73603745825a2b)
  archive uses a different final-answer metric. Keep those scores separate.

## Provenance and license

The question text (`query`) and gold labels (`answer`) come from the
[MemoryAgentBench](https://github.com/yyhugo/MemoryAgentBench) dataset
(Conflict_Resolution), released under the MIT License
(Copyright (c) 2026 Yuanzhe Hu). The model outputs and retrieval configuration
were produced by this project.
