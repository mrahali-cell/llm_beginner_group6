# Prompts

Every prompt your component sends, one file per prompt and version, from L01.

- **A prompt is code.** Change it in a pull request, and say in the
  description what the change did to the error rate on `evals/`.
- **Name the strategy in the file name:** `route_zero_shot.md`,
  `route_five_shot.md`, `route_cot.md`.
- **Never edit a prompt that produced a published figure.** Copy it to a new
  version, so every number in `docs/` can be traced to the exact text behind it.

## What is here (L04)

| File | Strategy | Used by |
|---|---|---|
| `route_zero_shot.md` | zero-shot, JSON output | `src/llm.py` (`strategy="zero_shot"`, the default) |
| `route_few_shot.md` | few-shot, eight worked examples, none of them a test case | `strategy="few_shot"` |
| `route_cot.md` | chain-of-thought: reasoning first, then the label | `strategy="chain_of_thought"` |
| `judge.md` | the judge, pointwise and pairwise, built from `evals/rubric.md` | `src/evaluate.py` |
| `archive/` | the six-label prompts behind the L01-L03 figures | nothing; kept for traceability |
