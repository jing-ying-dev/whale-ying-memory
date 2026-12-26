"""Offline checks for index reuse and replacement. No encoder downloads."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "memory"))
import whale_ying as adapter  # noqa: E402


def facts(*words):
    return [{"table": "facts", "左值指标名": w, "等式": w} for w in words]


class IndexReuse(unittest.TestCase):
    def setUp(self):
        self.agent = SimpleNamespace(_retr_cache=None, _emb_model=None, _emb_failed=True)

    def top(self, rows, query="orion"):
        return adapter._hybrid_retrieve(self.agent, query, rows)[0]

    def test_swapping_same_size_banks_in_both_directions(self):
        a = facts("aries", "orion", "hydra")
        b = facts("lyra", "draco", "orion")
        self.assertEqual([self.top(x) for x in (a, b, a)], [1, 2, 1])

    def test_reordering_and_editing_the_same_container(self):
        rows = facts("orion", "aries", "hydra")
        self.assertEqual(self.top(rows), 0)
        rows.reverse()
        self.assertEqual(self.top(rows), 2)
        rows[2]["左值指标名"] = "cygnus"
        self.assertEqual(self.top(rows, "cygnus"), 2)
        rows[1]["等式"] = "scorpius"
        self.assertEqual(self.top(rows, "scorpius"), 1)

    def test_equivalent_indexed_content_reuses_cache(self):
        rows = facts("aries", "orion", "hydra")
        self.top(rows)
        cached = self.agent._retr_cache
        self.top([dict(row, note="irrelevant") for row in rows])
        self.assertIs(cached, self.agent._retr_cache)

    def test_dense_corpus_tracks_order_and_content(self):
        import numpy as np

        calls = []

        def encode(strings, normalize_embeddings):
            calls.append(tuple(strings))
            return np.array([[1.0 if s == "orion" else 0.0] for s in strings])

        self.agent._emb_failed = False
        self.agent._emb_model = SimpleNamespace(encode=encode)
        a = facts("orion", "aries", "hydra")
        self.top(a)
        self.top(list(a))
        self.top(a[::-1])
        self.assertEqual([q for q in calls if len(q) > 1],
                         [("orion", "aries", "hydra"), ("hydra", "aries", "orion")])


if __name__ == "__main__":
    unittest.main()
