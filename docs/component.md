# Our component

*Filled in from L01, and kept current: it is the page you present at the defence.*

## The task

Albert's Marketplace receives all customer support through a single contact
form. Today a human agent reads every incoming ticket and forwards it by hand to
the team that should handle it — deliveries, returns, product, accounts,
payments or quality. This manual triage is slow and inconsistent: tickets
regularly land in the wrong queue, where they wait behind unrelated work until
someone re-routes them, which lengthens first-response time.

Our component reads one incoming ticket and assigns it a single **routing
category**, so it reaches the right team immediately. The direct users of the
output are the **support operations team** (who rely on correct routing); the
people who feel the benefit are **customers**, through faster resolution.

*(Baseline figure — average triage delay and mis-route rate today — to be
filled from the company's data at L04.)*

## Which component

**Classifier.** The task is to map each ticket to exactly one of a fixed set of
categories — a single-label text-classification problem. Extraction (many fields
per input) and retrieval (answering from documents) do not fit a routing need,
and the course provides **120 labelled support tickets**, giving us real,
human-checked ground truth to measure against. Full reasoning is in
[`decisions/0001-component-and-task.md`](decisions/0001-component-and-task.md).

### Categories (the routing taxonomy)

The canonical list also lives in the prompt and in the test cases. One ticket
gets exactly one label.

| Label | Route to | Covers |
|---|---|---|
| `order_status` | Deliveries | Tracking, shipping delays, order not arrived, wrong/changed delivery address |
| `returns_refunds` | Returns | Returns, exchanges, order cancellation, refund status |
| `product_info` | Product | Pre- or post-purchase questions: ingredients, usage, suitability, shade match, availability / restock |
| `account_access` | Accounts | Sign-in and password problems, profile/email changes, account deletion and data requests |
| `payment_billing` | Payments | Failed or duplicate charges, promo/discount codes, invoices and receipts |
| `complaint` | Quality | Item received damaged, broken, wrong, expired or counterfeit; quality complaints |

## Inputs and outputs

| | |
|---|---|
| Input | The free text of one support ticket (the message body; subject line if present). |
| Output | Exactly one category label from the six above, as a lowercase slug. |
| Data used | `evals/test_cases.jsonl` — 10 hand-written, human-labelled cases (L01). The company's 120 labelled tickets become the golden set at L04; file, version and checksum recorded there. |

## Strategies compared

Zero-shot, few-shot and chain-of-thought on the same 30 test cases (L04).

| Strategy | Error rate | Cost per 1,000 calls | Latency | Prompt file |
|---|---|---|---|---|
| Zero-shot | — | — | — | `prompts/route_zero_shot.md` |
| Few-shot | — | — | — | *(L04)* |
| Chain-of-thought | — | — | — | *(L04)* |

## Deployment recommendation

Which variant you would deploy, what it costs, what it gets wrong, and what
would make you change your mind.

*(Filled at L06, from the L04 evaluation.)*
