# 0004: Score labels by exact match, check them with a Haiku 5.5 judge, and deploy zero-shot

- **Status:** accepted
- **Date:** 2026-11-09
- **Author:** Soumaya Ataoui (written with AI assistance, Claude, from the group's results)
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
| **anthropic/claude-haiku-5.5** | A different vendor and model; $0.10 / $0.50 per million tokens | A small model: it must be calibrated before we trust it |
| anthropic/claude-sonnet-5.5 | Stronger | 20 times the price; kept as a control if Haiku's agreement with us is poor |

**Strategy**

| Option | Right / 30 | Cost per 1,000 calls | Median latency |
|---|---|---|---|
| **Zero-shot** | 21 | $0.092 | 1.3 s |
| Few-shot | 21 | $0.159 | 1.4 s |
| Chain-of-thought | 18 | $0.152 | 3.5 s |

`openai/gpt-4o-mini`, temperature 0, `evals/test_cases.csv`, 2026-11-09.

## Criteria

- **Scorer:** decide right or wrong without a model wherever possible; use the
  judge only for what a label check cannot see.
- **Judge:** not the component's own model; agrees with a person on at least
  8 of 10 hand-scored cases; a preference counts only if it survives the swap.
- **Strategy:** right answers, cost per 1,000 calls and latency together, on
  the Pareto front; a difference of one or two cases (3 to 7 points) is noise
  on 30 cases.

## Decision

**1. Why we score the label without a model.** Our component returns one of
eight labels, so a right answer is simply the expected label (or the second
acceptable one). Exact match decides that for free, the same way every time,
and with no bias. What it cannot see is everything around the label: whether
the fallback team is useful, whether the confidence is honest, whether the
reasoning comes from the ticket. That is the only thing we ask the judge.

**2. Why the judge is a different model.** A model grading its own answers
tends to prefer them, so the judge must not be gpt-4o-mini. We chose
`claude-haiku-5.5`: another vendor, and cheap enough to grade every answer
(about $0.33 per 1,000 verdicts). Because it is a small model, we only trusted
it after calibration: on the ten answers Soumaya scored by hand, it was within
one point of her on 9 of 10 and made the same right/wrong call on 8 of 10.
That meets our bar of 8, so we did not need Sonnet 5.5.

**3. What the swap showed.** We judged every pair of answers twice, once in
each order, and counted a preference only when it held both times. Only one of
30 pairs was decided by position. But the swap revealed a bias it cannot
remove: when two answers had the same label, the judge still preferred the one
with reasoning 19 times out of 23. When the labels differed, it chose the right
one 7 times out of 7. So the judge prefers longer answers, and we did not use
its pairwise preference to choose the strategy.

**4. Why zero-shot rather than few-shot.** Both got 21 of 30 right. Few-shot
had 2 more on the expected label alone, but two cases are 6.7 points, which 30
cases cannot tell apart from chance. Few-shot costs 1.7 times as much ($0.159
against $0.092 per 1,000 calls), because its eight examples almost double the
input tokens. Zero-shot is the only strategy that no other beats on right
answers, cost and latency at once, so **we deploy zero-shot with
`openai/gpt-4o-mini`**. Chain-of-thought was 2.6 times slower and got 3 fewer
right.

## What would change our mind

- **Few-shot pulls ahead on more cases.** If, on all 120 golden tickets,
  few-shot is right on clearly more tickets than zero-shot (well beyond one or
  two cases), the extra $0.07 per 1,000 calls is worth paying.
- **A better prompt fixes our main failure.** Most errors are tickets the
  course routes to `other` (products outside beauty, review comments, spam).
  A new prompt version that defines `other` and the account-holder case is the
  next thing to measure, against the same 30 cases.
- **The judge loses our trust.** If a second member's hand scores agree with
  it on fewer than 8 of 10, we report exact match alone and rerun the judge
  with Sonnet 5.5.

## Consequences

- **Easier:** the label score is free and repeatable, so a prompt change can be
  measured on the 30 cases before it is merged.
- **Harder:** the judge was calibrated by one member only; its agreement with
  a second person is not measured yet.
- **Watch:** prices change (`src/llm.PRICES`, checked 2026-11-09). The 30
  cases give 30% errors and the full 120 gave 32% with the same prompt, but 20
  of the 30 come from those 120, so the two figures are not independent.
