"""Offline checks for the archived MemoryAgentBench results."""

import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("summarize_results", ROOT / "scripts/summarize_results.py")
summary = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(summary)


class SummaryTests(unittest.TestCase):
    def test_archive(self):
        report = summary.summarize(summary.RESULTS)
        for group, scores in {
            "gpt_v3": [93, 86, 93, 93, 94, 93],
            "deepseek": [48, 48, 49],
            "gpt": [26, 25, 25],
            "direct": [5, 5, 6],
        }.items():
            self.assertEqual(list(report[group]["hits_out_of_100"].values()), scores)
        self.assertEqual(report["gpt_v3"]["mean_percent"], 92)
        self.assertEqual(report["gpt_v3"]["historical_without_r2_percent"], 93.2)

    def test_reject_inconsistent_records(self):
        source = next((summary.RESULTS / "singlehop-262k").glob("*_r1.json")).read_bytes()
        for mutation, expected in (
            (lambda run: run["data"].pop(), "100 answers"),
            (lambda run: run["data"][1].update(query_id=0), "duplicate"),
            (lambda run: run["agent_config"].update(model="other"), "agent or model"),
            (lambda run: run["averaged_metrics"].update(substring_exact_match=0), "percentage"),
            (lambda run: run["data"][0].update(parsed_output=""), "empty parsed_output"),
            (lambda run: run["metrics"]["substring_exact_match"].__setitem__(0, None), "mismatch"),
        ):
            with self.subTest(expected=expected):
                run = json.loads(source)
                mutation(run)
                with self.assertRaisesRegex(ValueError, expected):
                    summary.check_run(run, "factconsolidation_sh_262k", "gpt_v3", "gpt-4o-mini")

    def test_normalization(self):
        self.assertEqual(summary.normalize("The  U.S.A. and An Isle!"), "usa and isle")

    def test_predictions_checked_even_if_stored_flags_agree(self):
        source = next((summary.RESULTS / "singlehop-262k").glob("*_r1.json")).read_bytes()
        for field in ("output", "parsed_output"):
            run = json.loads(source)
            row = next(r for r in run["data"] if r["substring_exact_match"])
            row[field] = "wrong-prediction"
            with self.assertRaisesRegex(ValueError, f"{field} SubEM mismatch"):
                summary.check_run(run, "factconsolidation_sh_262k", "gpt_v3", "gpt-4o-mini")


if __name__ == "__main__":
    unittest.main()
