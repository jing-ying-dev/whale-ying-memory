"""D1 / C3：抽取默认关；要开必须有 decision record ＋ 统计产物 ＋ sha256。

v0.1 按评审 P821 加严：
- `config_fingerprint`：决定必须有**对象**——配置一改，旧记录失效；
- `review_after`：语料会换，过复核期即视为无记录（回到默认关）；
- `approved_by`：判定人 ≠ 启用人；为空时**允许但显式标 `self_approved`**（自测自批要看得见）。
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path

from .config import MemoryConfig, default_config

MULTI_HOP_RATIO = 0.30  # 默认值；实际用 config.multi_hop_ratio（规格 §1.2，暂定）


class DecisionError(ValueError):
    """decision record 不合格 ⇒ 不许开抽取。"""


@dataclass(frozen=True)
class DecisionRecord:
    corpus_type: str
    numerator: int
    denominator: int
    decided_by: str
    decided_at: str
    stats_path: Path
    stats_sha256: str
    config_fingerprint: str = ""
    review_after: str = ""
    approved_by: str = ""


@dataclass(frozen=True)
class GateResult:
    allowed: bool
    self_approved: bool
    reason: str = ""


def load(path: str) -> DecisionRecord:
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    return DecisionRecord(
        corpus_type=str(data.get("corpus_type") or ""),
        numerator=int(data.get("numerator") or 0),
        denominator=int(data.get("denominator") or 0),
        decided_by=str(data.get("decided_by") or ""),
        decided_at=str(data.get("decided_at") or ""),
        stats_path=Path(data.get("stats_path") or ""),
        stats_sha256=str(data.get("stats_sha256") or "").lower(),
        config_fingerprint=str(data.get("config_fingerprint") or ""),
        review_after=str(data.get("review_after") or ""),
        approved_by=str(data.get("approved_by") or ""),
    )


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(record: DecisionRecord) -> dict:
    """校验产物存在、sha 对得上、字段能读出、与 record 一致。返回产物内容。"""
    if not record.corpus_type or not record.decided_by or not record.decided_at:
        raise DecisionError("decision record 缺字段（corpus_type / decided_by / decided_at）")
    path = record.stats_path
    if not path.is_file():
        raise DecisionError("统计产物不存在：" + str(path))
    actual = _sha256(path)
    if actual != record.stats_sha256:
        raise DecisionError("统计产物 sha256 对不上（记 %s / 实 %s）" % (record.stats_sha256, actual))
    artifact = json.loads(path.read_text(encoding="utf-8-sig"))
    for field in ("corpus_type", "numerator", "denominator"):
        if field not in artifact:
            raise DecisionError("统计产物里读不出「%s」" % field)
    if str(artifact["corpus_type"]) != record.corpus_type:
        raise DecisionError("corpus_type 与产物不一致（record %s / 产物 %s）"
                            % (record.corpus_type, artifact["corpus_type"]))
    if int(artifact["numerator"]) != record.numerator or int(artifact["denominator"]) != record.denominator:
        raise DecisionError("分子/分母与产物不一致")
    if record.denominator <= 0:
        raise DecisionError("分母为 0，统计无效")
    return artifact


def _today_utc() -> date:
    """复核期按 **UTC 日期** 算（换机器 / 跨时区不差一天）。"""
    return datetime.now(timezone.utc).date()


def gate(
    record: DecisionRecord | None,
    *,
    config: MemoryConfig | None = None,
    today: date | None = None,
) -> GateResult:
    """D1 唯一入口。没有 record ⇒ 关；有 record 则逐项过：复核期 / 配置指纹 / 产物 / 阈值。"""
    if record is None:
        return GateResult(False, False, "没有 decision record ⇒ 默认关")

    config = config or default_config()
    if record.review_after:
        try:
            due = date.fromisoformat(record.review_after)
        except ValueError as exc:
            raise DecisionError("review_after 不是 ISO 日期：%r" % record.review_after) from exc
        if (today or _today_utc()) > due:
            raise DecisionError("复核期已过（%s）⇒ 视为无记录，回到默认关" % record.review_after)

    if not record.config_fingerprint:
        raise DecisionError("没有 config_fingerprint：决定没有对象（配置改了也没人知道）")
    current = config.fingerprint()
    if record.config_fingerprint != current:
        raise DecisionError("配置指纹不符（记录 %s / 当前 %s）" % (record.config_fingerprint, current))

    artifact = verify(record)
    ratio = record.numerator / record.denominator
    threshold = config.multi_hop_ratio
    if ratio < threshold and not artifact.get("temporal_updates"):
        raise DecisionError(
            "多跳占比 %.1f%% < %.0f%% 且无时效更新 ⇒ 不许开抽取（D1）"
            % (ratio * 100, threshold * 100)
        )
    return GateResult(True, _self_approved(record), "record 合格")


def _self_approved(record: DecisionRecord) -> bool:
    """「自己批自己」要看得见。

    ⚠️ 以前只判 `approved_by` 为空 ⇒ `approved_by == decided_by`（自己批自己）会被当成**正常批准**，
    与模块 docstring 写的「判定人 ≠ 启用人」不符（2026-12-06 M3 审查第 9 条）。
    """
    if not record.approved_by:
        return True
    return record.approved_by.strip().lower() == record.decided_by.strip().lower()


def extraction_allowed(
    record: DecisionRecord | None,
    *,
    config: MemoryConfig | None = None,
    today: date | None = None,
) -> bool:
    return gate(record, config=config, today=today).allowed
