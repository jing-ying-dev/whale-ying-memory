"""Exercise the offline examples and CLI exit statuses using the standard library."""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from whale_memory.config import default_config


class PluginCommandTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.base = Path(workspace.name)

    def save(self, name, obj):
        path = self.base / name
        path.write_text(json.dumps(obj), encoding="utf-8")
        return path

    def cli(self, expected, *args):
        proc = subprocess.run(
            [sys.executable, "-S", "-B", "-X", "utf8", "-m", "whale_memory", *args],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(proc.returncode, expected, proc.stderr or proc.stdout)
        return proc.stdout

    def test_fixture_has_offsets_but_no_sources(self):
        path = "tests/fixtures/store_sample.json"
        self.assertIn("警告 300", self.cli(0, "ingest", path))
        hits = self.cli(0, "search", path, "Dianetics author")
        self.assertEqual(hits.count("[不可引用]"), 5)
        self.assertIn("0/300", self.cli(2, "quotable", path))

    def test_quote_requires_the_exact_slice(self):
        quote = "Meet in Room 4."
        rows = self.save("rows.json", [{
            "table": "facts", "source_chunk_id": "note",
            "抽取位置": 5, "quote": {"原文": quote},
        }])
        chunks = self.save("chunks.json", {"note": "Memo\n" + quote})
        search = ("search", rows, "Room", "--source-texts", chunks)
        check = ("quotable", rows, "--source-texts", chunks)
        self.assertIn(quote, self.cli(0, *search))
        self.assertIn("1/1", self.cli(0, *check))
        self.save("chunks.json", {"note": "Memo\nMeet in Room 5."})
        self.assertNotIn(quote, self.cli(0, *search))
        self.assertIn("0/1", self.cli(1, *check))

    def test_gate_exit_zero_has_two_meanings(self):
        self.assertIn("关闭", self.cli(0, "gate"))
        self.cli(2, "gate", self.save("rejected.json", {}))
        stats = dict(corpus_type="notes", numerator=3, denominator=10)
        artifact = self.save("stats.json", stats)
        record = self.save("approved.json", dict(
            **stats, stats_path=str(artifact),
            stats_sha256=hashlib.sha256(artifact.read_bytes()).hexdigest(),
            config_fingerprint=default_config().fingerprint(),
            decided_by="tester", decided_at="2026-12-26", approved_by="reviewer",
        ))
        self.assertIn("允许", self.cli(0, "gate", record))


if __name__ == "__main__":
    unittest.main()
