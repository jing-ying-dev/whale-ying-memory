"""Check the archived MemoryAgentBench SubEM results without model calls."""

import argparse
import json
import re
import string
from pathlib import Path
from statistics import mean

RESULTS = Path(__file__).resolve().parents[1] / "results"
METRIC = "substring_exact_match"
# Directory, subset, filename group, run count, answer model.
GROUPS = (
    ("singlehop-262k", "sh", "gpt_v3", 6, "gpt-4o-mini"),
    ("multihop-262k", "mh", "deepseek", 3, "deepseek-flash"),
    ("multihop-262k", "mh", "gpt", 3, "gpt-4o-mini"),
    ("multihop-262k", "mh", "direct", 3, "deepseek-flash"),
)
DELETE_PUNCT = str.maketrans("", "", string.punctuation)


def normalize(text):
    text = text.lower().translate(DELETE_PUNCT)
    return " ".join(re.sub(r"\b(a|an|the)\b", " ", text).split())


def check_run(run, subset, group, model):
    dataset = run["dataset_config"]
    agent = run["agent_config"]
    name = "Long_context_agent_deepseek-flash" if group == "direct" else "Agentic_memory_our_system"
    if (dataset["dataset"], dataset["sub_dataset"]) != ("Conflict_Resolution", subset):
        raise ValueError("unexpected dataset or subset")
    if (agent["agent_name"], agent["model"]) != (name, model):
        raise ValueError("agent or model does not match the filename")

    rows, flags = run["data"], run["metrics"][METRIC]
    if len(rows) != 100 or len(flags) != 100:
        raise ValueError("expected 100 answers and 100 metric flags")
    for index, row in enumerate(rows):
        if type(row["query_id"]) is not int or row["query_id"] != index or row["qa_pair_id"] != f"{subset}_no{index}":
            raise ValueError(f"missing, duplicate or reordered question at index {index}")
        if not row["query"].strip():
            raise ValueError(f"empty question at index {index}")
        # This archive contains one reference per answer. Reject other schemas.
        answers = row["answer"]
        if not isinstance(answers, list) or len(answers) != 1:
            raise ValueError(f"expected one nonempty reference at index {index}")
        gold = normalize(answers[0])
        if not gold:
            raise ValueError(f"empty normalized reference at index {index}")
        for field in ("output", "parsed_output"):
            if not row[field].strip():
                raise ValueError(f"empty {field} at index {index}")
            hit = gold in normalize(row[field])
            if hit is not row[METRIC] or hit is not flags[index]:
                raise ValueError(f"{field} SubEM mismatch at index {index}")
    hits = sum(flags)
    if run["averaged_metrics"][METRIC] != 100 * hits / len(rows):
        raise ValueError("stored SubEM percentage disagrees with the item flags")
    return hits


def summarize(results):
    report, references, prompts = {}, {}, {}
    for directory, task, group, count, model in GROUPS:
        subset = f"factconsolidation_{task}_262k"
        prefix = f"{subset}_unknown_in300000_size10_shots0_max_samples1_results_{group}"
        runs = {}
        for i in range(1, count + 1):
            path = results / directory / f"{prefix}_r{i}.json"
            try:
                run = json.loads(path.read_text(encoding="utf-8"))
                runs[f"r{i}"] = check_run(run, subset, group, model)
                gold = [row["answer"] for row in run["data"]]
                queries = [row["query"] for row in run["data"]]
                if gold != references.setdefault(task, gold):
                    raise ValueError("reference answers changed within the task")
                # The direct reader uses a different prompt wrapper.
                key = (task, group == "direct")
                if queries != prompts.setdefault(key, queries):
                    raise ValueError("question text changed within a prompt family")
            except (KeyError, AttributeError, TypeError, ValueError) as error:
                raise ValueError(f"{path.name}: {error}") from error
        report[group] = {"hits_out_of_100": runs, "mean_percent": mean(runs.values())}
        if group == "gpt_v3":
            report[group]["historical_without_r2_percent"] = mean(
                value for key, value in runs.items() if key != "r2"
            )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=RESULTS,
                        help="Root containing the two archived result directories")
    parser.add_argument("--json", action="store_true", help="Print a JSON summary")
    args = parser.parse_args()
    try:
        report = summarize(args.results_dir)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if args.json:
        print(json.dumps(report, indent=2))
        return
    print("SubEM checked on both saved answer fields, 100 questions per run")
    for group, stats in report.items():
        scores = " / ".join(str(v) for v in stats["hits_out_of_100"].values())
        task = "single-hop" if group == "gpt_v3" else "multi-hop"
        print(f"{task} {group}: {scores} -> {stats['mean_percent']:.1f}%")
        if group == "gpt_v3":
            print(f"  Historical subset without r2: {stats['historical_without_r2_percent']:.1f}%")


if __name__ == "__main__":
    main()
