# 0004: Score labels by exact match, check them with a Haiku 5.5 judge, and choose the strategy on the Pareto front

- **Status:** proposed (the strategy is chosen once the run is in)
- **Date:** 2026-11-09
- **Author:** Soumaya Ataoui
- **Lesson:** L04

## Context

Until L03 our classifier was judged on ten cases read by eye, all passing. L04
asks for a measurement we can defend: 30 checked cases, three prompting
strategies side by side on quality, cost and latency, and a judge whose biases
we control. Three choices had to be made: how to score, which judge, and which
strategy to deploy.

## Options considered

**Scorers**

| Option | For | Against |
|---|---|---|
| Exact match on the label (with the second acceptable label) | No model, free, deterministic; a label is either the right team or not | Cannot see whether the fallback, the confidence or the reasoning are any good |
| A model as judge only | Scores everything in one place | Costs money, varies between runs, and has its own biases; pointless for what exact match already decides |
| **Both: exact match for the headline, the judge for the rest** | Each scores what it can | Two numbers to explain |

**Judge model**

| Option | For | Against |
|---|---|---|
| gpt-4o-mini (the component's own model) | Cheapest to set up | Grades its own model's work: self-preference |
| **anthropic/claude-haiku-5.5** | A different vendor and model; $0.10 / $0.50 per million tokens, so judging every answer costs about a cent | A small model: it must be calibrated before we trust it |
| anthropic/claude-sonnet-5.5 | Stronger | 20 times the price; kept as a control if Haiku's agreement with us is poor |

## Criteria

- **Scorer:** decides right/wrong without a model wherever it can; the judge
  only scores what a field check cannot.
- **Judge:** not the component's model; agreement with our ten hand-scored
  cases (`python -m src.evaluate calibrate`); a preference counts only if it
  survives the swap.
- **Strategy:** right answers out of 30, cost per 1,000 calls, median and
  p90 latency; choose on the Pareto front, and treat any difference of one or
  two cases (3-7 points) as noise.

## Decision

Exact match on the label is the headline score; `claude-haiku-5.5` judges the
five rubric criteria, calibrated on ten cases two of us scored by hand, and
compares strategies only in both orders.

**Strategy deployed: zero-shot, `openai/gpt-4o-mini`.** On 2026-11-09 it got
21/30 right (few-shot 21, chain-of-thought 18) at $0.092 per 1,000 calls
(few-shot $0.159, CoT $0.152) and a 1.3 s median (CoT 3.5 s): the only strategy
on the Pareto front. Full figures in `docs/evaluation.md`.

The judge's pairwise preference was *not* used to choose: on the 23 pairs where
both strategies gave the same label, it still preferred the answer with
reasoning 19 times.

## Consequences

- **Easier:** the label score is free and repeatable, so a prompt change can be
  measured on the 30 cases before it is merged.
- **Harder:** the judge's numbers are only as good as its calibration; if it
  agrees with us on fewer than 8 of 10 cases, we report exact match alone and
  rerun the judge with Sonnet 5.5.
- **Watch:** prices change (`src/llm.PRICES`, checked 2026-11-09), and the 30
  cases over-represent hard tickets, so the error rate is not the error rate on
  an ordinary day.
