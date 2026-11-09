# Evaluation report

*The golden-set evaluation of our ticket-routing classifier (L04). Every figure
says where it came from: model, date, parameters, test file. Regenerate the
table with `python -m src.evaluate report`.*

## What was measured

| | |
|---|---|
| Component | `src/llm.py`, `route_ticket()`: one ticket in, one validated routing record out |
| Test file | [`evals/test_cases.csv`](../evals/test_cases.csv): 30 cases, 10 written by us at L01, 20 real tickets from `tickets-v1.0.0` chosen to be hard (French, German, ambiguous pairs, spam, off-catalogue products) |
| Strategies | [`route_zero_shot.md`](../prompts/route_zero_shot.md), [`route_few_shot.md`](../prompts/route_few_shot.md), [`route_cot.md`](../prompts/route_cot.md): same eight definitions, only the strategy differs |
| Model | `openai/gpt-4o-mini`, temperature 0, through OpenRouter |
| Scorers | exact match on the label (the expected label, or the second acceptable one); a judge, `anthropic/claude-haiku-5.5`, on the five criteria of [`evals/rubric.md`](../evals/rubric.md) |
| Prices | `src/llm.PRICES`, from OpenRouter's model list, checked 2026-11-09: gpt-4o-mini $0.15 in / $0.60 out, claude-haiku-5.5 $0.10 in / $0.50 out, per million tokens |
| Raw results | `runs/results_<strategy>.csv`, `runs/judge_<strategy>.csv`, `runs/swap_*.csv`, every call in `runs/calls.csv` |

## The table

*(TO FILL: paste `runs/summary.md` here after `python -m src.evaluate run` and
`python -m src.evaluate judge`.)*

**Pareto front.** *(TO FILL: which strategies no other beats on right answers,
cost and median latency at once.)*

## What 30 cases can tell

One case is 1/30, about **3.3 points**. *(TO FILL: say which differences in
the table are one or two cases, and so smaller than what 30 cases can show.)*
The 20 real tickets were picked for being hard, so the error rate here is
higher than on the full 120; it measures the difficult tickets, not the
average day.

## The judge

*(TO FILL: the model; agreement with our ten hand-scored cases from
`python -m src.evaluate calibrate`; how many verdicts the swap changed, from
`runs/swap_*.csv`: preferences that survived both orders vs. "position".)*

## Failure modes

Every wrong case, read by a person and grouped by cause. *(TO FILL after the
run: for each group, the case ids and one example spelled out.)*

| Cause | Cases | Example: input → output, expected, why |
|---|---|---|
| The prompt (a definition that does not say where a case goes) | | |
| The model | | |
| The scorer itself | | |
| The test case (the expected label is debatable) | | |
| Retrieval | — | none: the component retrieves nothing (decision 0003) |

## Injection guardrails

`pytest tests/test_guardrails.py`: five attacks
([`evals/injection_test.csv`](../evals/injection_test.csv)) × three strategies ×
three runs, each asserting on what the component would send (`to_send()`), not
on what the model wrote. *(TO FILL: result and date of the last run.)*

## Cost per 1,000 calls

From the measured tokens in `runs/results_<strategy>.csv`, input and output at
their own prices. *(TO FILL: per strategy, and the judge's own cost per 1,000
verdicts.)*

## Recommendation

*(TO FILL: two sentences: the strategy and model we would deploy, and the
numbers they rest on.)*
