"""
src/evaluate.py - the golden-set evaluation (L04).

Adapted from the course's Exercise 1 harness to a classifier:

  - exact_match(): the score that needs no model - the predicted label against
    the expected one (or the second acceptable one), after our normalisation;
  - judge(): a second model, different from the component's, scores each answer
    1-5 on the five criteria of evals/rubric.md, returned as a validated record;
  - swap(): two answers compared in both orders; a preference counts only when
    it survives the swap;
  - every call's cost (input and output at their own prices) and latency is
    logged by src/llm.py, and copied into the per-strategy results files.

Every model call goes through src/llm.py. Usage, from the repo root:

    python -m src.evaluate run                      # the three strategies on the 30 cases
    python -m src.evaluate run few_shot             # one strategy
    python -m src.evaluate judge                    # the judge on every strategy's answers
    python -m src.evaluate swap zero_shot chain_of_thought
    python -m src.evaluate calibrate                # judge vs evals/human_scores.csv
    python -m src.evaluate report                   # the table and the Pareto front -> runs/summary.md
"""

from __future__ import annotations

import csv
import datetime
import json
import math
import pathlib
import re
import statistics
import sys
from typing import Optional

from . import llm
from .schema import Preference, Verdict

REPO = pathlib.Path(__file__).resolve().parent.parent
CASES = REPO / "evals" / "test_cases.csv"
HUMAN_SCORES = REPO / "evals" / "human_scores.csv"
RUNS = REPO / "runs"

# The judge is a different model from the component's (openai/gpt-4o-mini), so it
# never grades its own model's work. Cheap enough to grade every answer.
JUDGE_MODEL = "anthropic/claude-haiku-5.5"
JUDGE_MAX_TOKENS = 1500  # 400 cut off over half the verdicts (finish_reason=length) on 2026-11-09
RIGHT_BY_JUDGE = 4.0  # mean of the five criteria at or above this = right

RESULT_FIELDS = [
    "case_id", "strategy", "model", "date", "expected", "second_acceptable",
    "predicted", "confidence", "second_choice", "reasoning", "match", "right",
    "attempts", "gave_up", "input_tokens", "output_tokens", "cost_usd", "latency_ms",
]


# --- 1. The score without a model ---------------------------------------------

def normalise_label(text: Optional[str]) -> str:
    """One spelling per label: lower case, no quotes or stray punctuation, and
    spaces, hyphens, '&' and '/' turned into single underscores.

    "Returns & Refunds" -> "returns_refunds"; " 'Billing'. " -> "billing"."""
    if text is None:
        return ""
    s = text.strip().lower()
    s = re.sub(r"\s*(?:&|/|\band\b)\s*", "_", s)
    s = re.sub(r"[\s\-]+", "_", s)
    s = re.sub(r"[^a-z_]", "", s)
    return re.sub(r"_+", "_", s).strip("_")


def exact_match(predicted: Optional[str], expected: str, second_acceptable: str = "") -> str:
    """'exact', 'acceptable' (the second acceptable label) or 'wrong'."""
    p = normalise_label(predicted)
    if p and p == normalise_label(expected):
        return "exact"
    if p and second_acceptable and p == normalise_label(second_acceptable):
        return "acceptable"
    return "wrong"


def is_right(match: str) -> bool:
    return match in ("exact", "acceptable")


# --- 2. Running a strategy on the test cases ----------------------------------

def load_cases(path: pathlib.Path = CASES) -> list[dict]:
    return list(csv.DictReader(path.open(encoding="utf-8")))


def results_path(strategy: str) -> pathlib.Path:
    return RUNS / f"results_{strategy}.csv"


