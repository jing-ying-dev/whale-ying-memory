"""Offline checks covering lexical search and quote verification."""
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
sys.path.insert(0, str(EXAMPLES))
import offline_retrieval as demo
import four_tables


class OfflineRetrievalTests(unittest.TestCase):
    def run_cli(self, *args):
        # Isolated mode and no site-packages keep the example dependency-free.
        return subprocess.run(
            [sys.executable, "-I", "-S", "-B", "-X", "utf8",
             str(EXAMPLES / "offline_retrieval.py"), *args],
            text=True, encoding="utf-8", capture_output=True,
        )

    def test_default_sample(self):
        run = self.run_cli()
        self.assertEqual(run.returncode, 0, run.stderr)
        hit = json.loads(run.stdout)
        self.assertTrue(hit["quotable"])
        self.assertEqual(hit["quote"], "The telescope is in room 12.")
        self.assertEqual(demo.SAMPLE[hit["start"]:hit["end"]], hit["quote"])

    def test_custom_source_preserves_line_endings_and_spaces(self):
        text = "First line.\r\n\r\n  望远镜放在柜子里。  \r\n"
        with TemporaryDirectory() as folder:
            path = Path(folder) / "local notes.txt"
            path.write_bytes(text.encode("utf-8"))
            run = self.run_cli("--file", str(path), "--query", "望远镜")
        self.assertEqual(run.returncode, 0, run.stderr)
        hit = json.loads(run.stdout)
        self.assertEqual(hit["source"], str(path))
        self.assertEqual(hit["quote"], "  望远镜放在柜子里。  ")
        self.assertEqual(text[hit["start"]:hit["end"]], hit["quote"])

    def test_unverified_hits_only_show_a_locator(self):
        run = self.run_cli("--hint-only")
        self.assertEqual(run.returncode, 0, run.stderr)
        hint = json.loads(run.stdout)
        self.assertFalse(hint["quotable"])
        self.assertEqual(set(hint), {"source", "start", "end", "quotable"})
        store = demo.index_text(demo.SAMPLE, "sample")
        changed = {"sample": demo.SAMPLE.replace("12", "99")}
        self.assertEqual(demo.lookup(store, "telescope", changed), hint)

    def test_prepared_rows_preserve_both_locations_and_cover_all_tables(self):
        store = four_tables.example_store()
        matches = [
            hit
            for query in ("telescope", "aperture", "cleaned", "North")
            for hit in store.search(query, source_texts={"log": four_tables.NOTE})
            if hit.score > 0
        ]
        self.assertEqual([h.row.table for h in matches],
                         ["facts", "facts", "metrics", "cards", "identities"])
        self.assertTrue(all(h.quotable for h in matches))
        self.assertEqual([h.row.conflict for h in matches],
                         [True, True, False, False, False])
        self.assertEqual({h.row.invalidated_at for h in matches[:2]}, {2, None})

    def test_no_evidence_for_unmatched_query_or_empty_text(self):
        run = self.run_cli("--query", "absentword")
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertIsNone(json.loads(run.stdout))
        self.assertIsNone(demo.lookup(demo.index_text("\n", "empty"), "telescope", None))


if __name__ == "__main__":
    unittest.main()
