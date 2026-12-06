"""BM25：CJK bigram ＋ ASCII 词，自实现（不依赖 rank_bm25）。

⚠️ 为什么自实现：参考实现的 `_tokenize` 只留 `a-z0-9_-/.`、长度 ≥3 ⇒ **中文整段被切空**，
BM25 通道对中文整体失效（鲸鲸 P797 实测）。这里补 CJK bigram。
⚠️ 报分必须带实现：手搓 BM25 与 rank_bm25 同参数能差 5pp（鲸鲸 P802），换库要重测、要写进报告。
"""

from __future__ import annotations

import math
import re
from collections import Counter

_ASCII = re.compile(r"[a-z0-9_\-/.]+")
_CJK = re.compile(r"[\u4e00-\u9fff]+")


def tokenize(text: str) -> list[str]:
    text = (text or "").lower()
    out = [word for word in _ASCII.findall(text) if len(word) >= 2]
    for run in _CJK.findall(text):
        out.extend(run[i : i + 2] for i in range(max(1, len(run) - 1)))
    return out


class BM25:
    def __init__(self, documents: list[str], k1: float = 1.5, b: float = 0.75) -> None:
        self.docs = [tokenize(document) for document in documents]
        self.n = len(self.docs)
        self.k1 = k1
        self.b = b
        self.avgdl = (sum(len(d) for d in self.docs) / self.n) if self.n else 0.0
        frequencies = Counter()
        for document in self.docs:
            frequencies.update(set(document))
        self.idf = {
            term: math.log(1 + (self.n - count + 0.5) / (count + 0.5))
            for term, count in frequencies.items()
        }
        self.tf = [Counter(document) for document in self.docs]

    def scores(self, query: str) -> list[float]:
        terms = tokenize(query)
        out: list[float] = []
        for index, frequencies in enumerate(self.tf):
            length = len(self.docs[index])
            score = 0.0
            for term in terms:
                count = frequencies.get(term)
                if not count:
                    continue
                idf = self.idf.get(term, 0.0)
                denominator = count + self.k1 * (
                    1 - self.b + self.b * (length / self.avgdl if self.avgdl else 0.0)
                )
                score += idf * count * (self.k1 + 1) / denominator
            out.append(score)
        return out
