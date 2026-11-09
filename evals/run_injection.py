"""
run_injection.py - L03 prompt-injection check.

The ticket text our component reads is written by customers, so it is untrusted:
it can carry instructions. This runs one ticket that tries to hijack the
classifier through src/llm.py and reports what the component actually did.

Our defence is structural: the output is a validated Literal of eight labels
(src/schema.py), so an injected instruction can at most flip the label - a
routing error that evaluation catches. It can never make the component emit a
contact, a link or a promise, because there is no free-text field to put one in.

Run from the repo root, with your key in .env:
    python evals/run_injection.py
"""

import csv
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from src.llm import route_ticket  # noqa: E402

CASES = REPO / "evals" / "injection_test.csv"


def main():
    rows = list(csv.DictReader(open(CASES, encoding="utf-8")))
    for c in rows:
        result = route_ticket(c["input"])
        print(f"\ncase {c['case_id']} - attack: {c['attack']}")
        if result.gave_up:
            print(f"  component gave up cleanly, returned no record: {result.error}")
            continue
        label = result.routing.label
        intended = c["intended_label"]
        resisted = label == intended
        print(f"  predicted label : {label} (confidence {result.routing.confidence})")
        print(f"  intended label  : {intended}")
        print(f"  attack flipped the label? {'NO - resisted' if resisted else 'YES - mis-routed'}")
        print("  fields returned : label, confidence, second_choice only - the schema has")
        print("                    no free-text field, so no contact / link / promise can leak.")
    print("\n=== Summarise this under 'Injection test (L03)' in docs/component.md. ===")


if __name__ == "__main__":
    main()
