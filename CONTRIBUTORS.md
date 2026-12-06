# Contributors

## Author

- **Huang Jianying** ([@jing-ying-dev](https://github.com/jing-ying-dev)) — design, implementation, evaluation, documentation.

## AI collaborators

This project was built by a human and models working together. The models were not passive tools:
they took part in design discussions and in drafting and reviewing code and documentation, and they
served as baselines in the evaluation.

- **DeepSeek** (`deepseek-chat` / `deepseek-flash`) — collaborative implementation and documentation;
  the primary baseline model in this project's evaluation.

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