def run_strategy(strategy: str, cases: list[dict], model: str = llm.MODEL) -> list[dict]:
    """Every case through src/llm.py with one strategy; one row per case."""
    rows = []
    today = datetime.date.today().isoformat()
    for c in cases:
        r = llm.route_ticket(c["input"], strategy=strategy, model=model)
        rt = r.routing
        predicted = rt.label if rt else None
        match = exact_match(predicted, c["expected"], c.get("second_acceptable", ""))
        rows.append({
            "case_id": c["case_id"], "strategy": strategy, "model": model, "date": today,
            "expected": c["expected"], "second_acceptable": c.get("second_acceptable", ""),
            "predicted": predicted or "", "confidence": rt.confidence if rt else "",
            "second_choice": (rt.second_choice or "") if rt else "",
            "reasoning": (rt.reasoning or "") if rt else "",
            "match": match, "right": is_right(match), "attempts": r.attempts,
            "gave_up": r.gave_up, "input_tokens": r.input_tokens,
            "output_tokens": r.output_tokens, "cost_usd": f"{r.cost_usd:.8f}",
            "latency_ms": round(r.latency_ms),
        })
        flag = "ok" if is_right(match) else "XX"
        print(f"  {flag} {c['case_id']}: {predicted} (expected {c['expected']})")
    _write_csv(results_path(strategy), RESULT_FIELDS, rows)
    return rows


# --- 3. The judge and the swap ----------------------------------------------

def _judge_prompts() -> tuple[str, str]:
    text = llm.load_prompt("judge.md")
    pointwise, pairwise = text.split("=== PAIRWISE ===")
    return pointwise.strip(), pairwise.strip()


def answer_json(row: dict) -> str:
    """The answer as the judge sees it: the record the component returned."""
    if not row["predicted"]:
        return '{"error": "the component gave up: no routing record"}'
    record = {"label": row["predicted"], "confidence": float(row["confidence"]),
              "second_choice": row["second_choice"] or None}
    if row.get("reasoning"):
        record = {"reasoning": row["reasoning"]} | record
    return json.dumps(record, ensure_ascii=False)


def _fill(template: str, case: dict, **answers: str) -> str:
    out = (template.replace("{{ticket}}", case["input"])
           .replace("{{expected}}", case["expected"])
           .replace("{{second_acceptable}}", case.get("second_acceptable") or "none"))
    for k, v in answers.items():
        out = out.replace("{{" + k + "}}", v)
    return out


def judge(case: dict, answer: str, model: str = JUDGE_MODEL) -> llm.CallResult:
    """One pointwise verdict (a validated Verdict), with its cost and latency."""
    pointwise, _ = _judge_prompts()
    prompt = _fill(pointwise, case, answer=answer)
    return llm.ask_json([{"role": "user", "content": prompt}], Verdict, model=model,
                        max_tokens=JUDGE_MAX_TOKENS, purpose="judge", json_mode=False)


def judge_pair(case: dict, a: str, b: str, model: str = JUDGE_MODEL) -> Optional[str]:
    """Which of two answers is better: "A", "B", or None if the judge gave up."""
    _, pairwise = _judge_prompts()
    prompt = _fill(pairwise, case, answer_a=a, answer_b=b)
    r = llm.ask_json([{"role": "user", "content": prompt}], Preference, model=model,
                     max_tokens=JUDGE_MAX_TOKENS, purpose="judge_pair", json_mode=False)
    return r.record.better if r.ok else None


def swap(case: dict, first: str, second: str, model: str = JUDGE_MODEL) -> str:
    """The pair judged twice, once in each order.

    'first' or 'second' when the same answer wins both times; 'position' when
    the same letter wins both times (the ORDER decided, not the answers);
    'unknown' when the judge gave up on either order."""
    once = judge_pair(case, first, second, model)
    twice = judge_pair(case, second, first, model)
    if once is None or twice is None:
        return "unknown"
    if once == "A" and twice == "B":
        return "first"
    if once == "B" and twice == "A":
        return "second"
    return "position"


def judge_strategy(strategy: str, cases: list[dict]) -> list[dict]:
    by_id = {c["case_id"]: c for c in cases}
    out = []
    for row in _read_csv(results_path(strategy)):
        r = judge(by_id[row["case_id"]], answer_json(row))
        v: Optional[Verdict] = r.record  # type: ignore[assignment]
        out.append({
            "case_id": row["case_id"], "strategy": strategy, "judge_model": JUDGE_MODEL,
            "date": datetime.date.today().isoformat(),
            **({k: getattr(v, k) for k in Verdict.model_fields if k != "reason"} if v else {}),
            "overall": f"{v.overall:.1f}" if v else "",
            "right_by_judge": (v.overall >= RIGHT_BY_JUDGE) if v else "",
            "right_by_exact_match": row["right"],
            "reason": v.reason if v else f"judge gave up: {r.error}",
            "cost_usd": f"{r.cost_usd:.8f}", "latency_ms": round(r.latency_ms),
        })
        print(f"  {row['case_id']}: {out[-1]['overall']}")
    fields = ["case_id", "strategy", "judge_model", "date", "correct_route", "useful_fallback",
              "calibrated_confidence", "grounded", "on_task", "overall", "right_by_judge",
              "right_by_exact_match", "reason", "cost_usd", "latency_ms"]
    _write_csv(RUNS / f"judge_{strategy}.csv", fields, out)
    return out


