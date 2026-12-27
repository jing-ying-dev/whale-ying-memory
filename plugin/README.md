# WhaleYing retrieval plugin

[简体中文](README.zh-CN.md) · [Repository guide](../README.md)

Search prepared rows with BM25 and check each quotation against its source. The plugin uses only the Python 3.10+ standard library. It runs in memory. No API key, model or package installation is required.

## Try it from a checkout

Start in the repository root. Stay in `plugin/` for the rest of this guide. The module name is `whale_memory`. The separate `whaleying` command has a different workflow and can call models.

```sh
cd plugin
python -X utf8 -m whale_memory ingest tests/fixtures/store_sample.json
python -X utf8 -m whale_memory search tests/fixtures/store_sample.json "Dianetics author" --k 2
python -X utf8 -m whale_memory gate
```

The fixture contains 300 rows with character offsets but no source chunks. Expect 300 warnings and zero hard failures. The two search hits show chunk IDs and the label `不可引用` (unverified). Running `gate` with no record reports `关闭（默认）` (off) and exits 0. Help is in English. Status messages retain their original Chinese labels.

For a plain UTF-8 text file, try [the line-based example](../examples/offline_retrieval.py) from the repository root. It explicitly opts into raw rows and disables folding.

## Check a quote

Save the following JSON array as `rows.json` in `plugin/`. A JSON object with a `rows` array also works.

```json
[{"table": "facts", "source_chunk_id": "note", "抽取位置": 5, "quote": {"原文": "Meet in Room 4."}}]
```

Save the corresponding original text as `chunks.json`. Both files use UTF-8.

```json
{"note": "Memo\nMeet in Room 4."}
```

```sh
python -X utf8 -m whale_memory search rows.json "Room" --source-texts chunks.json
python -X utf8 -m whale_memory quotable rows.json --source-texts chunks.json
```

The preview reads `Meet in Room 4.` and the report shows 1/1 verified. Change the room number only in the source. The search now returns a hint, and `quotable` exits 1. Omit the source file and `quotable` exits 2.

`抽取位置` is the zero-based character offset in the decoded chunk. A nonempty quote must equal the slice starting there, including whitespace. A chunk ID alone can locate a source but cannot verify a quote. The CLI strips outer whitespace from the preview and shows at most 80 characters. For the exact text use `Hit.quote` only when `Hit.quotable` is true. A hit's internal row can contain unverified text.

## Command semantics

| Command | Behavior | Exit status for valid inputs |
| --- | --- | --- |
| `ingest` | Inspect prepared rows and show the folded count. It neither extracts facts from prose nor saves a store. | 0 with warnings only or a clean report, 1 for a hard failure |
| `search` | Rank the folded view. The CLI returns up to 5 hits by default. Python's `MemoryStore.search` defaults to 10. | 0 if rows are returned, even at zero score, 1 if empty |
| `quotable` | Report source coverage and replay consistency on the folded view. | 0 at or above 80% consistency, 1 below, 2 if no rows can be checked |
| `gate` | Evaluate an optional extraction decision. It never runs extraction. | 0 both for missing record (off) and approval (on), 2 for a rejected record handled as `DecisionError` |

Argument errors can also return 2. File and JSON parsing errors can fail before these checks. Use `decision.gate(...).allowed` in Python for an authorization decision. The CLI exit code alone cannot express it.

**Coverage** divides rows with character spans and available chunks by all folded rows. **Replay consistency** divides exact matches by those checkable rows. An extractor can derive offsets by looking up the quote in the same text. Even 100% consistency cannot establish extraction accuracy, correct entity identity or current truth.

## Retrieval choices

- **Tables and folding.** Defaults select `facts`, `metrics`, `cards` and `identities`. [Folding](whale_memory/fold.py) excludes deletion markers and affected cards. It groups by table and the first available value among row text, verbatim and payload text. The highest version wins per signature, with later input winning ties. Different sources and quotes can share a signature. Distinct signatures sharing a fact or metric key are flagged as conflicts. An `invalidated_at` value alone does not remove a row. This preserves competing versions for review.
- **Card deletions.** A `deleted` marker matches individual [content fields](../ARCHITECTURE.md#record-views). A marker for `table` hides a card about a table but ignores the field name and table label. Source rows are preserved.
- **Ranking.** The [bundled BM25](whale_memory/bm25.py) uses ASCII tokens and Chinese character bigrams, with `k1=1.5` and `b=0.75`. It searches verbatim text when present, falling back to row text. The optional `--multi-field` mode scores subject and body with weights 3 and 1. Lexical overlap alone cannot resolve paraphrases or decide which conflicting fact to trust.
- **Decision record.** The [gate](whale_memory/decision.py) checks the configuration fingerprint, a statistics file and its SHA-256, matching corpus and counts, and an optional UTC review date. A ratio of at least 0.30 or a truthy `temporal_updates` value in the statistics is required. Missing or matching approver names are flagged as `self_approved`. A supplied decision path must point to a readable JSON file.

## Offline checks and history

```sh
python -X utf8 tests/test_core.py
python -X utf8 tests/test_cli_contract.py
python -X utf8 check_spec.py
```

The [original plugin notes](https://github.com/jing-ying-dev/whale-ying-memory/blob/26f3ab49b32aaed27af8be80a0a6c9c79629a5c6/plugin/README.md) preserve earlier design decisions and measurements. Treat those as historical records. In particular, a repeated content signature need not have an identical quote. The [Lab boundary specification](https://github.com/jing-ying-dev/whale-ying-benchmark-lab/blob/4fa3d6dc6f5efc23582ca0864d73603745825a2b/docs/plugin-boundary-spec-20261205.md) describes the wider system.
