"""Search five hand-prepared records and inspect the source of each claim."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin"))
from whale_memory.store import MemoryStore

NOTE = """The telescope is in room 12.
The aperture is 80 mm.
Mira cleaned the lens.
North Dome is the observatory.
The telescope is now in room 14."""


def record(table, quote, **fields):
    return {
        "table": table,
        "source_chunk_id": "log",
        "抽取位置": NOTE.index(quote),
        "quote": {"原文": quote},
        **fields,
    }


def example_store():
    # Two different location facts share one key. P2 retains both versions.
    location = {"左值指标名": "telescope location", "_item_key": "scope.location"}
    return MemoryStore([
        record("facts", "The telescope is in room 12.", **location,
               等式="telescope location = room 12", _version=1, invalidated_at=2),
        record("metrics", "The aperture is 80 mm.", 指标名="aperture", 值="80 mm"),
        record("cards", "Mira cleaned the lens.", action="clean", result="lens cleaned"),
        record("identities", "North Dome is the observatory.", 名称="North Dome"),
        record("facts", "The telescope is now in room 14.", **location,
               等式="telescope location = room 14", _version=2),
    ])


def main():
    store = example_store()
    for query in ("telescope", "aperture", "cleaned", "North"):
        for hit in store.search(query, source_texts={"log": NOTE}):
            if hit.score <= 0:
                continue
            row = hit.row
            start = row.source_span["start"]
            status = " | conflict" if row.conflict else ""
            if row.invalidated_at is not None:
                status += " | invalidated"
            evidence = hit.quote if hit.quotable else hit.hint
            print(f"{query} | {row.table} | log[{start}]{status} | {evidence}")


if __name__ == "__main__":
    main()
