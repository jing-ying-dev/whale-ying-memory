# Prebuilt stores

These JSON arrays let you skip model extraction. Counts below describe the files
as stored, before any query-time folding.

| Store | Rows | Facts | Metrics | Cards | Identities | Distinct source chunk IDs |
|---|---:|---:|---:|---:|---:|---:|
| [Single-hop](our_system_store_262k.json) | 18,124 | 18,122 | 0 | 0 | 2 | 67 |
| [Multi-hop](our_system_store_mh262k.json) | 17,904 | 17,890 | 1 | 5 | 8 | 66 |

From the repository root, inspect a store without sending a request.

```sh
python -c "import json,collections,pathlib; rows=json.loads(pathlib.Path('stores/our_system_store_mh262k.json').read_bytes()); print(len(rows),collections.Counter(r['table'] for r in rows),len({r.get('source_chunk_id') for r in rows}))"
```

The Lab multi-hop demo starts from 18,121 rows. Substituting this repository's
17,904 rows changes the corpus. The archived answers do not pin every input
by hash, so a filename alone cannot establish which bytes produced a score.

See [model setup](../README.md#optional-model-workflow) and
[record views](../ARCHITECTURE.md#record-views). After configuring the model
environment, the following command can send evidence to providers and incur fees.

```sh
python -m whaleying.standalone ask --store stores/our_system_store_262k.json --question "Who is the author of Dianetics?"
```

Data derived from [MemoryAgentBench](https://github.com/yyhugo/MemoryAgentBench),
MIT, © 2026 Yuanzhe Hu. See [historical store notes and timings](https://github.com/jing-ying-dev/whale-ying-memory/blob/26f3ab49b32aaed27af8be80a0a6c9c79629a5c6/stores/README.md)
for the original collection context and [saved answers](../results/README.md)
for the independent scoring procedure.
