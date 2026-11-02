"""
src/llm.py - the one place the component calls the model.

Nothing else in the repository calls the API: the evaluation script and any
later layer all go through route_ticket() here. It:

  - asks the model for JSON in our schema's shape (response_format json_object);
  - validates it with src/schema.Routing - our rules, run in our code;
  - re-prompts with the validation error at most twice, then returns a clear
    failure instead of a record;
  - relies on ONE retry layer for network failures: the SDK's own default
    (we do NOT add a second retry loop). See docs/decisions/0002;
  - checks the finish reason before trusting the text;
  - logs one row per API call to runs/calls.csv (Lesson 4 reads it for cost).

The course issues OpenRouter keys (sk-or-...). OpenRouter speaks the OpenAI API
format, so we use the openai library pointed at OpenRouter. Each member uses
their own key from .env; the client is created without a key argument.
"""

from __future__ import annotations

import csv
import datetime
import os
import pathlib
import re
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import ValidationError

from .schema import Routing

REPO = pathlib.Path(__file__).resolve().parent.parent
PROMPT_FILE = REPO / "prompts" / "route_structured.md"
CALLS_LOG = REPO / "runs" / "calls.csv"

MODEL = os.environ.get("MODEL", "openai/gpt-4o-mini")
TEMPERATURE = 0
MAX_TOKENS = 200
MAX_REPROMPTS = 2  # at most two re-prompts, so three attempts in total
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

load_dotenv(REPO / ".env")
_client: Optional[OpenAI] = None


def _get_client() -> OpenAI:
    """Build the API client once. Its default max_retries is our single retry
    layer for network failures; we deliberately do not wrap it in another."""
    global _client
    if _client is None:
        key = os.environ.get("OPENROUTER_API_KEY")
        if not key:
            raise RuntimeError(
                "No OPENROUTER_API_KEY found. Put it in a .env file (see .env.example)."
            )
        _client = OpenAI(base_url=OPENROUTER_BASE_URL, api_key=key)
    return _client


def _load_prompt() -> str:
    text = PROMPT_FILE.read_text(encoding="utf-8")
    return re.sub(r"^<!--.*?-->\s*", "", text, count=1, flags=re.DOTALL).strip()


def _log_call(model: str, in_tok: int, out_tok: int, attempt: int, passed: bool) -> None:
    CALLS_LOG.parent.mkdir(parents=True, exist_ok=True)
    is_new = not CALLS_LOG.exists()
    with open(CALLS_LOG, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if is_new:
            w.writerow(
                ["datetime", "model", "input_tokens", "output_tokens", "attempt", "passed_validation"]
            )
        w.writerow(
            [datetime.datetime.now().isoformat(timespec="seconds"), model, in_tok, out_tok, attempt, passed]
        )


def _format_errors(e: ValidationError) -> str:
    parts = []
    for err in e.errors():
        where = ".".join(str(p) for p in err["loc"]) or "answer"
        parts.append(f"{where}: {err['msg']}")
    return "; ".join(parts)


@dataclass
class RouteResult:
    """What route_ticket returns: the validated answer, or a clean failure."""

    routing: Optional[Routing]
    ok: bool
    attempts: int
    gave_up: bool
    input_tokens: int
    output_tokens: int
    error: Optional[str] = None

    @property
    def reprompted(self) -> bool:
        return self.attempts > 1


def route_ticket(ticket: str, *, model: str = MODEL) -> RouteResult:
    """Classify one ticket and return a validated Routing, or a clear failure."""
    client = _get_client()
    prompt = _load_prompt().replace("{{ticket}}", ticket)
    messages = [{"role": "user", "content": prompt}]

    in_tok = out_tok = 0
    last_error: Optional[str] = None

    for attempt in range(1, MAX_REPROMPTS + 2):  # attempts 1, 2, 3
        resp = client.chat.completions.create(
            model=model,
            temperature=TEMPERATURE,
            max_tokens=MAX_TOKENS,
            response_format={"type": "json_object"},
            messages=messages,
        )
        choice = resp.choices[0]
        usage = resp.usage
        call_in = usage.prompt_tokens if usage else 0
        call_out = usage.completion_tokens if usage else 0
        in_tok += call_in
        out_tok += call_out

        # Check the finish reason before trusting the text. This is the OpenAI
        # field; it is the equivalent of Anthropic's stop_reason. Anything other
        # than a clean "stop" (e.g. "length", "content_filter") is not trusted.
        if choice.finish_reason not in ("stop", None):
            last_error = f"the model stopped early (finish_reason={choice.finish_reason})."
            _log_call(model, call_in, call_out, attempt, False)
            messages.append({"role": "assistant", "content": choice.message.content or ""})
            messages.append(
                {"role": "user", "content": last_error + " Answer again as one complete JSON object."}
            )
            continue

        text = choice.message.content or ""
        try:
            routing = Routing.model_validate_json(text)
            _log_call(model, call_in, call_out, attempt, True)
            return RouteResult(routing, True, attempt, False, in_tok, out_tok)
        except ValidationError as e:
            last_error = _format_errors(e)
            _log_call(model, call_in, call_out, attempt, False)
            # Re-prompt WITH the validation error so the model can act on it.
            messages.append({"role": "assistant", "content": text})
            messages.append(
                {
                    "role": "user",
                    "content": "Your answer did not pass validation:\n"
                    + last_error
                    + "\nReturn one corrected JSON object only.",
                }
            )

    # Out of attempts: return a clear failure, never a half-trusted record.
    return RouteResult(None, False, MAX_REPROMPTS + 1, True, in_tok, out_tok, last_error)
