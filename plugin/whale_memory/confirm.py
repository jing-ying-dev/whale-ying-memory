"""C4：有界确认层 —— 输入**候选列表**，输出**所选 id**；默认机械选最高分。

这条接口存在的意义：多跳缺口的兜底是「人只裁信哪条事实」，不是「人来做多跳」。
所以接口只收候选、只回一个 id —— 没有「让人重写问题」的口子。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Candidate:
    id: str
    score: float


class ConfirmationLayer:
    def __init__(self, chooser: Callable[[list[Candidate]], str] | None = None) -> None:
        self.chooser = chooser or self.highest

    @staticmethod
    def highest(candidates: list[Candidate]) -> str:
        return max(candidates, key=lambda candidate: candidate.score).id

    def choose(self, candidates: list[Candidate]) -> str:
        if not candidates:
            raise ValueError("没有候选可确认（C4：不许空转）")
        chosen = self.chooser(candidates)
        allowed = {candidate.id for candidate in candidates}
        if chosen not in allowed:
            raise ValueError("所选 id 不在候选里：%r" % (chosen,))
        return chosen
