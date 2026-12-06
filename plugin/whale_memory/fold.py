"""折叠取最新（supersession）：facts/metrics 按 `_item_key` 保最高 version、丢掉已失效的。

cards / identities 不折叠（它们不是「同一事实的多个版本」）。
照参考实现 `our_system._fold_latest` 的语义，但只作用于归一化后的 Row。
"""

from __future__ import annotations

from .model import Row

FOLDED_TABLES = ("facts", "metrics")


def fold_latest(rows: list[Row]) -> list[Row]:
    latest: dict[str, Row] = {}
    kept: list[Row] = []
    for row in rows:
        if row.table in FOLDED_TABLES and row.key:
            if row.invalidated_at is not None:
                continue
            current = latest.get(row.key)
            if current is None or row.version >= current.version:
                latest[row.key] = row
        else:
            kept.append(row)
    return list(latest.values()) + kept
