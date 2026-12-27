"""P2 filtering for the plugin.

Apply explicit card deletions first. Keep the highest version for each
(table, rendered text) signature. Different sources may share a signature.
For keyed facts and metrics, mark surviving alternatives as conflicts.
This view does not resolve which version is true at a given time.
"""

from __future__ import annotations

import re

from .model import Row

FOLDED_TABLES = ("facts", "metrics")   # 只用于「同键多值 → 标 conflict」的判定


def _sig(row: Row) -> tuple[str, str]:
    """Use the displayed body, falling back to source text for raw rows."""
    return (row.table, row.text or row.verbatim or str(row.payload.get("text") or ""))


def _mentions(blob: str, obj: str) -> bool:
    """deleted 的 object 是不是**作为一个词**出现在这一行里。

    ⚠️ 旧写法是裸子串：`object="a"` 会命中几乎所有 card（M3 审查第 4 条）。
    ASCII 走词边界；CJK 没有词边界，仍用子串但要求长度 ≥2，避免单字误伤。
    """
    if not obj:
        return False
    if re.fullmatch(r"[0-9a-z_\-./ ]+", obj):
        return re.search(r"(?<![0-9a-z_\-./])%s(?![0-9a-z_\-./])" % re.escape(obj), blob) is not None
    return len(obj) >= 2 and obj in blob


def _card_values(card):
    """Match one content string at a time, excluding keys, IDs and other metadata."""
    for field in ("agent", "action", "target", "result", "time_raw", "verbatim", "text"):
        value = card.get(field)
        if isinstance(value, str) and value:
            yield value.lower()
    quote = card.get("quote")
    if isinstance(quote, str):
        yield quote.lower()
    elif isinstance(quote, dict):
        for field in ("原文", "归一化"):
            value = quote.get(field)
            if isinstance(value, str) and value:
                yield value.lower()


def fold_latest(rows: list[Row]) -> list[Row]:
    # `deleted` 表 → 排除对应 cards 行（与 `our_system._fold_latest` 同一口径；
    # 2026-12-06 之前插件这边**漏了**这段，两个入口对同一份库给出不同答案）
    deleted_objs = set()
    for row in rows:
        if row.table == "deleted":
            obj = row.payload.get("object")
            if obj:
                deleted_objs.add(str(obj).lower())

    picked: dict[tuple[str, str], Row] = {}
    order: list[tuple[str, str]] = []
    for row in rows:
        if row.table == "deleted":
            continue
        if row.table == "cards" and deleted_objs:
            if any(_mentions(value, obj) for value in _card_values(row.payload) for obj in deleted_objs):
                continue
        key = _sig(row)
        old = picked.get(key)
        if old is None:
            picked[key] = row
            order.append(key)
        elif row.version >= old.version:
            picked[key] = row

    folded = [picked[key] for key in order]

    values: dict[str, set[tuple[str, str]]] = {}
    for row in folded:
        if row.table in FOLDED_TABLES and row.key:
            values.setdefault(row.key, set()).add(_sig(row))
    for row in folded:
        # 先清掉上一次折叠留下的标记（同一批 Row 被折两次时，旧 True 会粘住）
        row.conflict = False
        if row.table in FOLDED_TABLES and row.key and len(values.get(row.key, ())) > 1:
            row.conflict = True

    return folded
