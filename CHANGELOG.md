# Changelog

## Unreleased

- Fixed [#3](https://github.com/jing-ying-dev/whale-ying-memory/issues/3).
  The plugin and standalone adapter now match deletion markers only against
  [card content](ARCHITECTURE.md#record-views). A marker such as `table` no
  longer hides unrelated cards. The adapter adopts the plugin's boundaries,
  so `book` no longer matches `books` and one-character CJK markers no longer
  filter cards.

## 0.3.0

- Added a [local retrieval example](examples/offline_retrieval.py), English and
  Chinese guides, and plugin CLI checks. The plugin retains its existing JSON
  fields, machine-readable values and exit codes.
- Added [offline scoring](docs/reproduction.md) for all 15 stored runs. The main
  single-hop mean now includes the second run. The earlier subset is labeled.
- Fixed stale indexes when a caller changes searchable fields, reorders records
  or switches to an equal-length store. Each cache check compares the ordered
  searchable fields. This adds a linear pass over the rows.
- Removed unused private candidate helpers (`_format_pool`, `_extract_candidates`,
  `_freshness_pick`), their prompt and unused cache slots. The active listwise
  reranker, schema, model defaults and folding policies remain in place.
- Corrected the archived v0.2.0 citation using its [Zenodo record](https://zenodo.org/records/24900535).
  The Python distribution advances to 0.3.0. The retrieval plugin retains
  its independent v0.1.0 API version.
- Bundled the retrieval adapter, extractor and runtime JSON files with the CLI
  wheel. The checkout reads `.env` before selecting the answer model.
- The CLI now exits 1 on zero extracted rows, an empty store or a blank
  answer. A zero-row extraction no longer overwrites a previous store.

## Historical references

The original [adapter](https://github.com/jing-ying-dev/whale-ying-memory/blob/26f3ab49b32aaed27af8be80a0a6c9c79629a5c6/memory/whale_ying.py),
[project overview](https://github.com/jing-ying-dev/whale-ying-memory/blob/26f3ab49b32aaed27af8be80a0a6c9c79629a5c6/README.md) and [results notes](https://github.com/jing-ying-dev/whale-ying-memory/blob/26f3ab49b32aaed27af8be80a0a6c9c79629a5c6/results/README.md)
remain available at the reviewed revision. This update leaves the archived
answers, stores and source attribution intact.
