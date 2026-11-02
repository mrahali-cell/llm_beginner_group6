"""
run_first_eval.py - run the ten test cases THROUGH src/llm.py.

Nothing here calls the API directly: every case goes through route_ticket() in
src/llm.py, the one module allowed to call the model (Lesson 2). It reports what
the project asks for: the error rate with its four facts, how many answers
needed a re-prompt, how many were given up, and the cost of the run.

HOW TO RUN
----------
1. Put your own OpenRouter key in a .env file at the repo root:
       OPENROUTER_API_KEY=sk-or-...
2. Install the libraries:
       pip install -r requirements.txt
3. From the repo root:
       python evals/run_first_eval.py
4. Paste the "PASTE THIS" block into docs/component.md, and commit runs/calls.csv.
"""

import csv
import datetime
import pathlib
import sys

# Put the repo root on the path so `from src.llm import ...` works when this
# script is run directly from the repo root.
REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from src.llm import MODEL, TEMPERATURE, MAX_TOKENS, route_ticket  # noqa: E402

TEST_FILE = REPO / "evals" / "test_cases.csv"

# OpenRouter price for openai/gpt-4o-mini, US$ per 1,000,000 tokens.
# CONFIRM the current numbers at https://openrouter.ai/models - prices change.
PRICE_INPUT_PER_M = 0.15
PRICE_OUTPUT_PER_M = 0.60


def main():
    with open(TEST_FILE, encoding="utf-8") as f:
        cases = list(csv.DictReader(f))

    wrong = reprompted = gave_up = 0
    in_tok = out_tok = 0

    for c in cases:
        result = route_ticket(c["input"])
        in_tok += result.input_tokens
        out_tok += result.output_tokens
        if result.reprompted:
            reprompted += 1

        if result.gave_up:
            gave_up += 1
            wrong += 1
            print(f"XX {c['case_id']}: GAVE UP after {result.attempts} tries - {result.error}")
            continue

        predicted = result.routing.label
        accepted = {c["expected"]}
        if c["second_acceptable"]:
            accepted.add(c["second_acceptable"])
        ok = predicted in accepted
        if not ok:
            wrong += 1
        mark = "ok" if ok else "XX"
        tail = "" if ok else f"  <-- expected {c['expected']}"
        print(f"{mark} {c['case_id']}: {predicted} (confidence {result.routing.confidence}){tail}")

    n = len(cases)
    error_rate = wrong / n if n else 0
    cost = in_tok / 1_000_000 * PRICE_INPUT_PER_M + out_tok / 1_000_000 * PRICE_OUTPUT_PER_M
    per_1000 = cost / n * 1000 if n else 0
    today = datetime.date.today().isoformat()

    print("\n--- summary ---")
    print(f"cases {n} | wrong {wrong} | error rate {error_rate:.0%} | re-prompts {reprompted} | gave up {gave_up}")
    print(f"tokens: in {in_tok}, out {out_tok} | run cost ${cost:.5f} | about ${per_1000:.3f} per 1,000 calls")

    print("\n=== PASTE THIS into docs/component.md (Structured run, L02) ===")
    print(
        f"> model: `{MODEL}` · date: `{today}` · "
        f"parameters: `temperature={TEMPERATURE}, max_tokens={MAX_TOKENS}` · "
        f"test file: `evals/test_cases.csv` · cases: {n} · "
        f"error rate: `{error_rate:.0%}` · re-prompts: {reprompted} · "
        f"gave up: {gave_up} · run cost: `${cost:.5f}` (~${per_1000:.3f}/1,000 calls)"
    )


if __name__ == "__main__":
    main()
