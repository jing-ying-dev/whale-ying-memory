"""折叠 = **只去逐字重复**，不按版本/时间删行（P2，2026-12-06 养鱼人拍）。

⚠️ 语义变更（旧版是「按时间有效性折叠取最新、invalidated_at 非空就丢」）：
旧策略在事实冲突语料上会**系统性删掉真值** —— 实测同一份 262k store：折叠后金标在库
90/100，不折叠 100/100，而覆盖@10 两者都是 15 ⇒ 删行零收益、白丢 10% 金标
（流水 1205-25 / 1206-4 / 1206-5，脚本 `tmp\fold_policy_ab.py`）。

现做法与 VersionRAG（arXiv 2510.08109）/ bitemporal 一致：
**版本留在库里（存储层不做真值判断），判真、判新放到检索与作答侧。**

- 逐字重复（同 table + 同 verbatim + 同 text）只保留 `version` 最新的一份；
- 同键多值**不删**，只标 `conflict = True`，让下游知道这条有争议；
- cards / identities 与 facts 一样只去重复（它们不是「同一事实的多个版本」，本来就没折叠）。
"""

from __future__ import annotations

import json
import re

from .model import Row

FOLDED_TABLES = ("facts", "metrics")   # 只用于「同键多值 → 标 conflict」的判定


def _sig(row: Row) -> tuple[str, str]:
    """内容指纹：同内容才算重复。

    ⚠️ 用 `text or verbatim or payload["text"]`，与 `our_system._row_sig` 同口径：
    facts 取 `等式`、raw 取原文（raw 的 `text_of` 是空串，必须回落到 `verbatim`；
    只有裸 `text` 字段的 raw 行再回落到 payload）——**不把 quote 原文算进指纹**（那是出处）。
    2026-12-06 M3 审查抓到的分叉：只有 `text` 的 raw 行，旧写法在插件侧得到空串（全塌成一行）。
    """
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
            blob = json.dumps(row.payload, ensure_ascii=False, default=str).lower()
            if any(_mentions(blob, obj) for obj in deleted_objs):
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
