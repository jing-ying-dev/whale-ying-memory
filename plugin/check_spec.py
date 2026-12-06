"""规格 §5 的记忆插件检查（D1 / C1–C4）。离线可跑，用 tests/fixtures 的真实行。

用法：py -3 check_spec.py
退出码：0 全过 / 1 有失败。
"""

from __future__ import annotations

import hashlib
import inspect
import json
import shutil
import sys
from dataclasses import replace
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from whale_memory import decision as decision_mod  # noqa: E402
from whale_memory.config import REPLAY_MIN, default_config  # noqa: E402
from whale_memory.confirm import Candidate, ConfirmationLayer  # noqa: E402
from whale_memory.decision import (  # noqa: E402
    DecisionError,
    DecisionRecord,
    extraction_allowed,
    gate,
)
from whale_memory.store import MULTI_FIELD_DEFAULT, MemoryStore, quotable_rate  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"
FAILURES: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(("✓ " if ok else "✗ ") + name + ((" — " + detail) if detail else ""))
    if not ok:
        FAILURES.append(name)


def _load_rows() -> list[dict]:
    return json.loads((FIXTURES / "store_sample.json").read_text(encoding="utf-8"))


def _workdir(name: str) -> Path:
    path = ROOT / "tests" / "_tmp" / name
    shutil.rmtree(path, ignore_errors=True)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _artifact(directory: Path, name: str, data: dict) -> tuple[Path, str]:
    path = directory / name
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


def c1_span_grading() -> None:
    store = MemoryStore(_load_rows())
    result = store.report()
    check("C1 真实行没有硬失败", not result["problems"], "硬失败 %d" % len(result["problems"]))
    levels = {warning["level"] for warning in result["warnings"]}
    check(
        "C1 chunk 级 / 无原文可验 被当作警告而不是通过",
        len(result["warnings"]) > 0 and levels <= {"chunk", "char"},
        "警告 %d（%s）" % (len(result["warnings"]), ",".join(sorted(levels))),
    )

    ok_raw = {
        "table": "facts",
        "等式": "A is B",
        "quote": {"原文": "XYZ"},
        "source_chunk_id": "c1",
        "抽取位置": 2,
        "_item_key": "fact:a",
    }
    good = MemoryStore([ok_raw]).report({"c1": "aaXYZbb"})
    check("C1 char 级且 text[start:end] 对得上 ⇒ 通过", not good["problems"])

    bad = MemoryStore([ok_raw]).report({"c1": "aaQQQbb"})
    check("C1 char 级但内容对不上 ⇒ 硬失败", bool(bad["problems"])
          and bad["problems"][0]["status"] == "span_mismatch")

    chunk_only = {
        "table": "facts",
        "等式": "A is B",
        "quote": {"原文": "XYZ"},
        "source_chunk_id": "c1",
    }
    warn = MemoryStore([chunk_only]).report()
    check("C1 只有 chunk ⇒ 警告（不算合格定位）",
          not warn["problems"] and warn["warnings"][0]["level"] == "chunk")

    missing = {"table": "facts", "等式": "X is Y", "source_chunk_id": "c1", "_item_key": "fact:x"}
    check("C1 缺 verbatim ⇒ 硬失败", bool(MemoryStore([missing]).report()["problems"]))


def c2_multi_field_default_off() -> None:
    default = inspect.signature(MemoryStore.search).parameters["multi_field"].default
    check("C2 多字段 BM25 默认关", (default is None) and MULTI_FIELD_DEFAULT is False
          and default_config().multi_field_bm25 is False)


def _record(workdir: Path, **overrides) -> DecisionRecord:
    path, sha = _artifact(
        workdir,
        "stats-%d.json" % len(list(workdir.glob("stats-*.json"))),
        {"corpus_type": "technical-dialogue", "numerator": 12, "denominator": 40},
    )
    base = DecisionRecord(
        corpus_type="technical-dialogue",
        numerator=12,
        denominator=40,
        decided_by="agent",
        decided_at="2026-12-05",
        stats_path=path,
        stats_sha256=sha,
        config_fingerprint=default_config().fingerprint(),
        review_after="2027-03-01",
        approved_by="reviewer",
    )
    return replace(base, **overrides)


