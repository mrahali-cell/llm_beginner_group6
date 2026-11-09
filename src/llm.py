"""
src/llm.py - the one place the component calls the model.

Nothing else in the repository calls the API: the evaluation, the judge and the
guardrail tests all go through this module. It:

  - asks the model for one JSON object, and validates it with a Pydantic model
    from src/schema.py - our rules, run in our code;
  - re-prompts with the validation error at most twice, then returns a clear
    failure instead of a record;
  - relies on ONE retry layer for network failures: the SDK's own (max_retries,
    transient errors only). We do NOT add a second retry loop. See decision 0002;
  - checks the finish reason (OpenAI's name for stop_reason) before trusting
    the text;
  - logs one row per API call to runs/calls.csv, with its tokens, its cost
    (input and output at their own prices) and its latency.

Three prompting strategies route a ticket (L04): zero-shot, few-shot and
chain-of-thought, one prompt file each in prompts/, named by strategy.

The course issues OpenRouter keys (sk-or-...). OpenRouter speaks the OpenAI API
format, so we use the openai library pointed at OpenRouter. Each member uses
their own key from .env; the key is never written in code.
"""

from __future__ import annotations

import csv
import datetime
import os
import pathlib
import re
import time
from dataclasses import dataclass
from typing import Optional, Type, TypeVar

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, ValidationError

from .schema import Routing

REPO = pathlib.Path(__file__).resolve().parent.parent
PROMPTS = REPO / "prompts"
CALLS_LOG = REPO / "runs" / "calls.csv"

MODEL = os.environ.get("MODEL", "openai/gpt-4o-mini")
TEMPERATURE = 0
MAX_REPROMPTS = 2  # at most two re-prompts, so three attempts in total
NETWORK_RETRIES = 2  # the SDK's retry layer: connection errors, 408/429/5xx only
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

# One prompt file per strategy, and the output budget each needs: the
# chain-of-thought answer writes its reasoning before the label.
STRATEGIES = {
    "zero_shot": ("route_zero_shot.md", 200),
    "few_shot": ("route_few_shot.md", 200),
    "chain_of_thought": ("route_cot.md", 600),
}
DEFAULT_STRATEGY = "zero_shot"
# The default strategy's output budget, as the L02/L03 scripts report it.
MAX_TOKENS = STRATEGIES[DEFAULT_STRATEGY][1]

# US$ per 1,000,000 tokens (input, output), from OpenRouter's model list
# (https://openrouter.ai/api/v1/models), checked 2026-11-09. Prices change:
# check them again before a run whose cost you publish.
PRICES = {
    "openai/gpt-4o-mini": (0.15, 0.60),
    "anthropic/claude-haiku-5.5": (0.10, 0.50),
    "anthropic/claude-sonnet-5.5": (2.00, 10.00),
}

LOG_HEADER = [
    "datetime", "purpose", "model", "input_tokens", "output_tokens",
    "cost_usd", "latency_ms", "attempt", "passed_validation", "finish_reason",
]

load_dotenv(REPO / ".env")
_client: Optional[OpenAI] = None

T = TypeVar("T", bound=BaseModel)


def _get_client() -> OpenAI:
    """Build the API client once. Its max_retries is our single retry layer for
    network failures; we deliberately do not wrap it in another."""
    global _client
    if _client is None:
        key = os.environ.get("OPENROUTER_API_KEY")
        if not key:
            raise RuntimeError(
                "No OPENROUTER_API_KEY found. Put it in a .env file (see .env.example)."
            )
        _client = OpenAI(base_url=OPENROUTER_BASE_URL, api_key=key, max_retries=NETWORK_RETRIES)
    return _client


def has_key() -> bool:
    return bool(os.environ.get("OPENROUTER_API_KEY"))


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    """A call's price: input and output tokens, each at its own price."""
    if model not in PRICES:
        raise KeyError(f"No price for {model}: add it to PRICES in src/llm.py.")
    p_in, p_out = PRICES[model]
    return (input_tokens * p_in + output_tokens * p_out) / 1_000_000


def load_prompt(filename: str) -> str:
    """A prompt file, without its leading <!-- metadata --> comment."""
    text = (PROMPTS / filename).read_text(encoding="utf-8")
    return re.sub(r"^<!--.*?-->\s*", "", text, count=1, flags=re.DOTALL).strip()


def _log_call(purpose: str, model: str, in_tok: int, out_tok: int, ms: float,
              attempt: int, passed: bool, finish: Optional[str]) -> None:
    CALLS_LOG.parent.mkdir(parents=True, exist_ok=True)
    is_new = not CALLS_LOG.exists()
    with open(CALLS_LOG, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if is_new:
            w.writerow(LOG_HEADER)
        w.writerow([
            datetime.datetime.now().isoformat(timespec="seconds"), purpose, model,
            in_tok, out_tok, f"{cost_usd(model, in_tok, out_tok):.8f}", round(ms),
            attempt, passed, finish,
        ])


def _format_errors(e: ValidationError) -> str:
    parts = []
    for err in e.errors():
        where = ".".join(str(p) for p in err["loc"]) or "answer"
        parts.append(f"{where}: {err['msg']}")
    return "; ".join(parts)


def _extract_json(text: str) -> str:
    """The JSON object in a reply. Models without JSON mode sometimes wrap it in
    a ```json fence; anything else is left for validation to reject."""
    text = text.strip()
    fenced = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, flags=re.DOTALL)
    return fenced.group(1) if fenced else text


