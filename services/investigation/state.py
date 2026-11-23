"""Investigation state machine matching PROJECT_PLAN.md §10."""

from __future__ import annotations

from apps.api.app.errors import AppError

STATES = (
    "Ready",
    "GatheringContext",
    "HistoricalSearch",
    "SimilarSearch",
    "InternalRAG",
    "WebResearch",
    "Propose",
    "AwaitingEmployee",
    "AwaitingApproval",
    "ExecutingReadOnly",
    "ExecutingApproved",
    "RecordResult",
    "SuccessConfirmed",
    "ClosureReview",
    "Submitted",
)

ALLOWED: dict[str, set[str]] = {
    "Ready": {"GatheringContext"},
    "GatheringContext": {"HistoricalSearch"},
    "HistoricalSearch": {"SimilarSearch"},
    "SimilarSearch": {"InternalRAG", "Propose"},
    "InternalRAG": {"WebResearch", "Propose"},
    "WebResearch": {"Propose"},
    "Propose": {"AwaitingEmployee", "AwaitingApproval"},
    "AwaitingEmployee": {
        "ExecutingReadOnly",
        "AwaitingApproval",
        "SuccessConfirmed",
        "AwaitingEmployee",
    },
    "AwaitingApproval": {"ExecutingApproved", "AwaitingEmployee"},
    "ExecutingReadOnly": {"RecordResult"},
    "ExecutingApproved": {"RecordResult"},
    "RecordResult": {"Propose", "SuccessConfirmed", "AwaitingEmployee"},
    "SuccessConfirmed": {"ClosureReview"},
    "ClosureReview": {"AwaitingEmployee", "Submitted"},
    "Submitted": set(),
}


def transition(current: str, target: str) -> str:
    """Apply a transition or fail closed on an invalid jump."""
    if current not in ALLOWED or target not in ALLOWED[current]:
        raise AppError(
            code="INVALID_TRANSITION",
            message=f"Cannot move from {current} to {target}.",
            status_code=409,
        )
    return target
