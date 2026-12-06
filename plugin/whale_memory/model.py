"""四表行归一化。`verbatim` 与 `source_span` 是 C1 的硬要求，而且要**分级**：

- `level=char`：字符级（start + end），有原文时**必须**能用 `text[start:end] == verbatim` 验过；
- `level=chunk`：只有 chunk id —— **粗粒度，不当作合格定位**（warn，且禁止进入逐字引用结果）；
- `level=none`：没有定位 ⇒ 硬失败。

为什么要分级：`{"chunk": id}` 和 `{"char": n}` 都非空 dict，一律放过就等于把「假精确」当成了精确。
"""

from __future__ import annotations

from dataclasses import dataclass

TABLES = ("facts", "metrics", "cards", "identities")


def text_of(raw: dict) -> str:
    table = raw.get("table")
    if table == "facts":
        return str(raw.get("等式") or "")
    if table == "metrics":
        return "%s = %s" % (raw.get("指标名", ""), raw.get("值", ""))
    if table == "cards":
        return "%s | %s" % (raw.get("action", ""), raw.get("result", ""))
    return str(raw.get("完整原文写法") or raw.get("名称") or "")


def verbatim_of(raw: dict) -> str:
    """取逐字原文：优先 quote.原文；**不拿归一化等式兜底**（那正是 C1 要挡的）。

    ⚠️ **不 strip**：`text[start:end] == verbatim` 要逐字对齐；首尾空白一删，长度就变、位置全错
    （真实 262k 语料里有 5 行是这样的）。显示时再 strip。
    """
    quote = raw.get("quote")
    if isinstance(quote, dict):
        return str(quote.get("原文") or "")
    if isinstance(quote, str):
        return quote
    return str(raw.get("verbatim") or "")


def span_of(raw: dict, verbatim: str = "") -> dict:
    """`抽取位置` → 字符级 span；**只认非负 ASCII 整数**，其余降级（fail-closed）。

    ⚠️ 旧写法两个洞（2026-12-07 M3 复审第 7 条）：
    ① 负偏移照收 —— `抽取位置=-2, quote="a", text="ax"` 时 `text[-2:-1]=="a"`，坏位置会**通过**引用闸门；
    ② `"²".isdigit()` 为真、`int("²")` 抛 ValueError ⇒ 一个脏字段能把整条流水打崩。
    坏位置降级到 chunk（有 chunk id 时）或 none，绝不当成「验过」。
    """
    position = raw.get("抽取位置")
    start = None
    if isinstance(position, bool):          # bool 是 int 的子类，True 会被当成 1
        start = None
    elif isinstance(position, int):
        start = position
    elif isinstance(position, str) and position.isascii() and position.isdigit():
        start = int(position)
    if start is not None and start >= 0:
        return {"level": "char", "start": start, "end": start + len(verbatim)}
    chunk = raw.get("source_chunk_id")
    if chunk:
        return {"level": "chunk", "chunk_id": str(chunk)}
    return {"level": "none"}


@dataclass
class Row:
    table: str
    verbatim: str
    source_span: dict
    text: str
    key: str | None
    version: int
    valid_from: str | None
    valid_to: str | None
    invalidated_at: int | None
    payload: dict
    # 折叠时标「同键多值 = 有争议」。2026-12-06 起是**声明字段**（以前是 fold 里临时挂的动态属性，
    # 检查器看不见、也不会被清零）。它是提示，不是删除依据，更没有下游消费者。
    conflict: bool = False


def normalize(raw: dict) -> Row:
    verbatim = verbatim_of(raw)
    return Row(
        table=str(raw.get("table") or ""),
        verbatim=verbatim,
        source_span=span_of(raw, verbatim),
        text=text_of(raw),
        key=raw.get("_item_key"),
        version=int(raw.get("_version") or 0),
        valid_from=raw.get("valid_from"),
        valid_to=raw.get("valid_to"),
        invalidated_at=raw.get("invalidated_at"),
        payload=raw,
        conflict=bool(raw.get("conflict")),
    )


def is_quotable(row: Row, source_texts: dict[str, str] | None = None) -> bool:
    """能不能把**原文**递出去：必须 `level=char` 且验过 `text[start:end] == verbatim`。

    没有原文可回查 ⇒ 不可引用（宁可只给 chunk id，也不假装验过）。
    ⚠️ 空 `verbatim` 一律不可引用：`text[0:0] == ""` 恒真，否则空行会被判成「验过」
    （2026-12-06 M3 审查第 7 条；`report()` 那边本来就把空 verbatim 当 problem，两处要对齐）。
    """
    if not row.verbatim:
        return False
    if row.source_span.get("level") != "char":
        return False
    chunk_id = row.payload.get("source_chunk_id")
    text = (source_texts or {}).get(str(chunk_id)) if chunk_id else None
    if text is None:
        return False
    start = row.source_span.get("start")
    end = row.source_span.get("end")
    if not isinstance(start, int) or not isinstance(end, int):
        return False
    return text[start:end] == row.verbatim


def report(rows: list[Row], source_texts: dict[str, str] | None = None) -> dict:
    """C1 报告：problems（硬失败）＋ warnings（可追但不够精确）。

    `source_texts`：chunk_id → 原文。给了就能验 `text[start:end] == verbatim`；
    没给则 char 级只能标 `unverifiable`（不许当成验过）。
    """
    problems: list[dict] = []
    warnings: list[dict] = []
    texts = source_texts or {}
    for index, row in enumerate(rows):
        if not row.verbatim:
            problems.append({"index": index, "table": row.table, "status": "missing_verbatim"})
            continue
        level = row.source_span.get("level", "none")
        if level == "none":
            problems.append({"index": index, "table": row.table, "status": "missing_span"})
            continue
        if level == "chunk":
            warnings.append(
                {
                    "index": index,
                    "level": "chunk",
                    "note": "只有 chunk id：粗粒度，禁止进入逐字引用结果",
                }
            )
            continue
        chunk_id = row.payload.get("source_chunk_id")
        text = texts.get(str(chunk_id)) if chunk_id else None
        if text is None:
            warnings.append({"index": index, "level": "char", "status": "unverifiable",
                             "note": "没有原文可回查，不能算验过"})
            continue
        start = row.source_span.get("start")
        end = row.source_span.get("end")
        if not isinstance(start, int) or not isinstance(end, int) or text[start:end] != row.verbatim:
            problems.append(
                {
                    "index": index,
                    "table": row.table,
                    "status": "span_mismatch",
                    "expected": row.verbatim[:40],
                    "actual": (text[start:end] if isinstance(start, int) and isinstance(end, int) else "")[:40],
                }
            )
    return {"problems": problems, "warnings": warnings}
