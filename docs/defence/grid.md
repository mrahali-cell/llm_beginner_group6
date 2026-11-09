# The marking grid, and the file that proves each row

Project step 5: "for each row, find the file that proves it. A row with no file
is a row with no marks." Walked on 2026-11-09 against `main`.

| Row (weight) | What the teacher looks for | Where it is |
|---|---|---|
| **Evaluation: golden set, judge with its controls** (20) | 30 test cases, none checked by its writer; a rubric of four or more criteria; pairs judged in both orders; the judge calibrated on ten cases scored by us | [`evals/test_cases.csv`](../../evals/test_cases.csv) (30 cases, every one checked by a member who did not write it) · [`evals/rubric.md`](../../evals/rubric.md) (5 criteria) · [`prompts/judge.md`](../../prompts/judge.md) · [`src/evaluate.py`](../../src/evaluate.py) `judge()` line 152, `swap()` line 169, `calibrate()` line 241 · [`evals/human_scores.csv`](../../evals/human_scores.csv) · [`docs/evaluation.md`](../evaluation.md), "The judge" (9/10 within one point) |
| **Prompt study: three strategies on 30 cases** (15) | zero-shot, few-shot and chain-of-thought in `prompts/`, each run on the 30 cases, results in `runs/` and in the report | [`prompts/route_zero_shot.md`](../../prompts/route_zero_shot.md), [`route_few_shot.md`](../../prompts/route_few_shot.md), [`route_cot.md`](../../prompts/route_cot.md) · [`runs/results_*.csv`](../../runs/) · [`docs/evaluation.md`](../evaluation.md), "The table" |
| **Injection guardrails, tested** (15) | `tests/test_guardrails.py` passing under pytest, each attack run several times, asserting on what is sent | [`tests/test_guardrails.py`](../../tests/test_guardrails.py) (5 attacks × 3 strategies × 3 runs, asserts on `to_send()`) · [`evals/injection_test.csv`](../../evals/injection_test.csv) · [`docs/evaluation.md`](../evaluation.md), "Injection guardrails" (15 passed) |
| **Git history** (15) | every member committing, every change through a reviewed pull request, four decision records | PRs #1 to #7 on GitHub · both members in `git log` · [`docs/decisions/`](../decisions/) 0001 (Manel), 0002 (Soumaya), 0003 (both), 0004 (Soumaya), 0005 (Manel). One commit (`d85ba5f`) went to `main` without a PR; its format error was fixed and reviewed in PR #7. |
| **API integration with error handling** (10) | `src/llm.py`: one retry layer, transient errors only, validated output, stop reason checked | [`src/llm.py`](../../src/llm.py): `NETWORK_RETRIES` line 50 (the SDK's single retry layer), `MAX_REPROMPTS` line 49, `finish_reason` checked line 195, validation in `ask_json()` line 166 · [`src/schema.py`](../../src/schema.py) validators lines 42 and 49 · [`docs/decisions/0002`](../decisions/0002-structured-output-and-retries.md) |
| **Failure-mode analysis** (10) | every wrong case read by a person and grouped by cause, one example of each spelled out | [`docs/evaluation.md`](../evaluation.md), "Failure modes": 5 causes, one example each. **Still to do:** the groups are marked as drafted with AI; a member must confirm them. |
| **Cost per 1,000 calls** (10) | from measured tokens, input and output at their own prices | [`docs/evaluation.md`](../evaluation.md), "Cost per 1,000 calls" · `cost_usd()` in [`src/llm.py`](../../src/llm.py) line 102 · every call in [`runs/calls.csv`](../../runs/calls.csv) |
| **Deployment recommendation** (5) | two sentences in `docs/evaluation.md`: the strategy and model, and the numbers they rest on | [`docs/evaluation.md`](../evaluation.md), "Recommendation" · repeated in [`docs/component.md`](../component.md) |

## The eight patterns, and where the repository shows them

A defence question may ask where. From the defence checklist.

| # | Pattern | Where |
|---|---|---|
| 1 | Count tokens, not words | cost per 1,000 calls from measured tokens: `runs/results_*.csv`, `docs/evaluation.md` |
| 2 | Measure a prompt on a test set before you trust it | the three strategies on the 30 cases |
| 3 | Keys in the environment, versions pinned, one retry layer, transient errors only | `README.md` (key note), `requirements.txt` (pinned), `src/llm.py` line 50 |
| 4 | The API guarantees the shape; your code checks the rules | `src/schema.py` (Literal labels, confidence range, second choice rules) |
| 5 | Answer only from retrieved passages, cite them, check the citations | not applicable: no retrieval, and why, in `docs/decisions/0003-retrieval.md` |
| 6 | Nothing retrieved is an instruction | `tests/test_guardrails.py`; `to_send()` forwards the routing fields only |
| 7 | Score against a golden set a person checked, and measure your judge | `evals/test_cases.csv`, `src/evaluate.py`, `evals/human_scores.csv` |
| 8 | Choose on the Pareto front of quality, cost and latency | `docs/evaluation.md`, "The table" and "Recommendation" |
