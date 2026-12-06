"""CLI：ingest / search / gate。

    py -3 -m whale_memory ingest <store.json>
    py -3 -m whale_memory search <store.json> "Dianetics author" --k 5
    py -3 -m whale_memory quotable <store.json> [--source-texts chunks.json]
      # 退出码：0 过 / 1 不合格 / 2 未就绪（分母为空）
    py -3 -m whale_memory gate <decision.json>
"""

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
    """退出码：0 过 / 1 不合格（有原文但可验率 < 下限）/ 2 未就绪（分母为空）。

    CI 要**显式允许 2**、把 1 当红灯 —— 否则接线前天天红，红灯就没人看了。
    """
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
    parser = argparse.ArgumentParser(prog="whale_memory", description="记忆插件 v0（默认纯 BM25）")
    sub = parser.add_subparsers(dest="command", required=True)

    ingest = sub.add_parser("ingest")
    ingest.add_argument("store")
    ingest.set_defaults(func=_cmd_ingest)

    search = sub.add_parser("search")
    search.add_argument("store")
    search.add_argument("query")
    search.add_argument("--k", type=int, default=5)
    search.add_argument("--multi-field", action="store_true", help="多字段 BM25（默认关，C2）")
    search.add_argument("--source-texts", help="chunk_id → 原文 的 JSON；给了才能验 char 级定位")
    search.set_defaults(func=_cmd_search)

    quot = sub.add_parser("quotable", help="可引用率（接线前判据，鲸鲸 P823）")
    quot.add_argument("store")
    quot.add_argument("--source-texts")
    quot.set_defaults(func=_cmd_quotable)

    gate_parser = sub.add_parser("gate")
    gate_parser.add_argument("decision", nargs="?")
    gate_parser.set_defaults(func=_cmd_gate)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
