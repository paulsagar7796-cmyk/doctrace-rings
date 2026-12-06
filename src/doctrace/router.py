"""Turn risk into a suggested action for a human reviewer. Nothing is rejected automatically."""

from __future__ import annotations

from typing import Literal

Action = Literal["continue", "aa_step_up", "manual_review", "hold"]

LABELS = {
    "continue": "Continue",
    "aa_step_up": "Account Aggregator step-up",
    "manual_review": "Manual review",
    "hold": "Hold for investigation",
}
EXPLAIN = {
    "continue": "No meaningful warning signs. Continue the normal process.",
    "aa_step_up": "Some doubt. Ask the applicant to share the statement through the Account "
                  "Aggregator network, which comes straight from the bank.",
    "manual_review": "Strong signs of editing. A credit officer should review the highlighted "
                     "evidence before going further.",
    "hold": "Strong evidence, or part of a suspicious group of applications. Pause and "
            "investigate before any disbursal.",
}
CONTINUE_BELOW, STEP_UP_BELOW, REVIEW_BELOW = 0.25, 0.55, 0.9
RING_HOLD = 0.5


def route(doc_risk: float, ring_score: float | None = None) -> Action:
    if ring_score is not None and ring_score >= RING_HOLD:
        return "hold" if doc_risk >= STEP_UP_BELOW else "manual_review"
    if doc_risk < CONTINUE_BELOW:
        return "continue"
    if doc_risk < STEP_UP_BELOW:
        return "aa_step_up"
    if doc_risk < REVIEW_BELOW:
        return "manual_review"
    return "hold"
