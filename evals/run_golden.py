"""
run_golden.py - evaluate the classifier against the REAL 120 labelled tickets.

This is the real evaluation (the groundwork for Lesson 4). It downloads the
course's golden set (release tickets-v1.0.0) once, runs every ticket through
src/llm.py, and scores the predicted label against the ticket's gold label - or
its 'ambiguous_with' second-acceptable label, exactly as the course does.

It reports the error rate with its four facts, plus re-prompts, give-ups and
cost. The 120 tickets use the eight official labels; our schema and prompt are
aligned to them (decision record 0005), so predictions can be scored directly.

HOW TO RUN (from the repo root, with your key in .env):
    pip install -r requirements.txt
    python evals/run_golden.py            # all 120 tickets
    python evals/run_golden.py 20         # just the first 20 (cheaper, for a quick check)

The ticket file is downloaded into data/ (git-ignored), the same way the course
notebooks fetch it.
"""

import csv
import datetime
import pathlib
import sys
import urllib.request

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from src.llm import MODEL, TEMPERATURE, MAX_TOKENS, route_ticket  # noqa: E402

DATA_URL = (
    "https://github.com/TangoAI-AlbertSchool-Data-Eng-Cloud/albert-marketplace"
    "/releases/download/tickets-v1.0.0/tickets_v1.csv"
)
DATA_PATH = REPO / "data" / "tickets_v1.csv"

# OpenRouter price for openai/gpt-4o-mini, US$ per 1,000,000 tokens.
# CONFIRM current numbers at https://openrouter.ai/models - prices change.
PRICE_INPUT_PER_M = 0.15
PRICE_OUTPUT_PER_M = 0.60


def load_tickets():
    """Download the golden set once (as the course notebooks do), then read it."""
    if not DATA_PATH.exists():
        DATA_PATH.parent.mkdir(exist_ok=True)
        print("downloading the 120 tickets (tickets-v1.0.0)...")
        urllib.request.urlretrieve(DATA_URL, DATA_PATH)
    return list(csv.DictReader(DATA_PATH.open(encoding="utf-8")))


def main():
    rows = load_tickets()
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else len(rows)
    rows = rows[:limit]

    wrong = reprompted = gave_up = 0
    in_tok = out_tok = 0

    for r in rows:
        ticket = f"Subject: {r['subject']}\n\n{r['body']}"  # as the model reads it
        result = route_ticket(ticket)
        in_tok += result.input_tokens
        out_tok += result.output_tokens
        if result.reprompted:
            reprompted += 1

        gold = r["gold_label"]
        second = (r.get("ambiguous_with") or "").strip()
        accepted = {gold} | ({second} if second else set())

        if result.gave_up:
            gave_up += 1
            wrong += 1
            print(f"XX {r['ticket_id']}: GAVE UP (gold {gold})")
            continue

        predicted = result.routing.label
        if predicted not in accepted:
            wrong += 1
            shown_gold = gold + (f"/{second}" if second else "")
            print(f"XX {r['ticket_id']}: {predicted}  (gold {shown_gold})")

    n = len(rows)
    error_rate = wrong / n if n else 0
    cost = in_tok / 1_000_000 * PRICE_INPUT_PER_M + out_tok / 1_000_000 * PRICE_OUTPUT_PER_M
    per_1000 = cost / n * 1000 if n else 0
    today = datetime.date.today().isoformat()

    print("\n--- summary (real golden set) ---")
    print(f"tickets {n} | wrong {wrong} | error rate {error_rate:.0%} | re-prompts {reprompted} | gave up {gave_up}")
    print(f"tokens: in {in_tok}, out {out_tok} | run cost ${cost:.4f} | about ${per_1000:.3f} per 1,000 calls")

    print("\n=== PASTE THIS into docs/component.md (Golden-set run) ===")
    print(
        f"> model: `{MODEL}` · date: `{today}` · "
        f"parameters: `temperature={TEMPERATURE}, max_tokens={MAX_TOKENS}` · "
        f"test file: `tickets-v1.0.0` ({n} real tickets, scored on gold + ambiguous_with) · "
        f"error rate: `{error_rate:.0%}` · re-prompts: {reprompted} · gave up: {gave_up} · "
        f"run cost: `${cost:.4f}` (~${per_1000:.3f}/1,000 calls)"
    )


if __name__ == "__main__":
    main()