def c1_quotable_gate() -> None:
    chunk_row = {
        "table": "facts",
        "等式": "Zebra quokka",
        "quote": {"原文": "Zebra quokka"},
        "source_chunk_id": "c1",
        "_item_key": "fact:z",
    }
    hits = MemoryStore([chunk_row]).search("zebra quokka")
    check(
        "C1 输出侧：chunk 级命中不给原文",
        bool(hits) and hits[0].quotable is False and hits[0].quote is None and "c1" in hits[0].hint,
    )

    char_row = {
        "table": "facts",
        "等式": "Zebra quokka",
        "quote": {"原文": "Zebra quokka"},
        "source_chunk_id": "c2",
        "抽取位置": 2,
        "_item_key": "fact:z2",
    }
    verified = MemoryStore([char_row]).search("zebra quokka", source_texts={"c2": "aaZebra quokka"})
    check(
        "C1 输出侧：char 级验过原文才给 quote",
        bool(verified) and verified[0].quotable and verified[0].quote == "Zebra quokka",
    )

    unverified = MemoryStore([char_row]).search("zebra quokka")
    check(
        "C1 输出侧：char 级但没有原文 ⇒ 不给 quote",
        bool(unverified) and unverified[0].quotable is False and unverified[0].quote is None,
    )


def c1_quotable_rate() -> None:
    """三行：两行有原文可查（一行验过、一行验不过）、一行只有 chunk。

    ⚠️ 为什么三行的 `等式` 必须**各不相同**（2026-12-07 修）：P2 折叠按
    `(table, text or verbatim)` 去重，三行同内容会被折成 1 行，分母就没了 ——
    这条检查的意图是「重建一致率的算法对不对」，不是「折叠去不去重」。
    """
    rows = [
        {
            "table": "facts",
            "等式": "Zebra quokka (a)",
            "quote": {"原文": "Zebra quokka (a)"},
            "source_chunk_id": "c1",
            "抽取位置": 2,
            "_item_key": "fact:z1",
        },
        {
            "table": "facts",
            "等式": "Zebra quokka (b)",
            "quote": {"原文": "Zebra quokka (b)"},
            "source_chunk_id": "c2",
            "抽取位置": 2,
            "_item_key": "fact:z2",
        },
        {
            "table": "facts",
            "等式": "Zebra quokka (c)",
            "quote": {"原文": "Zebra quokka (c)"},
            "source_chunk_id": "c3",
            "_item_key": "fact:z3",
        },
    ]
    texts = {"c1": "aaZebra quokka (a)", "c2": "aaQQQbb"}
    stats = quotable_rate(MemoryStore(rows).folded(), texts)
    check(
        "C1 重建一致率：验过 ÷ 有原文可查 = 1/2",
        stats["verifiable"] == 2 and stats["verified"] == 1 and stats["replay_consistency"] == 0.5,
        str(stats),
    )
    check(
        "C1 覆盖率：有原文可查 ÷ 全部 = 2/3",
        stats["coverage"] == 0.6667,
        "coverage=%s" % stats["coverage"],
    )

    real = quotable_rate(MemoryStore(_load_rows()).folded())
    check(
        "C1 真实夹具：覆盖率 0%（无 chunk 原文）—— 是重建一致率的分母为空，不是「验了都不对」",
        real["coverage"] == 0.0 and real["verifiable"] == 0,
        "coverage=%.1f%% total=%d" % (real["coverage"] * 100, real["total"]),
    )
    check("C1 重建一致率下限暂定 80%", REPLAY_MIN == 0.8)


def c1_real_corpus() -> None:
    """真实语料（50 行 + 重建 chunk）：覆盖率与重建一致率都该是 100%。"""
    pairs = json.loads((FIXTURES / "real_pairs.json").read_text(encoding="utf-8"))
    stats = quotable_rate(MemoryStore(pairs["rows"]).folded(), pairs["chunks"])
    check(
        "C1 真实语料（重建 chunk）：覆盖率/重建一致率 = 100%",
        stats["coverage"] == 1.0 and stats["replay_consistency"] == 1.0,
        "n=%d coverage=%.1f%% rate=%.1f%%"
        % (stats["total"], stats["coverage"] * 100, stats["replay_consistency"] * 100),
    )


def c1_exit_codes() -> None:
    """退出码要分开：0 过 / 1 不合格 / 2 未就绪（分母为空）。"""
    from whale_memory import cli as cli_mod  # 延迟导入，避免和 main 的 argparse 打架

    workdir = _workdir("quotable")

    code_empty = cli_mod.main(["quotable", str(FIXTURES / "store_sample.json")])
    check("C1 退出码：分母为空 ⇒ 2（未就绪，不是「不合格」）", code_empty == 2, "code=%d" % code_empty)

    rows = [
        {"table": "facts", "等式": "Zebra quokka", "quote": {"原文": "Zebra quokka"},
         "source_chunk_id": "c1", "抽取位置": 2, "_item_key": "fact:z1"},
        {"table": "facts", "等式": "Zebra quokka", "quote": {"原文": "Zebra quokka"},
         "source_chunk_id": "c2", "抽取位置": 2, "_item_key": "fact:z2"},
    ]
    store_path = workdir / "store.json"
    store_path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    texts_path = workdir / "chunks.json"
    texts_path.write_text(json.dumps({"c1": "aaZebra quokka", "c2": "aaQQQbb"}, ensure_ascii=False),
                          encoding="utf-8")

    code_bad = cli_mod.main(["quotable", str(store_path), "--source-texts", str(texts_path)])
    check("C1 退出码：有原文但只 1/2 ⇒ 1（不合格）", code_bad == 1, "code=%d" % code_bad)

    texts_ok = workdir / "chunks-ok.json"
    texts_ok.write_text(json.dumps({"c1": "aaZebra quokka", "c2": "aaZebra quokka"}, ensure_ascii=False),
                        encoding="utf-8")
    code_ok = cli_mod.main(["quotable", str(store_path), "--source-texts", str(texts_ok)])
    check("C1 退出码：全验过 ⇒ 0", code_ok == 0, "code=%d" % code_ok)


