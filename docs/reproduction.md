# Checking archived results

Start at the repository root with Python 3.10 or later. The first command verifies the
saved answers. The second prints the same summary as JSON. Neither command imports
the model adapters, downloads data or requires API credentials.

```bash
python scripts/summarize_results.py
python scripts/summarize_results.py --json
```

For example, the first two score lines should be

```text
single-hop gpt_v3: 93 / 86 / 93 / 93 / 94 / 93 -> 92.0%
  Historical subset without r2: 93.2%
```

See the [result index](../results/README.md) for all runs, the exclusion note and
the dataset attribution. Use `--results-dir PATH` to check a copy of the same archive
layout. The script reads only the 15 named runs. A missing run, inconsistent
reference answer or mismatched score stops the check with a nonzero exit code.

## What this verifies

The [checker](../scripts/summarize_results.py) recomputes substring exact match
(SubEM) for each of the 1,500 archived answer records. It checks `output` and
`parsed_output` separately. Each must match the stored flag in `data` and the
corresponding entry in `metrics.substring_exact_match`. The run percentage
must agree with `averaged_metrics.substring_exact_match`.

For this archive each item has a single reference answer. The checker lowercases
the text, removes ASCII punctuation, removes the English articles *a*, *an* and
*the* as whole words, and collapses whitespace. A hit means the normalized
reference occurs as a substring of the normalized prediction. Both saved fields
give the same hit for every item. That agreement cannot identify the original
parser or evaluator revision.

Each run has IDs 0 through 99 in order. The checker compares the task, answer
model, agent name, question IDs and reference answers. It also compares question
text across runs with the same prompt format. The direct reader uses a different
prompt wrapper. The script checks consistency inside this snapshot, without
re-fetching source labels or authenticating the generation environment.

Run the checker tests independently with

```bash
python tests/test_summarize_results.py
```

## Running a new experiment

The [MemoryAgentBench](https://github.com/yyhugo/MemoryAgentBench) runs used the
[Conflict_Resolution dataset](https://huggingface.co/datasets/ai-hyz/MemoryAgentBench).
Their output JSON records the following settings.

| Setting | Recorded value |
|---|---|
| Subset | `factconsolidation_sh_262k` or `factconsolidation_mh_262k` |
| Chunk size / maximum context length | 4,096 / 300,000 |
| Seed / shots / maximum test samples | 42 / 0 / 1 |
| Temperature | 0.7 |
| Retrieval count | 10 for the retrieval agent, absent for the direct reader |

The exact upstream checkout, local agent YAML files, runtime prompts and
per-run store hashes are unpinned. The [original instructions](https://github.com/jing-ying-dev/whale-ying-memory/blob/26f3ab49b32aaed27af8be80a0a6c9c79629a5c6/docs/reproduction.md)
refer to `our_system_gpt.yaml` and `our_system_deepseek.yaml`. Neither file
ships here. Treat those commands as historical context. The table alone does
not establish configuration parity with published baselines.

For a new benchmark integration, pin the framework and dataset versions, then
wire `initialize_our_agent` and `handle_our_agent` from the
[adapter](../memory/whale_ying.py) into the benchmark agent. Preserve the
adjacent [extractor](../extractor/) and its schema and rule files. Record the
actual prompt, retrieval settings, store digest, model ID, output limit and
per-question responses alongside the new result.

The following settings apply to the benchmark adapter. For the standalone CLI
and the offline example, follow the [project guide](../README.md).

- `WHALE_YING_STORE_SAVE` saves unfolded rows and exits before answering.
- `WHALE_YING_STORE_LOAD` loads a prepared store. Set only one of these paths
  per process. Loading rows skips extraction but other model calls can still run.
- `WHALE_YING_ITERATIVE=1` selects iterative answering when rows are available.

Extraction, reranking and answering can incur API charges. Vector retrieval can
download model weights. The [DeepSeek client](../extractor/deepseek_api.py) reads
provider settings from the environment. The benchmark agent supplies the answer
client. Keep credentials out of configs committed to Git.

The separate [LoCoMo](https://github.com/snap-research/LoCoMo) evaluation is
outside the archived check. Its data is subject to CC BY-NC 4.0 and is not
redistributed here.
