# 0001: Build a support-ticket classifier that routes each ticket to one of six categories

- **Status:** accepted
- **Date:** 2026-11-01
- **Author:** Manel R.
- **Lesson:** L01

## Context

Albert's Marketplace receives customer support tickets through a single contact
form. Today a human agent reads each ticket and forwards it to the right team
(deliveries, returns, product, accounts, payments, quality) by hand. This is
slow, inconsistent, and easy to get wrong: a ticket that lands in the wrong
queue waits behind unrelated work before anyone notices, which lengthens
response time and frustrates customers.

The course asks each group to commit, at L01, to **one** component type:

- a prompt-driven **classifier** (support tickets),
- a **structured-extraction** tool (product reviews), or
- a **retrieval** layer that answers from the company's own documents.

Constraints that matter for the choice:

- The course provides **120 labelled support tickets** as data, so a
  ticket-based task comes with real, human-checked ground truth to measure
  against. The other two tasks do not have confirmed labelled data of the same
  quality.
- L01 must ship a concrete task, a first prompt and 10 test cases. A task whose
  "right answer" is a single label is the quickest to write and score honestly.
- The team is two people, and later lessons (L02 structured outputs, L04
  evaluation on 30 cases × 3 strategies) must build on top of whatever we pick.

## Options considered

| Option | For | Against |
|---|---|---|
| Classifier — route a ticket to one category | 120 labelled tickets available; single-label output is trivial to score; maps directly to a real pain point (manual triage) | Must agree on a stable, non-overlapping taxonomy; ambiguous and multi-topic tickets are hard; class imbalance likely |
| Structured extraction — fields from reviews | Good showcase for L02 structured outputs; richer output | No confirmed labelled review data; per-field scoring is more work; weaker fit to an obvious business need |
| Retrieval (RAG) over company docs | Most impressive at the defence | Heaviest to build; retrieval only matters from L03; answer quality is the hardest thing to evaluate objectively |

## Criteria

Decided mainly on **availability of human-checked ground truth** and
**evaluation simplicity**, with **fit to a real business need** and **room to
grow across L02–L04** as secondary criteria. The classifier wins the first two
outright (labelled data exists; one right label per case), and matches a
concrete operations problem. Extraction and retrieval score better only on
"how impressive," which is not a criterion the grading rewards at L01.

## Decision

We build a **single-label support-ticket classifier**. Given the free text of
one ticket, it returns exactly one of six routing categories:
`order_status`, `returns_refunds`, `product_info`, `account_access`,
`payment_billing`, `complaint`.

## Consequences

- **Easier:** evaluation is clean (compare predicted label to the human label);
  the provided 120 labelled tickets give us a golden set for L04; L02 can wrap
  the prompt in an API call with a validated label as the structured output.
- **Harder:** the taxonomy must stay stable and non-overlapping — any change to
  it invalidates earlier figures. Multi-topic tickets force a "main request"
  rule, and we will likely need an `other` / escalation class once we see the
  real 120 tickets.
- **Watch:** class imbalance in the 120 tickets, label drift as we refine
  definitions, and multilingual tickets (the marketplace is European) that our
  first English-only cases do not cover.