def d1_gate() -> None:
    check("D1 没有 record ⇒ 默认关", extraction_allowed(None) is False)

    workdir = _workdir("d1")
    record = _record(workdir)
    check("D1 合格记录 ⇒ 允许", extraction_allowed(record) is True)

    try:
        extraction_allowed(replace(record, stats_sha256="0" * 64))
        sha_rejected = False
    except DecisionError:
        sha_rejected = True
    check("D1 sha 对不上 ⇒ 拒", sha_rejected)

    try:
        extraction_allowed(replace(record, config_fingerprint=""))
        no_fp_rejected = False
    except DecisionError:
        no_fp_rejected = True
    check("D1 没有 config_fingerprint ⇒ 拒（决定没有对象）", no_fp_rejected)

    try:
        extraction_allowed(replace(record, config_fingerprint="deadbeef1234"))
        fp_rejected = False
    except DecisionError:
        fp_rejected = True
    check("D1 配置指纹不符 ⇒ 拒", fp_rejected)

    try:
        extraction_allowed(record, today=date(2030, 1, 1))
        review_rejected = False
    except DecisionError:
        review_rejected = True
    check("D1 过复核期 ⇒ 拒（视为无记录）", review_rejected)

    self_gate = gate(replace(record, approved_by=""))
    check("D1 approved_by 空 ⇒ 允许但标 self_approved",
          self_gate.allowed and self_gate.self_approved)

    normal_gate = gate(record)
    check("D1 approved_by 有人 ⇒ 不标自批", normal_gate.allowed and not normal_gate.self_approved)

    strict = replace(default_config(), multi_hop_ratio=0.5)
    strict_record = replace(record, config_fingerprint=strict.fingerprint())
    try:
        extraction_allowed(strict_record, config=strict)
        threshold_rejected = False
    except DecisionError:
        threshold_rejected = True
    check("D1 阈值从 config 来（0.5 时 30% 被拒）", threshold_rejected)

    check(
        "D1 复核期按 UTC 日期",
        decision_mod._today_utc() == datetime.now(timezone.utc).date(),
    )


def c3_corpus_type_from_artifact() -> None:
    workdir = _workdir("c3")
    record = _record(workdir, corpus_type="mismatch")
    try:
        extraction_allowed(record)
        rejected = False
    except DecisionError:
        rejected = True
    check("C3 corpus_type 与产物不一致 ⇒ 拒", rejected)


def c4_confirmation_layer() -> None:
    layer = ConfirmationLayer()
    candidates = [Candidate("first", 0.9), Candidate("second", 0.2)]
    check("C4 候选 → 机选出最高分", layer.choose(candidates) == "first")

    try:
        layer.choose([])
        empty_rejected = False
    except ValueError:
        empty_rejected = True
    check("C4 没有候选 ⇒ 拒（不许空转）", empty_rejected)

    try:
        ConfirmationLayer(chooser=lambda _: "zzz").choose(candidates)
        outside_rejected = False
    except ValueError:
        outside_rejected = True
    check("C4 返回不在候选里的 id ⇒ 拒", outside_rejected)


def smoke_search() -> None:
    store = MemoryStore(_load_rows())
    hits = store.search("Dianetics author", k=3)
    if hits:
        print("冒烟：检索到 %.3f ｜ %s ｜ 可引用=%s" % (hits[0].score, hits[0].row.table, hits[0].quotable))
    else:
        print("冒烟：无结果")
    if not (hits and "Dianetics" in hits[0].row.verbatim):
        FAILURES.append("冒烟检索")


def main() -> int:
    print("规格 §5 记忆插件检查（D1 / C1–C4）")
    c1_span_grading()
    c1_quotable_gate()
    c1_quotable_rate()
    c1_real_corpus()
    c1_exit_codes()
    c2_multi_field_default_off()
    d1_gate()
    c3_corpus_type_from_artifact()
    c4_confirmation_layer()
    smoke_search()
    print()
    if FAILURES:
        print("失败 " + str(len(FAILURES)) + " 项")
        return 1
    print("全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
