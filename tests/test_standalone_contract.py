"""Check the CLI without reading real credentials or starting inference."""
import contextlib
import io
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from whaleying import standalone as cli


class StandaloneTests(unittest.TestCase):
    def test_dotenv_before_model_selection(self):
        with TemporaryDirectory() as td, patch.dict(os.environ, {}, clear=True):
            base = Path(td)
            (base / ".env").write_text(
                "OPENAI_MODEL=example-model\nOPENAI_BASE_URL=https://example.invalid/v1\n",
                encoding="utf-8")
            with patch.object(cli, "REPO_ROOT", base):
                local = cli.StandaloneAgent()
                self.assertEqual(local.model, "example-model")
                self.assertEqual(local._base_url, "https://example.invalid/v1")
                os.environ["OPENAI_MODEL"] = "process"
                self.assertEqual(cli.StandaloneAgent().model, "process")
                self.assertEqual(cli.StandaloneAgent(answer_model="argument").model, "argument")

    def test_empty_result_does_not_replace_file(self):
        with TemporaryDirectory() as td, patch.object(cli, "StandaloneAgent") as agent:
            output = Path(td) / "store.json"
            output.write_text("keep me", encoding="utf-8")
            agent.return_value.rows = []
            agent.return_value._chunk_seq = 0
            with patch.object(cli.whale_ying, "initialize_our_agent"), \
                    patch.object(cli.whale_ying, "_extract_pending"), \
                    contextlib.redirect_stdout(io.StringIO()) as out, \
                    contextlib.redirect_stderr(io.StringIO()):
                code = cli.main(["ingest", "--doc", __file__, "--out", str(output)])
            self.assertEqual(code, 1)
            self.assertNotIn("store saved", out.getvalue())
            self.assertEqual(output.read_text(encoding="utf-8"), "keep me")

    def test_empty_answer_is_a_failed_run(self):
        with patch.object(cli, "ask", return_value=(" \n", 0, 0)), \
                contextlib.redirect_stdout(io.StringIO()) as out, \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["ask", "--store", "unused", "--question", "q"]), 1)
            self.assertEqual(out.getvalue(), "")

    def test_empty_store_sends_no_question(self):
        with TemporaryDirectory() as td, patch.object(cli, "StandaloneAgent") as agent, \
                contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            store = Path(td) / "empty.json"
            store.write_text("[]", encoding="utf-8")
            with patch.object(cli.whale_ying, "initialize_our_agent"), \
                    patch.object(cli.whale_ying, "_direct_answer", return_value=("wrong", 0, 0)) as chat:
                self.assertEqual(cli.main(["ask", "--store", str(store), "--question", "q"]), 1)
                chat.assert_not_called()
                agent.assert_not_called()

    def test_folded_empty_view_sends_no_question(self):
        with TemporaryDirectory() as td, patch.object(cli, "StandaloneAgent"), \
                patch.object(cli.whale_ying, "initialize_our_agent"), \
                patch.object(cli.whale_ying, "_direct_answer") as chat, \
                contextlib.redirect_stderr(io.StringIO()):
            store = Path(td) / "history.json"
            store.write_text('[{"table":"facts","_item_key":"x","invalidated_at":2}]',
                             encoding="utf-8")
            self.assertEqual(cli.main(["ask", "--store", str(store), "--question", "q"]), 1)
            chat.assert_not_called()

    def test_nonempty_answer_is_forwarded(self):
        with patch.object(cli, "ask", return_value=("UNKNOWN", 1, 1)), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cli.main(["ask", "--store", "unused", "--question", "q"]), 0)
            self.assertEqual(out.getvalue(), "UNKNOWN\n")


if __name__ == "__main__":
    unittest.main()