@dataclass
class CallResult:
    """A validated record, or a clean failure - with what it cost."""

    record: Optional[BaseModel]
    ok: bool
    attempts: int
    gave_up: bool
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    error: Optional[str] = None

    @property
    def reprompted(self) -> bool:
        return self.attempts > 1


def ask_json(messages: list[dict], schema: Type[T], *, model: str, max_tokens: int,
             purpose: str, json_mode: bool = True) -> CallResult:
    """One question whose answer must validate against `schema`.

    Re-prompts with the validation error at most MAX_REPROMPTS times."""
    client = _get_client()
    messages = list(messages)
    in_tok = out_tok = 0
    total_ms = 0.0
    last_error: Optional[str] = None
    extra = {"response_format": {"type": "json_object"}} if json_mode else {}

    for attempt in range(1, MAX_REPROMPTS + 2):  # attempts 1, 2, 3
        start = time.perf_counter()
        resp = client.chat.completions.create(
            model=model, temperature=TEMPERATURE, max_tokens=max_tokens,
            messages=messages, **extra,
        )
        ms = (time.perf_counter() - start) * 1000
        total_ms += ms
        choice = resp.choices[0]
        call_in = resp.usage.prompt_tokens if resp.usage else 0
        call_out = resp.usage.completion_tokens if resp.usage else 0
        in_tok += call_in
        out_tok += call_out
        text = choice.message.content or ""

        # Check the finish reason before trusting the text. Anything other than
        # a clean "stop" (e.g. "length", "content_filter") is not trusted.
        if choice.finish_reason not in ("stop", None):
            last_error = f"the model stopped early (finish_reason={choice.finish_reason})."
            _log_call(purpose, model, call_in, call_out, ms, attempt, False, choice.finish_reason)
            messages += [
                {"role": "assistant", "content": text},
                {"role": "user", "content": last_error + " Answer again, shorter, as one complete JSON object."},
            ]
            continue

        try:
            record = schema.model_validate_json(_extract_json(text))
            _log_call(purpose, model, call_in, call_out, ms, attempt, True, choice.finish_reason)
            return CallResult(record, True, attempt, False, in_tok, out_tok,
                              cost_usd(model, in_tok, out_tok), total_ms)
        except ValidationError as e:
            last_error = _format_errors(e)
            _log_call(purpose, model, call_in, call_out, ms, attempt, False, choice.finish_reason)
            # Re-prompt WITH the validation error so the model can act on it.
            messages += [
                {"role": "assistant", "content": text},
                {"role": "user", "content": "Your answer did not pass validation:\n"
                 + last_error + "\nReturn one corrected JSON object only."},
            ]

    # Out of attempts: a clear failure, never a half-trusted record.
    return CallResult(None, False, MAX_REPROMPTS + 1, True, in_tok, out_tok,
                      cost_usd(model, in_tok, out_tok), total_ms, last_error)


@dataclass
class RouteResult:
    """What route_ticket returns: the validated routing, or a clean failure."""

    routing: Optional[Routing]
    ok: bool
    attempts: int
    gave_up: bool
    input_tokens: int
    output_tokens: int
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    strategy: str = DEFAULT_STRATEGY
    error: Optional[str] = None

    @property
    def reprompted(self) -> bool:
        return self.attempts > 1


def route_ticket(ticket: str, *, strategy: str = DEFAULT_STRATEGY, model: str = MODEL) -> RouteResult:
    """Classify one ticket with one strategy; a validated Routing, or a clear failure."""
    if strategy not in STRATEGIES:
        raise ValueError(f"Unknown strategy {strategy!r}; choose one of {sorted(STRATEGIES)}.")
    filename, max_tokens = STRATEGIES[strategy]
    prompt = load_prompt(filename).replace("{{ticket}}", ticket)
    r = ask_json([{"role": "user", "content": prompt}], Routing,
                 model=model, max_tokens=max_tokens, purpose=strategy)
    return RouteResult(r.record, r.ok, r.attempts, r.gave_up, r.input_tokens,
                       r.output_tokens, r.cost_usd, r.latency_ms, strategy, r.error)


# What the component sends on to the helpdesk: the routing fields only. The
# chain-of-thought reasoning is for evaluation and is never forwarded, so text
# a customer smuggled into it cannot reach a support agent or another system.
SENT_FIELDS = ("label", "confidence", "second_choice")


def to_send(result: RouteResult) -> dict:
    """The message the component would send for one ticket, after its checks.

    A ticket the component could not route goes to a person (`needs_human`)
    rather than to a guessed team."""
    if not result.ok or result.routing is None:
        return {"label": None, "confidence": None, "second_choice": None, "needs_human": True}
    data = result.routing.model_dump()
    return {k: data[k] for k in SENT_FIELDS} | {"needs_human": False}
