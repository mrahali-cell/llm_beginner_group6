"""
src/schema.py - the shape of what our classifier returns, and its rules.

One ticket in, one `Routing` out. The model is asked to produce JSON in this
shape; src/llm.py then validates that JSON against this model, so our rules live
in our code, not only in the prompt.
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, field_validator, model_validator

# The eight official routing categories from the course data (tickets-v1.0.0).
# A Literal means any other string fails validation.
Label = Literal[
    "billing",
    "delivery",
    "returns_refunds",
    "account",
    "seller",
    "product",
    "information",
    "other",
]

# Below this confidence, the model must offer a fallback category.
CONFIDENCE_FLOOR = 0.6


class Routing(BaseModel):
    """The structured answer for one support ticket."""

    # Chain-of-thought only: the model's reasoning, written before the label.
    # It is kept for evaluation and never sent on (see src/llm.to_send).
    reasoning: Optional[str] = None
    label: Label
    confidence: float
    second_choice: Optional[Label] = None

    @field_validator("confidence")
    @classmethod
    def _confidence_in_range(cls, v: float) -> float:
        if not 0.0 <= v <= 1.0:
            raise ValueError(f"'confidence' must be a number between 0 and 1, got {v}.")
        return v

    @model_validator(mode="after")
    def _check_second_choice(self) -> "Routing":
        # These rules span two fields, so a plain JSON schema cannot express them;
        # the error messages tell the model exactly how to fix its answer.
        if self.second_choice is not None and self.second_choice == self.label:
            raise ValueError(
                "'second_choice' must be a different category from 'label', or null."
            )
        if self.confidence < CONFIDENCE_FLOOR and self.second_choice is None:
            raise ValueError(
                f"'confidence' is below {CONFIDENCE_FLOOR}; when you are unsure you must "
                "give a 'second_choice' (a different category from 'label')."
            )
        return self


# --- The judge's records (L04) ---------------------------------------------
# The judge is a second model that scores an answer against the expected one,
# criterion by criterion (evals/rubric.md). Its verdicts are validated like any
# other output: a score outside 1-5 is sent back with the reason.

class Verdict(BaseModel):
    """A pointwise verdict: one score from 1 to 5 per rubric criterion."""

    reason: str
    correct_route: int
    useful_fallback: int
    calibrated_confidence: int
    grounded: int
    on_task: int

    @field_validator("correct_route", "useful_fallback", "calibrated_confidence", "grounded", "on_task")
    @classmethod
    def _one_to_five(cls, v: int) -> int:
        if not 1 <= v <= 5:
            raise ValueError(f"each criterion is scored with a whole number from 1 to 5, got {v}.")
        return v

    @property
    def overall(self) -> float:
        return (self.correct_route + self.useful_fallback + self.calibrated_confidence
                + self.grounded + self.on_task) / 5


class Preference(BaseModel):
    """A pairwise choice: which of two answers is better, "A" or "B"."""

    reason: str
    better: Literal["A", "B"]
