# How retrieval works

A caller supplies a question and chooses which records to search. The output can be a
source locator, a verified excerpt or a model-generated answer. The caller controls
when retrieval runs, persistent storage, retention and session handoff.

## What the four tables add

The [extractor](extractor/) organizes documents into rows. The public field names
are part of the stored JSON format. Changing their spelling breaks old stores.

| Table | What a row describes | Subject used by the adapter | Searchable body |
|---|---|---|---|
| `facts` | Assertion | `左值指标名` | `等式` |
| `metrics` | Measurement | `指标名` | Metric name and value |
| `cards` | Event | `action` | Action and result |
| `identities` | Entity | `名称` or `完整原文写法` | Empty |

A row can help at three stages. Its fields influence ranking, its version metadata
influences which rows compete, and its rendered evidence influences what the reader
sees. Changing all three together only measures their combined effect.

### Start with text

[The offline example](examples/offline_retrieval.py) skips extraction. It takes one
nonblank line per `raw` row, searches with the [plugin](plugin/README.md) and supplies
the source text for verification. A positive score selects a candidate. Before
quoting, check that the exact source slice matches. The end offset is exclusive.
A locator alone cannot justify a quotation. Even a perfect match may describe
an outdated fact, another entity or an unreliable source.

## Record views

Keep the complete store. A query-time view can omit evidence needed for history,
so record which view was used.

| Entry point | Policy | What a reader can lose |
|---|---|---|
| [Standalone adapter](memory/whale_ying.py) | For keyed facts and metrics, discard rows with a non-null `invalidated_at`, then keep the highest `_version` per key. A tie goes to the later row. | Earlier values and any valid rows marked obsolete by mistake. |
| [Plugin with folding enabled](plugin/whale_memory/fold.py) | P2 keeps one highest-version row per table and rendered text signature. It flags surviving alternatives for keyed facts and metrics. | Different source quotations or subjects can have the same signature. |
| [Example](examples/offline_retrieval.py) | Select `raw` explicitly and disable folding. | A limited result window can still hide relevant rows. |

When folding, both paths hide `deleted` markers and filter cards before choosing
versions. They match the marker's `object` against each string separately in
`agent`, `action`, `target`, `result`, `time_raw`, `verbatim`, `text`, a plain
`quote`, or the `原文` and `归一化` values of a structured quote. Field names,
table labels, IDs and other metadata do not count. A card about a table can
still match `table`. The underlying records stay intact.

Matching ignores case. For objects made up of ASCII letters, digits, spaces
and `_ - . /`, adjacent letters, digits or those four punctuation marks block
a match. Other objects require at least two characters and use substring
matching. This changes the standalone adapter's old substring behavior.
P2 can retain invalidated records. A conflict flag does not identify the right
value for a particular date.

## Model-backed path

1. [Ingest](whaleying/standalone.py) splits the document and invokes extraction. Save
   to a fresh file. Inspect the row count and a few source locations before reuse.
   If no rows are extracted, the CLI exits 1 and leaves the output path untouched.
2. The adapter folds rows and combines BM25 scores with a 3 to 1 subject-to-body
   weight. It can also encode text with `all-MiniLM-L6-v2` and combine rankings by
   reciprocal rank fusion. If the dense path fails, it can continue with BM25.
3. A listwise model reranker selects and reorders evidence. The answer model sees
   the selected records. The optional `--iterative` path may issue further calls.
   Verify quotations separately when using these model-backed paths.

The plugin defaults to the four structured tables with folding enabled and
single-field BM25. It needs no model for local retrieval. The Lab demo has its own
pipeline and data. See the [store inventory](stores/README.md) before comparing runs.

[Back to the guide](README.md) · [中文入口](README.zh-CN.md) · [Archived architecture](https://github.com/jing-ying-dev/whale-ying-memory/blob/26f3ab49b32aaed27af8be80a0a6c9c79629a5c6/ARCHITECTURE.md)