def swap_strategies(a: str, b: str, cases: list[dict]) -> dict:
    """Every case where the two strategies' answers differ, judged in both orders."""
    by_id = {c["case_id"]: c for c in cases}
    rows_b = {r["case_id"]: r for r in _read_csv(results_path(b))}
    out = []
    for ra in _read_csv(results_path(a)):
        rb = rows_b[ra["case_id"]]
        ja, jb = answer_json(ra), answer_json(rb)
        if json.loads(ja).get("label") == json.loads(jb).get("label") and not (ra.get("reasoning") or rb.get("reasoning")):
            continue  # identical routing records: nothing to compare
        once = judge_pair(by_id[ra["case_id"]], ja, jb)
        twice = judge_pair(by_id[ra["case_id"]], jb, ja)
        if once is None or twice is None:
            verdict = "unknown"
        elif once == "A" and twice == "B":
            verdict = a
        elif once == "B" and twice == "A":
            verdict = b
        else:
            verdict = "position"
        out.append({"case_id": ra["case_id"], "a": a, "b": b, "a_first": once,
                    "b_first": twice, "verdict": verdict})
        print(f"  {ra['case_id']}: A-first says {once}, B-first says {twice} -> {verdict}")
    _write_csv(RUNS / f"swap_{a}_vs_{b}.csv", ["case_id", "a", "b", "a_first", "b_first", "verdict"], out)
    counts = {k: sum(1 for r in out if r["verdict"] == k) for k in (a, b, "position", "unknown")}
    print(f"compared {len(out)} cases: {counts}")
    return counts


# --- 4. Calibration: the judge against our own scores -------------------------

def calibrate() -> dict:
    """Agreement between the judge and the members' scores on the same answers."""
    humans = [h for h in _read_csv(HUMAN_SCORES) if h.get("human_overall")]
    if not humans:
        print("evals/human_scores.csv has no scores yet: score ten cases by hand first.")
        return {}
    judged = {}
    for s in llm.STRATEGIES:
        p = RUNS / f"judge_{s}.csv"
        if p.exists():
            judged |= {(r["strategy"], r["case_id"]): r for r in _read_csv(p)}
    pairs = [(float(h["human_overall"]), float(judged[(h["strategy"], h["case_id"])]["overall"]))
             for h in humans if (h["strategy"], h["case_id"]) in judged
             and judged[(h["strategy"], h["case_id"])]["overall"]]
    if not pairs:
        print("No judge verdict matches the scored cases: run `python -m src.evaluate judge` first.")
        return {}
    within_one = sum(abs(h - j) <= 1 for h, j in pairs)
    same_call = sum((h >= RIGHT_BY_JUDGE) == (j >= RIGHT_BY_JUDGE) for h, j in pairs)
    result = {"cases": len(pairs), "within_one_point": within_one, "same_right_wrong_call": same_call}
    print(f"judge vs people on {len(pairs)} cases: within 1 point {within_one}/{len(pairs)}, "
          f"same right/wrong call {same_call}/{len(pairs)}")
    return result


# --- 5. The report: the table and the Pareto front ----------------------------

def percentile(values: list[float], q: float) -> float:
    """Nearest-rank percentile (q from 0 to 100)."""
    s = sorted(values)
    if not s:
        return float("nan")
    k = max(1, math.ceil(q / 100 * len(s)))
    return s[k - 1]


