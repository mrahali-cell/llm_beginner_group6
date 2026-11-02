# 0002: Get a structured answer with JSON mode, validate it in code, and rely on one retry layer

- **Status:** accepted
- **Date:** 2026-11-01
- **Author:** Soumaya Ataoui
- **Lesson:** L02

## Context

From Lesson 2, every call the component makes goes through one module
(`src/llm.py`). That module must return an answer in a fixed shape
(`src/schema.py`: `label`, `confidence`, `second_choice`), survive the API
failing, and never hand back a half-trusted record.

We call the model through **OpenRouter** (the course issues `sk-or-...` keys),
which speaks the OpenAI API format. Three questions had to be settled: how to
get a structured answer, how many times to retry, and how to retry.

## Options considered

| Option | For | Against |
|---|---|---|
| **JSON mode** (`response_format={"type":"json_object"}`) + validate with Pydantic in our code | Works across most OpenRouter models; our rules (cross-field, confidence floor) run in our code where we can test them | The model can still return JSON that breaks a rule, so we need a re-prompt loop |
| **Strict tool / function call** | The provider enforces the field types | Not every OpenRouter model supports it the same way; ties us to one provider's tool format |
| **JSON asked for in the prompt only**, parsed by hand | Works anywhere | No guarantee of valid JSON; most brittle; most parsing code |

For retries we chose between the SDK's built-in network retries and writing our
own loop with `max_retries=0`.

## Criteria

Portability across the OpenRouter models our keys can reach; keeping our
validation rules in code we can test; simplicity; and cost, measured as the
extra input tokens the route adds per call (from `runs/calls.csv`).

## Decision

Use **JSON mode plus Pydantic validation in our code**. On a validation error,
re-prompt **with the error message** at most **twice**, then return a clear
failure instead of a record. Keep **one retry layer** for network failures: the
SDK's own default — we do **not** add a second retry loop. Before trusting the
text, check the finish reason (`stop`); anything else (for example `length`) is
re-prompted, not parsed.

## Consequences

- **Easier:** portable across models; our rules live in `schema.py` where we can
  change and test them; the re-prompt-with-error loop fixes most bad answers.
- **Harder:** a weaker model may need re-prompts, which cost extra tokens; a
  rule that is too strict turns into give-ups.
- **Watch:** a model that does not support `response_format`; the re-prompt and
  give-up counts on the test run; the extra input tokens per call.

## Measurements (fill from the test run)

- Extra input tokens the structured route adds per call: ~419 (4192 input tokens over 10 calls)
- Re-prompts on the 10 test cases: 0 · give-ups: 0 · run cost: $0.00076 (~$0.076 / 1,000 calls)
