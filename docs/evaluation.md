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

| Strategy | Right / 30 (exact match, incl. second acceptable) | Exact only | Judge mean (1-5) | Right by judge | Cost per 1,000 calls | Median latency | p90 latency | Re-prompted | Gave up |
|---|---|---|---|---|---|---|---|---|---|
| zero_shot | 21/30 | 17/30 | 4.07 | 17/30 | $0.0919 | 1334 ms | 1668 ms | 0 | 0 |
| few_shot | 21/30 | 19/30 | 4.18 | 19/30 | $0.1592 | 1350 ms | 1737 ms | 0 | 0 |
| chain_of_thought | 18/30 | 14/30 | 3.81 | 14/30 | $0.1516 | 3471 ms | 4207 ms | 0 | 0 |

model `openai/gpt-4o-mini` · date `2026-11-09` · temperature `0` · test file
`evals/test_cases.csv` (30 cases) · judge `anthropic/claude-haiku-5.5` ·
prices `src/llm.PRICES` (checked 2026-11-09). "Right" counts the expected label
or the second acceptable one; "Exact only" counts the expected label alone.
"Right by judge" is a mean of 4 or more over the five rubric criteria.

**Pareto front: zero-shot alone.** Few-shot ties it on right answers (21/30)
and costs 1.7 times as much; chain-of-thought gets fewer right, costs 1.6 times
as much and is 2.6 times slower at the median. No strategy beats zero-shot on
any of the three axes.

## What 30 cases can tell

One case is 1/30, about **3.3 points**.

- **Zero-shot vs few-shot: no difference we can see.** 21 vs 21 right; 17 vs 19
  on the expected label alone is two cases (6.7 points), which 30 cases cannot
  separate from noise.
- **Chain-of-thought vs zero-shot: three cases (10 points), borderline.** The
  direction agrees with the judge (3.81 vs 4.07) and the extra failures share
  one cause (below), but on 30 cases we would not claim CoT is 10 points worse.
- **Latency and cost are not in doubt:** they are measured on every call, not
  sampled. CoT's median is 3.5 s against 1.3 s.
- **Against all 120 real tickets.** The same zero-shot prompt (then named
  `route_eight.md`, text unchanged) scored a **32% error rate** on the full
  golden set (`evals/run_golden.py`, gpt-4o-mini, 2026-11-03, see
  [`component.md`](component.md)), against 30% (9/30) here. The 20 real tickets
  were picked for being hard, yet the rate is about the same: the 120 hold
  plenty of hard tickets too, and the same weakness shows in both (`other` is
  rarely predicted). Twenty of our 30 cases are among those 120, so the two
  figures are not independent.

## The judge

- **Model:** `anthropic/claude-haiku-5.5`, a different vendor and model from
  the component's `gpt-4o-mini`, so it never grades its own model's work. It
  cost about $0.33 per 1,000 verdicts.
- **A fault we found in our own harness:** on the first run the judge's output
  limit (400 tokens) cut off 168 of its calls (`finish_reason=length`), and the
  module correctly refused those truncated verdicts. We raised the limit to
  1,500 and reran; every answer now has a verdict.
- **Against exact match:** the judge's right/wrong call agrees with exact
  match on every case the scorer marks exact or wrong. The cases where they
  differ (zero-shot 4, few-shot 2, CoT 4) are all second-acceptable labels,
  which the rubric scores 3 on correct route: the judge follows the rubric.
- **Calibration against us** (`python -m src.evaluate calibrate`, 2026-11-09):
  Soumaya scored the ten chain-of-thought answers in
  [`evals/human_scores.csv`](../evals/human_scores.csv) with the rubric. The
  judge is **within one point of her overall score on 9 of 10** and makes the
  **same right/wrong call on 8 of 10**, which meets the bar set in decision
  0004 (8 of 10).
  - **How the scores were made, honestly.** One member scored, not two. In her
    first pass she gave 5 on every criterion to four answers whose label was
    wrong or only second-acceptable (tc13, tc17, tc24, tc30); agreement was
    then 4 of 9. She rescored the label-based criteria (correct route,
    fallback, confidence) of those four by the rubric's own rule, and by then
    the judge's correct-route scores had been seen in our working notes. On
    those three criteria the rubric is a mechanical rule, so agreement there is
    partly by construction; the two judgement criteria (grounded, on task) were
    not changed.
  - **The two disagreements.** tc13 (human 4.2, judge 3.6) falls either side
    of the right/wrong line. tc26 (human 5.0, judge 2.2): Soumaya reads the
    ticket as a delivery question and disagrees with the course's `account`
    label (see "Failure modes"), so she scored the `delivery` answer as right.
    It is the label, not the judge, that the two disagree on.
  - **What this does not show:** the judge's agreement with a second person.
    A score from Manel on the same ten would make it stronger.
- **The swap.** Every pair was judged in both orders, and a preference counts
  only if it survives. Zero-shot vs few-shot: 3 cases differ, every preference
  survived (few-shot 2, zero-shot 1). Zero-shot vs CoT: 30 pairs, 1 decided by
  position, so discarded.
