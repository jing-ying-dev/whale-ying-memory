"""Offline regression tests for deletion markers in both Memory entry points."""

import sys
import unittest
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "memory"))
sys.path.insert(0, str(ROOT / "plugin"))

import whale_ying
from whale_memory.config import MemoryConfig
from whale_memory.store import MemoryStore


class CardDeletionTests(unittest.TestCase):
    def check_cards(self, cards, word, expected):
        rows = cards + [{"table": "deleted", "object": word}]
        original = deepcopy(rows)
        with self.subTest(entry="plugin", word=word, cards=cards):
            store = MemoryStore(rows, config=MemoryConfig(tables=("cards",), fold=True))
            self.assertEqual([r.payload for r in store.folded()], expected)
            self.assertEqual([r.payload for r in store.rows], original)
        with self.subTest(entry="standalone", word=word, cards=cards):
            self.assertEqual(whale_ying._fold_latest(rows), expected)
            self.assertEqual(rows, original)

    def test_issue_3_and_word_boundaries(self):
        card = {"table": "cards", "action": "pack", "result": "books"}
        for word in ("pens", "action", "result", "table", "cards", "book", "a", "pack books"):
            self.check_cards([card], word, [card])
        for word in ("books", "PACK"):
            self.check_cards([card], word, [])

    def test_metadata_is_not_card_content(self):
        card = {
            "table": "cards", "action": "pack", "result": None,
            "source_chunk_id": "library", "event_id": "box", "op_type": "edit",
            "time_norm": "tomorrow", "quote": {"原文": "books", "source": "desk"},
            "other": {"hidden": "note"}, "target": {"key": "object"},
        }
        for word in ("library", "box", "edit", "tomorrow", "quote", "原文", "source",
                     "desk", "hidden", "note", "object", "null"):
            self.check_cards([card], word, [card])

    def test_real_mentions_in_each_field(self):
        for key in ("agent", "action", "target", "result", "time_raw", "quote", "verbatim", "text"):
            self.check_cards([{"table": "cards", key: "a Table lamp"}], "table", [])
        for key in ("原文", "归一化"):
            card = {"table": "cards", "quote": {key: "搬到北楼"}}
            self.check_cards([card], "北楼", [])
            self.check_cards([card], "楼", [card])

    def test_filter_before_picking_a_version(self):
        first = {"table": "cards", "action": "pack", "result": "books", "agent": "Ada"}
        second = dict(first, agent="Ben", _version=1)
        self.check_cards([first, second], "ben", [first])

    def test_search_only_filters_matching_cards_when_folding(self):
        keep = {"table": "cards", "action": "pack", "result": "books"}
        drop = dict(keep, result="table")
        rows = [keep, drop, {"table": "deleted", "object": "table"}]
        for fold, expected in ((True, [keep]), (False, [keep, drop])):
            store = MemoryStore(rows, config=MemoryConfig(tables=("cards",), fold=fold))
            self.assertEqual([hit.row.payload for hit in store.search("pack")], expected)
