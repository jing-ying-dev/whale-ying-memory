"""离线单测：不联网、不调 LLM。py -3 tests\\test_core.py"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from whale_memory import decision as decision_mod  # noqa: E402
from whale_memory.bm25 import BM25, tokenize  # noqa: E402
from whale_memory.config import default_config  # noqa: E402
from whale_memory.confirm import Candidate, ConfirmationLayer  # noqa: E402
from whale_memory.fold import fold_latest  # noqa: E402
from whale_memory.model import is_quotable, normalize, report  # noqa: E402
from whale_memory.store import MemoryStore, quotable_rate  # noqa: E402

FIX = ROOT / "tests" / "fixtures"


def _rows() -> list[dict]:
    return json.loads((FIX / "store_sample.json").read_text(encoding="utf-8"))


def _workdir(name: str) -> Path:
    path = ROOT / "tests" / "_tmp" / name
    shutil.rmtree(path, ignore_errors=True)
    path.mkdir(parents=True, exist_ok=True)
    return path


def test_normalize_char_span() -> None:
    raw = {"table": "facts", "等式": "A is B", "quote": {"原文": "A is B."},
           "source_chunk_id": "c1", "抽取位置": 7, "_item_key": "fact:a"}
    row = normalize(raw)
    assert row.verbatim == "A is B."
    assert row.source_span == {"level": "char", "start": 7, "end": 14}


def test_normalize_chunk_level() -> None:
    raw = {"table": "facts", "等式": "A is B", "quote": {"原文": "A is B."}, "source_chunk_id": "c9"}
    assert normalize(raw).source_span == {"level": "chunk", "chunk_id": "c9"}


def test_negative_position_is_not_char_level() -> None:
    """负偏移不许当 char 级（M3 复审 2026-12-07 第 7 条）。

    反例：`抽取位置=-2, quote="a", text="ax"` ⇒ `text[-2:-1]=="a"`，旧写法会判「可引用」。
    """
    raw = {"table": "raw", "verbatim": "a", "text": "a", "source_chunk_id": "c1", "抽取位置": -2}
    row = normalize(raw)
    assert row.source_span["level"] != "char"
    assert not is_quotable(row, {"c1": "ax"})


def test_non_ascii_digit_position_does_not_crash() -> None:
    """`"²".isdigit()` 为真但 `int("²")` 抛 ValueError —— 旧写法会崩，新写法降级。"""
    raw = {"table": "raw", "verbatim": "a", "text": "a", "source_chunk_id": "c1", "抽取位置": "²"}
    assert normalize(raw).source_span == {"level": "chunk", "chunk_id": "c1"}


def test_position_beyond_text_is_not_quotable() -> None:
    """越界偏移天然验不过 `text[start:end] == verbatim`（切片变短），保持 fail-closed。"""
    raw = {"table": "raw", "verbatim": "a", "text": "a", "source_chunk_id": "c1", "抽取位置": 99}
    assert not is_quotable(normalize(raw), {"c1": "ax"})


def test_span_verification() -> None:
    raw = {"table": "facts", "等式": "A is B", "quote": {"原文": "XYZ"},
           "source_chunk_id": "c1", "抽取位置": 2, "_item_key": "fact:a"}
    assert not report([normalize(raw)], {"c1": "aaXYZbb"})["problems"]
    mismatched = report([normalize(raw)], {"c1": "aaQQQbb"})
    assert mismatched["problems"][0]["status"] == "span_mismatch"


def test_chunk_level_is_warning_not_pass() -> None:
    raw = {"table": "facts", "等式": "A is B", "quote": {"原文": "XYZ"}, "source_chunk_id": "c1"}
    result = report([normalize(raw)])
    assert not result["problems"]
    assert result["warnings"][0]["level"] == "chunk"


def test_missing_verbatim_is_problem() -> None:
    raw = {"table": "facts", "等式": "X is Y", "source_chunk_id": "c1"}
    assert report([normalize(raw)])["problems"][0]["status"] == "missing_verbatim"


def test_fold_latest() -> None:
    """P2（2026-12-06）：按表名和正文签名去重；同键多值都留并标 conflict；invalidated_at 不再删行。"""
    def row(version: int, eq: str = "A is B", invalidated=None):
        return normalize({"table": "facts", "等式": eq, "quote": {"原文": eq + "."},
                          "source_chunk_id": "c", "_item_key": "fact:a", "_version": version,
                          "invalidated_at": invalidated})

    # ① 表名和正文签名相同只留最新一份
    folded = fold_latest([row(1), row(2)])
    assert len(folded) == 1 and folded[0].version == 2
    # ② 带着 invalidated_at 的行**不再被丢**（旧版在这里会删）
    alone = fold_latest([row(1, "A is B", invalidated=9)])
    assert len(alone) == 1 and alone[0].version == 1
    # ③ 同键不同值：两条都留，且都标 conflict
    folded2 = fold_latest([row(1, "A is B", invalidated=9), row(2, "A is C")])
    assert len(folded2) == 2
    assert all(getattr(r, "conflict", False) for r in folded2)


def test_tokenize_cjk() -> None:
    tokens = tokenize("换窗阈值是多少")
    assert "换窗" in tokens and "阈值" in tokens
    assert tokenize("Dianetics author") == ["dianetics", "author"]


def test_bm25_scores() -> None:
    index = BM25(["the author of Dianetics is L. Ron Hubbard", "a survey of databases"])
    scores = index.scores("Dianetics author")
    assert scores[0] > scores[1]


def test_search_finds_known_fact() -> None:
    store = MemoryStore(_rows())
    hits = store.search("Dianetics author", k=3)
    assert hits and "Dianetics" in hits[0].row.verbatim
    # 没有原文可回查 ⇒ 不给 quote（C1 与输出层不脱节）
    assert hits[0].quotable is False and hits[0].quote is None


def test_quotable_only_after_verification() -> None:
    char_row = {"table": "facts", "等式": "Zebra quokka", "quote": {"原文": "Zebra quokka"},
                "source_chunk_id": "c2", "抽取位置": 2, "_item_key": "fact:z"}
    verified = MemoryStore([char_row]).search("zebra quokka", source_texts={"c2": "aaZebra quokka"})
    assert verified[0].quotable and verified[0].quote == "Zebra quokka"
    unverified = MemoryStore([char_row]).search("zebra quokka")
    assert not unverified[0].quotable and unverified[0].quote is None

    chunk_row = {"table": "facts", "等式": "Zebra quokka", "quote": {"原文": "Zebra quokka"},
                 "source_chunk_id": "c1", "_item_key": "fact:z"}
    chunk_hit = MemoryStore([chunk_row]).search("zebra quokka")[0]
    assert chunk_hit.quotable is False and "c1" in chunk_hit.hint


def test_real_pairs_quotable() -> None:
    pairs = json.loads((FIX / "real_pairs.json").read_text(encoding="utf-8"))
    store = MemoryStore(pairs["rows"])
    stats = quotable_rate(store.folded(), pairs["chunks"])
    assert stats["total"] > 0
    assert stats["coverage"] == 1.0
    assert stats["replay_consistency"] == 1.0


def test_quotable_rate() -> None:
    def row(chunk: str, position: int | None) -> dict:
        # ⚠️ 等式带上 chunk：P2 折叠会去掉「内容完全相同」的重复行，
        #    这里三行必须是**不同内容**，否则测的就不是 quotable_rate 而是折叠了
        raw = {"table": "facts", "等式": "Zebra quokka %s" % chunk, "quote": {"原文": "Zebra quokka"},
               "source_chunk_id": chunk, "_item_key": "fact:" + chunk}
        if position is not None:
            raw["抽取位置"] = position
        return raw

    rows = [row("c1", 2), row("c2", 2), row("c3", None)]
    store = MemoryStore(rows)
    stats = quotable_rate(store.folded(), {"c1": "aaZebra quokka", "c2": "aaQQQbb"})
    assert stats["verifiable"] == 2 and stats["verified"] == 1
    assert stats["replay_consistency"] == 0.5
    assert stats["coverage"] == 0.6667
    # 没有语料 ⇒ 分母为空，覆盖率 0
    assert quotable_rate(store.folded())["coverage"] == 0.0


def test_confirmation_layer() -> None:
    layer = ConfirmationLayer()
    assert layer.choose([Candidate("first", 0.9), Candidate("second", 0.1)]) == "first"
    try:
        layer.choose([])
    except ValueError:
        pass
    else:
        raise AssertionError("空候选居然通过了")


def test_decision_gate() -> None:
    assert decision_mod.extraction_allowed(None) is False
    workdir = _workdir("decision")
    try:
        path = workdir / "stats.json"
        path.write_text(json.dumps({"corpus_type": "technical", "numerator": 12, "denominator": 40},
                                   ensure_ascii=False), encoding="utf-8")
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        record = decision_mod.DecisionRecord(
            "technical", 12, 40, "agent", "2026-12-05", path, sha,
            config_fingerprint=default_config().fingerprint(),
            review_after="2027-03-01", approved_by="reviewer",
        )
        assert decision_mod.extraction_allowed(record) is True

        for bad in (
            replace(record, stats_sha256="0" * 64),
            replace(record, config_fingerprint=""),
            replace(record, config_fingerprint="deadbeef1234"),
        ):
            try:
                decision_mod.extraction_allowed(bad)
            except decision_mod.DecisionError:
                continue
            raise AssertionError("不合格记录居然通过了")

        try:
            decision_mod.extraction_allowed(record, today=date(2030, 1, 1))
        except decision_mod.DecisionError:
            pass
        else:
            raise AssertionError("过复核期居然通过了")

        assert decision_mod.gate(replace(record, approved_by="")).self_approved is True
        assert decision_mod.gate(record).self_approved is False

        strict = replace(default_config(), multi_hop_ratio=0.5)
        strict_record = replace(record, config_fingerprint=strict.fingerprint())
        try:
            decision_mod.extraction_allowed(strict_record, config=strict)
        except decision_mod.DecisionError:
            pass
        else:
            raise AssertionError("阈值调高后 30% 居然还通过了")
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def main() -> int:
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for fn in tests:
        try:
            fn()
            print("✓ " + fn.__name__)
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print("✗ " + fn.__name__ + " — " + type(exc).__name__ + ": " + str(exc))
    print()
    print("全部通过" if not failed else "失败 " + str(failed) + " 项")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
