"""Run BM25 on local text with Python 3.10+ and the bundled plugin.

Each nonblank line is one raw row. The example builds no semantic tables
and makes no model calls. Offsets are zero-based Python string indices
into the decoded source, with an exclusive end and original line endings.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugin"))
from whale_memory.config import MemoryConfig
from whale_memory.store import MemoryStore

SAMPLE = "The atlas is on shelf B.\nThe telescope is in room 12.\n"


def index_text(text, source):
    # The plugin expects prepared rows. Preserve spaces and original positions.
    rows = [
        {
            "table": "raw",
            "source_chunk_id": source,
            "verbatim": line.group(),
            "抽取位置": line.start(),
        }
        for line in re.finditer(r"[^\r\n]+", text)
        if line.group().strip()
    ]
    # Opt into raw rows and keep repeated lines at their distinct offsets.
    return MemoryStore(rows, config=MemoryConfig(tables=("raw",), fold=False))


def lookup(store, query, source_texts):
    """Expose a locator for every match and a quote only after verification."""
    hits = store.search(query, k=1, source_texts=source_texts)
    # The plugin can return a zero-score candidate even without a lexical match.
    if not hits or hits[0].score <= 0:
        return None
    hit = hits[0]
    span = hit.row.source_span
    result = {
        "source": hit.row.payload["source_chunk_id"],
        "start": span["start"],
        "end": span["end"],
        "quotable": hit.quotable,
    }
    if hit.quotable:
        result["quote"] = hit.quote
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, help="UTF-8 text file (default: built-in sample)")
    parser.add_argument("--query", default="telescope", help="BM25 query (default: telescope)")
    parser.add_argument("--hint-only", action="store_true",
                        help="Withhold the source during verification to show a locator only")
    args = parser.parse_args()
    source, text = "sample", SAMPLE
    if args.file:
        try:
            text = args.file.read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError) as error:
            parser.error(str(error))
        source = str(args.file)

    store = index_text(text, source)
    result = lookup(store, args.query, None if args.hint_only else {source: text})
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result is not None else 1


if __name__ == "__main__":
    sys.exit(main())