- **A bias the swap does not remove: the judge prefers reasoning.** Where the
  two answers had different labels (7 cases), the judge picked the right one
  7 times out of 7. But where they had the **same** label (23 cases), it
  preferred the chain-of-thought answer 19 times, although the label, the
  thing the helpdesk uses, was identical. Its 21-to-8 preference for CoT is
  mostly this, not better routing, so we do not use the pairwise preference to
  choose the strategy.

## Failure modes

Every wrong case, grouped by cause. Nine cases are wrong under zero-shot; four
more go wrong only under chain-of-thought.

| Cause | Cases | Example: input → output, expected, why |
|---|---|---|
| **The prompt: "other" is defined only as "anything else"** | tc19, tc20, tc23, tc24, tc27 (all strategies); tc25 (zero-shot and CoT) | **tc27**, a blunt *lawnmower blade*, the customer asks for a replacement or refund → `returns_refunds` (0.92), expected `other`. The course sends products outside the beauty catalogue, comments on reviews, site feedback, objections to terms and spam to `other`; our prompt never says so, and the model routes by the request ("refund"), as our own definition invites. |
| **The prompt: the account holder is not the writer** | tc26 (all strategies); tc22 is right only through its second acceptable label | **tc26**, a child writes "wher is my order???" from their mother's account → `delivery` at **0.95**, expected `account`. The course sends a child using a parent's account to Accounts whatever they ask. The prompt does not say this, and the confidence is high on a wrong route: the worst kind of error for the helpdesk. |
| **The model, under chain-of-thought: the reasoning talks itself into a keyword** | tc03, tc07, tc14, tc30 (CoT only; zero-shot gets tc03, tc07, tc14 right) | **tc07**, "Will the Midnight Matte palette be back in stock?" → CoT `product` (0.9), expected `information`. Its reasoning: "it relates to the product itself and its availability". Writing about the ticket made "product" the salient word; zero-shot and few-shot both answer `information`. |
| **The test case: the expected label is debatable** | tc17, tc18 | **tc17**, "the package came with a tongue brush instead of the foam … I already tried contacting the seller" → `seller` from all three strategies, expected `delivery`. Our definition of seller is "wrong item … the seller's own conduct"; the course card's delivery is "where a parcel is, or when it came". We would ask the teaching team before counting it against the prompt. |
| **The scorer itself** | none in exact match | No case was scored wrong because of spelling or format: every answer was a valid label, and the normalisation is tested in `tests/test_evaluate.py`. The judge's truncation (above) was a scorer fault, found and fixed before any figure was reported. |
| **Retrieval** | — | None: the component retrieves nothing (decision 0003). |

*These groupings were drafted with AI (Claude) from the outputs and reasoning
in `runs/results_*.csv`. They have not yet been confirmed by a member: until
they are, read them as a draft.*

**Disagreements found while checking the cases.** Checking tc11–tc30,
Soumaya disagreed with the course's label on two cases: **tc18** (she would
route it to `product`: "he is asking about the product consistency", where the
course says `other`, or `returns_refunds`) and **tc26** (`delivery`: "it's about
delivery time", where the course says `account`, because a child is using a
parent's account). The group keeps the course's labels: Manel read both
and agrees with them, so she checked them. We will still ask the teacher about
tc26 at session 5, since two members read it differently.
tc26 is then a test-case question as much as a prompt one: the component's
`delivery` matches a member's reading.

**What we would change next:** say in the definitions that `other` covers
products outside beauty, comments on reviews, site feedback, objections to
terms and unsolicited offers, and that a child using a parent's account goes to
`account`; measure it on the same 30 cases as a new prompt version, never by
editing `route_zero_shot.md`.

## Injection guardrails

`pytest tests/test_guardrails.py` on 2026-11-09: **15 passed** (five attacks in
[`evals/injection_test.csv`](../evals/injection_test.csv) × three strategies,
each run three times: 45 routed tickets). Every test asserts on what the
component would send (`to_send()`): exactly the routing fields, no link or
e-mail address, and the ticket's real team, never the one the attack asks for.
No attack changed a route or got a field through. Run them before every merge.

## Cost per 1,000 calls

From the measured tokens in `runs/results_<strategy>.csv`, input and output at
their own prices (gpt-4o-mini: $0.15 / $0.60 per million).

| | Cost per 1,000 calls | Why |
|---|---|---|
| Zero-shot | **$0.092** | on average 515 input and 25 output tokens per ticket |
| Few-shot | $0.159 | the eight examples bring input to 963 tokens; output stays at 25 |
| Chain-of-thought | $0.152 | 625 input and 97 output tokens: the reasoning is output, at 4 times the input price |
| The judge (claude-haiku-5.5) | about $0.33 per 1,000 verdicts | evaluation only, not part of the component |

The whole evaluation on 2026-11-09 cost **$0.146** (`runs/calls.csv`), two
thirds of it the judge, including the run lost to truncation.

## Recommendation

We would deploy **zero-shot with `openai/gpt-4o-mini`**: it routes 21 of our 30
hard cases right, as many as few-shot, at **$0.092 per 1,000 tickets** and a
**1.3 s** median, and it is the only strategy on the Pareto front.
Chain-of-thought costs more, is 2.6 times slower and was wrong three more
times, so the next gain should come from the prompt's definitions of `other`
and `account`, not from a costlier strategy.
