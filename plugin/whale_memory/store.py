"""MemoryStore：入行 → 折叠 → 纯 BM25 检索（默认单字段）。

默认值：单字段 BM25 over **逐字原文**（规格 §1.1）。
多字段 BM25 默认关（C2）—— Memora A/B 已证不增益（31.06 < 38.35）。

输出侧：命中带 `quotable`。**只有 char 级且验过原文的命中才给 `quote`**；
chunk 级 / 无原文可查的只给 `hint`，不给原文（C1 的检查层与输出层不能脱节）。
"""

from __future__ import annotations

from dataclasses import dataclass

from .bm25 import BM25
from .config import MemoryConfig, default_config
from .fold import fold_latest
from .model import Row, is_quotable, normalize, report

MULTI_FIELD_DEFAULT = False  # C2：默认不开


def quotable_rate(rows: list[Row], source_texts: dict[str, str] | None = None) -> dict:
    """两个数（评审 P824/P827）—— 但名字要说实话：**这是「重建一致率」，不是「位置正确率」**。

    为什么不能叫可验率：`抽取位置` 的唯一来源是 extractor 的 `find_offset(chunk_text, quote)`，
    而这里的校验又是 `text[start:end] == verbatim` —— 同一个 needle、同一段 text，**恒成立**。
    它证明的是「重建的 chunk 与抽取时的输入一致」＋「verbatim 没被改写」，
    **不证明**抽取质量，也不证明「LLM 报的位置准不准」（位置根本不来自 LLM）。

    - **重建一致率** = 对上的行 ÷ 有原文可查的行；
    - **覆盖率** = 有原文可查的行 ÷ 全部行（单报，解释总量）。
    """
    texts = source_texts or {}
    levels = {"char": 0, "chunk": 0, "none": 0}
    verifiable = 0
    verified = 0
    for row in rows:
        level = row.source_span.get("level", "none")
        levels[level] = levels.get(level, 0) + 1
        if level != "char":
            continue
        chunk_id = row.payload.get("source_chunk_id")
        if not chunk_id or str(chunk_id) not in texts:
            continue
        verifiable += 1
        if is_quotable(row, texts):
            verified += 1
    total = len(rows)
    return {
        "total": total,
        "verifiable": verifiable,
        "verified": verified,
        "replay_consistency": round(verified / verifiable, 4) if verifiable else 0.0,
        "coverage": round(verifiable / total, 4) if total else 0.0,
        "levels": levels,
    }


def _subject(row: Row) -> str:
    if row.table == "facts":
        return str(row.payload.get("左值指标名") or "")
    if row.table == "metrics":
        return str(row.payload.get("指标名") or "")
    if row.table == "cards":
        return str(row.payload.get("action") or "")
    return str(row.payload.get("名称") or row.text[:40])


def _hint(row: Row, index: int) -> str:
    level = row.source_span.get("level", "none")
    chunk_id = row.source_span.get("chunk_id") or row.payload.get("source_chunk_id") or "?"
    if level == "chunk":
        return "chunk=%s（粗粒度，不可引用）" % chunk_id
    if level == "char":
        return "char 未验（无原文可回查）｜chunk=%s" % chunk_id
    return "无定位（table=%s #%d）" % (row.table, index)


@dataclass(frozen=True)
class Hit:
    row: Row
    score: float
    quotable: bool
    quote: str | None
    hint: str


class MemoryStore:
    def __init__(self, raws: list[dict] | None = None, config: MemoryConfig | None = None) -> None:
        self.rows: list[Row] = [normalize(raw) for raw in (raws or [])]
        self.config = config or default_config()

    def add(self, raws: list[dict]) -> None:
        self.rows.extend(normalize(raw) for raw in raws)

    def report(self, source_texts: dict[str, str] | None = None) -> dict:
        """C1：problems（硬失败）＋ warnings（chunk 级 / 无原文可验）。

        ⚠️ 方法名与模块级 `report()` 同名；方法体里的名字按**模块全局**解析，所以这里
        调的是 `model.report`（不是自己递归）。改名时两处一起改，否则会静默变成递归。
        """
        return report(self.rows, source_texts)

    def problems(self) -> list[dict]:
        """兼容入口：只要硬失败。"""
        return self.report()["problems"]

    def _select(self, rows: list[Row]) -> list[Row]:
        """按 `config.tables` 过滤（2026-12-06 起真生效；旧版这个字段只进了指纹）。"""
        tables = tuple(self.config.tables or ())
        if not tables:
            return rows
        return [row for row in rows if row.table in tables]

    def folded(self) -> list[Row]:
        rows = fold_latest(self.rows) if self.config.fold else list(self.rows)
        return self._select(rows)

    def search(
        self,
        query: str,
        k: int = 10,
        multi_field: bool | None = None,
        source_texts: dict[str, str] | None = None,
    ) -> list[Hit]:
        rows = self.folded()
        if not rows:
            return []
        if multi_field is None:
            multi_field = self.config.multi_field_bm25
        if multi_field:
            subject_scores = BM25([_subject(row) for row in rows]).scores(query)
            body_scores = BM25([row.text for row in rows]).scores(query)
            scores = [3.0 * s + 1.0 * b for s, b in zip(subject_scores, body_scores)]
        else:
            scores = BM25([row.verbatim or row.text for row in rows]).scores(query)
        order = sorted(range(len(rows)), key=lambda i: -scores[i])[:k]
        hits: list[Hit] = []
        for index in order:
            row = rows[index]
            ok = is_quotable(row, source_texts)
            hits.append(
                Hit(
                    row=row,
                    score=round(float(scores[index]), 6),
                    quotable=ok,
                    quote=row.verbatim if ok else None,
                    hint="" if ok else _hint(row, index),
                )
            )
        return hits
