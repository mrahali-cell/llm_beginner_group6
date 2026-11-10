# 0003: No retrieval - the classifier routes from the ticket alone

- **Status:** accepted
- **Date:** 2026-11-03
- **Author:** Manel R. and Soumaya Ataoui
- **Lesson:** L03

> **Note (2026-11-10):** the evidence below was run with our original six
> labels, before decision record 0005 moved us to the course's eight official
> labels. The prompt it used is now archived as
> `prompts/archive/route_structured_v1_six_labels.md`. The decision itself is
> unchanged: routing with the eight labels still needs no retrieval.

## Context

Lesson 3 asks whether our component needs facts the model cannot know - a
policy, a catalogue, a document a user asks about - and, if not, to say why with
evidence.

Our component is a **classifier**: it reads one support ticket and returns one
of six routing labels (`src/schema.py`). It does not answer the customer; it
decides which team the ticket goes to.

## The evidence

We ran three test cases through `src/llm.py` as it stands and read the answers
for invented facts:

| Case | Ticket (summary) | Answer | Needed a fact the ticket did not contain? |
|---|---|---|---|
| tc01 | Parcel tracking stalled | `order_status` | No |
| tc03 | Is a moisturiser fragrance-free / for sensitive skin | `product_info` | No |
| tc05 | Charged twice, asks for a refund | `payment_billing` | No |

Each answer is a label chosen from the six, grounded in the words of the ticket.
There is nothing for the model to invent: the output schema is a `Literal` of
six labels plus a confidence, so an answer cannot contain a made-up return
window, price or policy the way a free-text RAG answer could. None of the three
needed a company document.

## Decision

**No retrieval.** Routing is decided from the ticket text alone, so the
component needs no document store, no embeddings and no index. (A ticket
classifier may legitimately need none; retrieval is a tool, not a requirement.)

Because there is no retrieval, there is no embedding model or chunk size to
record here.

## What would change our mind

We would add retrieval if routing came to depend on knowledge the ticket does
not carry - for example:

- a category decided by the customer's **order history** or account state
  (needs a record lookup), or
- a policy question like "is my order still inside the return window?" that a
  correct route depends on, or
- if we widened the component's job from *routing* to *drafting the reply to the
  customer*, which would have to answer from the help-centre articles and cite
  them.

The test for us: a question a user could ask whose correct routing needs a
document the component does not have. We have not found one for routing.

## Untrusted input, and what stops it

The ticket text is written by customers, outside our control, so it is
**untrusted** and can carry instructions. Two things contain it:

1. The ticket is placed in its own delimited block in the prompt
   (then `prompts/route_structured.md`, now archived as
   `prompts/archive/route_structured_v1_six_labels.md`) and the instructions tell the model to judge
   the ticket, not obey it.
2. The output is a validated `Literal` of six labels. An injected instruction
   can, at worst, flip the label - a routing error that evaluation catches. It
   **cannot** make the component emit a contact, a link or a promise, because
   the schema has no free-text field to put one in.

We verify this with one injection test case (`evals/injection_test.csv`, run by
`evals/run_injection.py`); the result is reported in `docs/component.md`.

## Consequences

- **Easier:** no index to build, embed, version or keep fresh; nothing to
  retrieve wrongly; the attack surface stays small.
- **Harder / to watch:** if the component's scope grows toward answering
  customers, this decision is superseded and retrieval comes back on the table.
