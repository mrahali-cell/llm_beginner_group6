"""
run_first_eval.py  -  L01 first evaluation run (via OpenRouter).

Runs the zero-shot routing prompt on evals/test_cases.csv, compares each
prediction to the human-written answer, and prints the error rate together with
the four facts the project asks for: model, date, parameters and test file.

The course issues OpenRouter keys (they start with sk-or-...). OpenRouter speaks
the OpenAI API format, so we use the `openai` library but point it at
OpenRouter's address. The same code works with any model OpenRouter offers -
you only change MODEL below.

This is the first, deliberately simple evaluation script (Prompts & evaluation).
In L02 the API call moves into a proper client in src/ with retries and schema
validation; this script will then import that instead of calling the API here.

HOW TO RUN
----------
1. Put your own OpenRouter key in a .env file at the repo root:
       OPENROUTER_API_KEY=sk-or-...
   (.env is already git-ignored - never commit it.)
2. Install the two libraries this script needs:
       pip install openai python-dotenv
3. From the repo root, run:
       python evals/run_first_eval.py
4. Copy the "PASTE THIS" block it prints into docs/component.md.

Each run of a model can give a different answer, so the number is a snapshot of
one run, which is why we record the model, date and parameters next to it.
"""

import csv
import datetime
import os
import pathlib
import re
import sys

try:
    from dotenv import load_dotenv
    from openai import OpenAI
except ImportError:
    sys.exit("Missing libraries. Run:  pip install openai python-dotenv")

# --- Settings you can change -------------------------------------------------
# The model to evaluate, in OpenRouter's "vendor/model" format. Pick a cheap one
# for a routing task. If your course told you which model to use, put it here.
# You can browse available ids at https://openrouter.ai/models . Override without
# editing this file by setting a MODEL environment variable.
MODEL = os.environ.get("MODEL", "openai/gpt-4o-mini")
TEMPERATURE = 0        # 0 = as repeatable as possible, good for classification
MAX_TOKENS = 20        # the answer is a single short label

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
# -----------------------------------------------------------------------------

REPO = pathlib.Path(__file__).resolve().parent.parent
PROMPT_FILE = REPO / "prompts" / "route_zero_shot.md"
TEST_FILE = REPO / "evals" / "test_cases.csv"

VALID_LABELS = {
    "order_status", "returns_refunds", "product_info",
    "account_access", "payment_billing", "complaint",
}


def load_prompt_template():
    """Read the prompt file and drop the leading <!-- ... --> metadata comment,
    so we send only the prompt itself to the model."""
    text = PROMPT_FILE.read_text(encoding="utf-8")
    text = re.sub(r"^<!--.*?-->\s*", "", text, count=1, flags=re.DOTALL)
    return text.strip()


def normalise(answer):
    """Turn the model's reply into a bare label: lowercase, no quotes/periods."""
    return (answer or "").strip().strip('"\'.').lower()


def main():
    load_dotenv(REPO / ".env")
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        sys.exit("No OPENROUTER_API_KEY found. Put it in a .env file (see .env.example).")

    template = load_prompt_template()
    client = OpenAI(base_url=OPENROUTER_BASE_URL, api_key=api_key)

    with open(TEST_FILE, encoding="utf-8") as f:
        cases = list(csv.DictReader(f))

    wrong = []
    for c in cases:
        prompt = template.replace("{{ticket}}", c["input"])
        resp = client.chat.completions.create(
            model=MODEL,
            temperature=TEMPERATURE,
            max_tokens=MAX_TOKENS,
            messages=[{"role": "user", "content": prompt}],
        )
        predicted = normalise(resp.choices[0].message.content)

        # A prediction is correct if it matches the expected label, or the
        # second acceptable label where the group decided two answers fit.
        accepted = {c["expected"]}
        if c["second_acceptable"]:
            accepted.add(c["second_acceptable"])

        mark = "ok " if predicted in accepted else "XX "
        if predicted not in accepted:
            wrong.append((c["case_id"], predicted, c["expected"]))
        flag = "" if predicted in VALID_LABELS else "  (not a valid label!)"
        print(f"{mark}{c['case_id']}: predicted={predicted:<16} expected={c['expected']}{flag}")

    n = len(cases)
    error_rate = len(wrong) / n if n else 0
    today = datetime.date.today().isoformat()

    print("\n--- summary ---")
    print(f"cases: {n}   wrong: {len(wrong)}   error rate: {error_rate:.0%}")
    if wrong:
        print("misses:", ", ".join(f"{cid}(->{p})" for cid, p, e in wrong))

    print("\n=== PASTE THIS line into docs/component.md (under 'First run') ===")
    print(
        f"> model: `{MODEL}` · date: `{today}` · "
        f"parameters: `temperature={TEMPERATURE}, max_tokens={MAX_TOKENS}` · "
        f"test file: `evals/test_cases.csv` · cases: {n} · "
        f"error rate: `{error_rate:.0%}`"
    )


if __name__ == "__main__":
    main()
