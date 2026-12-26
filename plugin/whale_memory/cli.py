"""Offline commands for the prepared-row retrieval plugin."""

from __future__ import annotations

import argparse
import json
import sys

from .config import REPLAY_MIN, default_config
from .decision import DecisionError, gate, load as load_decision
from .store import MemoryStore, quotable_rate


def _load_rows(path: str) -> list[dict]:
    data = json.loads(open(path, encoding="utf-8-sig").read())
    if isinstance(data, dict):
        data = data.get("rows") or []
    return data


def _cmd_ingest(args: argparse.Namespace) -> int:
    store = MemoryStore(_load_rows(args.store))
    report = store.report()
    print(
        "行数 %d ｜ 折叠后 %d ｜ C1 硬失败 %d ｜ 警告 %d"
        % (len(store.rows), len(store.folded()), len(report["problems"]), len(report["warnings"]))
    )
    for problem in report["problems"][:5]:
        print("  ✗ " + json.dumps(problem, ensure_ascii=False))
    for warning in report["warnings"][:3]:
        print("  ! " + json.dumps(warning, ensure_ascii=False))
    return 0 if not report["problems"] else 1


def _cmd_search(args: argparse.Namespace) -> int:
    store = MemoryStore(_load_rows(args.store))
    texts = None
    if args.source_texts:
        texts = json.loads(open(args.source_texts, encoding="utf-8-sig").read())
    hits = store.search(
        args.query,
        k=args.k,
        multi_field=(True if args.multi_field else None),
        source_texts=texts,
    )
    for hit in hits:
        if hit.quotable:
            print("[%.3f] %s ｜ %s" % (hit.score, hit.row.table, (hit.quote or "").strip()[:80]))
        else:
            print("[%.3f] %s ｜ [不可引用] %s" % (hit.score, hit.row.table, hit.hint))
    return 0 if hits else 1


def _cmd_quotable(args: argparse.Namespace) -> int:
    """Report coverage separately from consistency among checkable rows."""
    store = MemoryStore(_load_rows(args.store))
    texts = None
    if args.source_texts:
        texts = json.loads(open(args.source_texts, encoding="utf-8-sig").read())
    stats = quotable_rate(store.folded(), texts)
    state = "过" if stats["verifiable"] and stats["replay_consistency"] >= REPLAY_MIN else (
        "未就绪（分母为空）" if not stats["verifiable"] else "不合格"
    )
    print(
        "重建一致率 %s（%d/%d）｜覆盖率 %.1f%%（%d/%d）｜层级 %s ｜ 下限 %.0f%% ｜ %s"
        % (
            ("%.1f%%" % (stats["replay_consistency"] * 100)) if stats["verifiable"] else "—",
            stats["verified"],
            stats["verifiable"],
            stats["coverage"] * 100,
            stats["verifiable"],
            stats["total"],
            json.dumps(stats["levels"], ensure_ascii=False),
            REPLAY_MIN * 100,
            state,
        )
    )
    print("注：位置由 extractor 派生（find_offset），这里量的是「重建 chunk 与输入一致」，不是「位置正确」。")
    if not stats["verifiable"]:
        return 2
    return 0 if stats["replay_consistency"] >= REPLAY_MIN else 1


def _cmd_gate(args: argparse.Namespace) -> int:
    record = load_decision(args.decision) if args.decision else None
    try:
        result = gate(record, config=default_config())
    except DecisionError as exc:
        print("✗ 不许开抽取：" + str(exc))
        return 2
    print(
        "抽取开关：%s ｜ self_approved=%s ｜ %s"
        % ("允许" if result.allowed else "关闭（默认）", result.self_approved, result.reason)
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="whale_memory",
        description="Search prepared evidence rows offline. No extraction or model calls.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    store_help = 'UTF-8 JSON array of rows or an object with a "rows" array'
    source_help = "UTF-8 JSON object mapping chunk IDs to original text for quote checks"

    ingest = sub.add_parser(
        "ingest",
        help="inspect prepared rows in memory",
        description="Check prepared rows and report folding counts. No text extraction or writes.",
        epilog="Exit 0 with no hard failures (warnings allowed), 1 on hard failures.",
    )
    ingest.add_argument("store", help=store_help)
    ingest.set_defaults(func=_cmd_ingest)

    search = sub.add_parser(
        "search",
        help="rank rows by BM25 and show verified previews or hints",
        description="Search folded rows. Only exact character matches against supplied sources "
                    "can produce quote previews. Without sources, results contain hints only.",
        epilog="Exit 0 for any returned rows, including zero scores, or 1 for no rows.",
    )
    search.add_argument("store", help=store_help)
    search.add_argument("query", help="lexical search terms")
    search.add_argument("--k", type=int, default=5, help="maximum hits (default 5)")
    search.add_argument("--multi-field", action="store_true",
                        help="weight subject and body scores 3 to 1 (default off)")
    search.add_argument("--source-texts", help=source_help)
    search.set_defaults(func=_cmd_search)

    quot = sub.add_parser(
        "quotable",
        help="measure source coverage and replay consistency",
        description="Compare saved quotes with character spans in the original text. "
                    "Coverage counts checkable rows. Consistency scores only those rows.",
        epilog=f"Exit 0 at or above {REPLAY_MIN:.0%} consistency, 1 below, "
               "2 if no rows can be checked.",
    )
    quot.add_argument("store", help=store_help)
    quot.add_argument("--source-texts", help=source_help)
    quot.set_defaults(func=_cmd_quotable)

    gate_parser = sub.add_parser(
        "gate",
        help="check an extraction decision (default off)",
        description="Evaluate a decision record without running extraction.",
        epilog="Exit 0 both when no record is supplied (off) and when approved. "
               "A rejected record (DecisionError) exits 2.",
    )
    gate_parser.add_argument("decision", nargs="?", help="optional JSON decision record")
    gate_parser.set_defaults(func=_cmd_gate)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
