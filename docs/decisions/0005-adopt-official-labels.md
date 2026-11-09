# 0005: Adopt the course's eight official labels and the real golden set

- **Status:** accepted
- **Date:** 2026-11-03
- **Author:** Manel R.
- **Lesson:** L03+ (groundwork for L04)
- **Note:** written as 0004 on 2026-11-03 and renumbered 0005 at L04, because the
  course requires `0004-evaluation.md` for the evaluation record. Content unchanged.

## Context

At Lesson 1 we defined our own six-label taxonomy for routing
(`order_status`, `returns_refunds`, `product_info`, `account_access`,
`payment_billing`, `complaint`). We have since read the course's provided data:
the **120 labelled support tickets** (release `tickets-v1.0.0`) use **eight
official labels** - `billing`, `delivery`, `returns_refunds`, `account`,
`seller`, `product`, `information`, `other` - and each ticket carries a
`gold_label` and an `ambiguous_with` (a second acceptable label).

Lesson 4 grades the component on that golden set. A classifier whose output
labels differ from the data's labels cannot be scored against it, so our labels
must match.

## Options considered

| Option | For | Against |
|---|---|---|
| **Adopt the eight official labels** | Can grade directly on the provided 120-ticket golden set; our L4 numbers become real | The L1–L3 figures were on the old six labels and do not carry over |
| Keep six, hand-relabel 120 tickets | Keeps our taxonomy | Large manual effort; throws away the provided gold labels; "never by a model" |
| Keep six, map 8 → 6 | Less rework | A lossy mapping we would have to defend; still not the data's labels |

## Decision

**Adopt the eight official labels.** Concretely:

- `src/schema.py` - `Label` is now the eight official slugs.
- `prompts/route_eight.md` (renamed `prompts/route_zero_shot.md` at L04) - a new prompt listing the eight categories with the
  course's own definitions; `src/llm.py` now reads it.
- `evals/run_golden.py` - downloads `tickets-v1.0.0` once and scores every
  ticket's prediction against its `gold_label` or `ambiguous_with`, reporting
  the error rate with its four facts and the cost.

## Consequences

- **Easier:** we can now measure on the real 120-ticket golden set directly, so
  the Lesson 4 numbers will be honest rather than from ten self-written cases.
- **Harder:** the L1–L3 figures were on the old six-label scheme and do not
  transfer; our ten hand-written test cases were re-mapped to the eight labels
  as a best-effort smoke test and should be human-checked.
- **Watch:** `seller` vs `product` vs `delivery` overlap on damaged or
  wrong-item tickets; the `ambiguous_with` field absorbs some of that, and the
  L4 failure analysis should look there first.

The six-label work in records 0001–0003 stands as the record of what we did;
this record supersedes the taxonomy from here on.