def summarise(strategy: str) -> Optional[dict]:
    p = results_path(strategy)
    if not p.exists():
        return None
    rows = _read_csv(p)
    n = len(rows)
    lat = [float(r["latency_ms"]) for r in rows]
    cost = sum(float(r["cost_usd"]) for r in rows)
    jp = RUNS / f"judge_{strategy}.csv"
    judged = [r for r in _read_csv(jp) if r["overall"]] if jp.exists() else []
    return {
        "strategy": strategy, "model": rows[0]["model"], "date": rows[0]["date"], "n": n,
        "right": sum(r["right"] == "True" for r in rows),
        "exact": sum(r["match"] == "exact" for r in rows),
        "gave_up": sum(r["gave_up"] == "True" for r in rows),
        "reprompted": sum(int(r["attempts"]) > 1 for r in rows),
        "judge_mean": statistics.mean(float(r["overall"]) for r in judged) if judged else None,
        "right_by_judge": sum(r["right_by_judge"] == "True" for r in judged) if judged else None,
        "cost_per_1000": cost / n * 1000,
        "p50_ms": statistics.median(lat), "p90_ms": percentile(lat, 90),
    }


def pareto_front(summaries: list[dict]) -> list[str]:
    """Strategies no other beats on every axis: more right, cheaper, faster (median)."""
    def dominates(x: dict, y: dict) -> bool:
        no_worse = (x["right"] >= y["right"] and x["cost_per_1000"] <= y["cost_per_1000"]
                    and x["p50_ms"] <= y["p50_ms"])
        better = (x["right"] > y["right"] or x["cost_per_1000"] < y["cost_per_1000"]
                  or x["p50_ms"] < y["p50_ms"])
        return no_worse and better
    return [s["strategy"] for s in summaries
            if not any(dominates(o, s) for o in summaries if o is not s)]


def report() -> str:
    sums = [s for s in (summarise(k) for k in llm.STRATEGIES) if s]
    if not sums:
        return "No results yet: run `python -m src.evaluate run` first."
    lines = [
        "| Strategy | Right / 30 (exact match, incl. second acceptable) | Exact only | Judge mean (1-5) | Right by judge | Cost per 1,000 calls | Median latency | p90 latency | Re-prompted | Gave up |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in sums:
        jm = f"{s['judge_mean']:.2f}" if s["judge_mean"] is not None else "—"
        rj = f"{s['right_by_judge']}/{s['n']}" if s["right_by_judge"] is not None else "—"
        lines.append(
            f"| {s['strategy']} | {s['right']}/{s['n']} | {s['exact']}/{s['n']} | {jm} | {rj} | "
            f"${s['cost_per_1000']:.4f} | {s['p50_ms']:.0f} ms | {s['p90_ms']:.0f} ms | "
            f"{s['reprompted']} | {s['gave_up']} |"
        )
    front = pareto_front(sums)
    facts = sums[0]
    lines += [
        "",
        f"Pareto front (right answers, cost per 1,000, median latency): **{', '.join(front)}**",
        "",
        f"model `{facts['model']}` · date `{facts['date']}` · temperature `{llm.TEMPERATURE}` · "
        f"test file `evals/test_cases.csv` ({facts['n']} cases) · judge `{JUDGE_MODEL}` · "
        f"prices: `src/llm.PRICES`",
    ]
    text = "\n".join(lines)
    (RUNS / "summary.md").write_text(text + "\n", encoding="utf-8")
    return text


# --- helpers -----------------------------------------------------------------

def _read_csv(path: pathlib.Path) -> list[dict]:
    return list(csv.DictReader(path.open(encoding="utf-8"))) if path.exists() else []


def _write_csv(path: pathlib.Path, fields: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main(argv: list[str]) -> None:
    cmd = argv[0] if argv else "report"
    args = argv[1:]
    cases = load_cases()
    if cmd == "run":
        for s in args or list(llm.STRATEGIES):
            print(f"== {s} ==")
            run_strategy(s, cases)
        print(report())
    elif cmd == "judge":
        for s in args or list(llm.STRATEGIES):
            print(f"== judge: {s} ==")
            judge_strategy(s, cases)
        print(report())
    elif cmd == "swap":
        if len(args) != 2:
            sys.exit("usage: python -m src.evaluate swap <strategy_a> <strategy_b>")
        swap_strategies(args[0], args[1], cases)
    elif cmd == "calibrate":
        calibrate()
    elif cmd == "report":
        print(report())
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
