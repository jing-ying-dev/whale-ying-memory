# Contributors

## Author

- **Huang Jianying** ([@jing-ying-dev](https://github.com/jing-ying-dev)) — design, implementation, evaluation, documentation.

## AI collaborators

Huang Jianying directs the project and decides which changes to accept.

- **DeepSeek** (`deepseek-chat` / `deepseek-flash`) contributed to design discussions,
  implementation and documentation. DeepSeek also served as the primary evaluation baseline.

### Maintenance from 2026-12-24 to 2026-12-26 (UTC+8)

- **ChatGPT (GPT)** helped define the scope of the retrieval toolkit, review archived scores
  and explain when to keep historical records available.
- **OpenAI Codex** helped fix index reuse after a store changes, repair the standalone wheel
  and add regression tests for empty results and command-line failures.

The dates cover this maintenance round. Earlier benchmark entries for GPT-4o-mini
record its answers to evaluation questions.

> GitHub's contributor sidebar only counts commit authors whose email is linked to an account, so AI
> collaborators do not appear there automatically. They are listed in this file instead.

## Outside review

- Multiple rounds of external review (referenced in the records as `P8xx`): catching and tightening
  field shapes, signs, and evaluation criteria.

## How to contribute

- **Any reported number must state three things**: folding policy (`none` / `latest` / `P2`), before
  or after folding, and the corpus name.
- **Any retrieval score must state its implementation**: k1 / b / tokenizer / CJK handling — otherwise
  the score is not comparable.
- Change gates live in each repository's `check_spec.py` and `docs/`. If unsure, open an issue and
  state the criterion before changing code.
