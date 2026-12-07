"""Local lexical baseline: authorized search, ranking features, evidence cards.

This is deliberately a transparent, dependency-free baseline. A semantic
embedding provider can replace `sparse_vector` without changing callers.
"""

from __future__ import annotations

import math
import re
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from apps.api.app.db import as_utc
from apps.api.app.models import Ticket
from apps.api.app.security import allowed_ticket_ids
from contracts import EvidenceCard, Principal, Provenance
from services.security.crypto import decrypt_field

STOPWORDS = {
    "a", "an", "and", "are", "for", "from", "in", "is", "it", "of", "on",
    "the", "to", "was", "with", "after", "when", "not", "but", "this", "that",
}

TOKEN_PATTERN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
CODE_PATTERN = re.compile(r"^[a-z]+[-_]?\d+[a-z0-9-]*$|^0x[0-9a-f]+$")

WEIGHTS = {
    "semantic_similarity": 0.35,
    "exact_terms": 0.25,
    "error_code_hit": 0.15,
    "verified_success_rate": 0.10,
    "frequency": 0.05,
    "recency": 0.10,
}


def tokenize(text: str) -> list[str]:
    return [
        token
        for token in TOKEN_PATTERN.findall(text.lower())
        if token not in STOPWORDS and len(token) > 1
    ]


def sparse_vector(text: str) -> dict[str, float]:
    tokens = tokenize(text)
    if not tokens:
        return {}
    counts: dict[str, int] = {}
    for token in tokens:
        counts[token] = counts.get(token, 0) + 1
    return {token: count / len(tokens) for token, count in counts.items()}


def cosine(left: dict[str, float], right: dict[str, float]) -> float:
    if not left or not right:
        return 0.0
    shared = set(left).intersection(right)
    dot = sum(left[key] * right[key] for key in shared)
    norm_left = math.sqrt(sum(value * value for value in left.values()))
    norm_right = math.sqrt(sum(value * value for value in right.values()))
    return dot / (norm_left * norm_right) if norm_left and norm_right else 0.0


def _counts(ticket: Ticket) -> tuple[int, int]:
    successes = sum(1 for event in ticket.events if event.outcome == "success")
    failures = sum(1 for event in ticket.events if event.outcome == "failure")
    return successes, failures


def _excerpt(text: str, query: str) -> tuple[str, int]:
    flat = re.sub(r"\s+", " ", text).strip()
    tokens = tokenize(query)
    offset = 0
    for token in tokens:
        position = flat.lower().find(token)
        if position >= 0:
            offset = max(0, position - 80)
            break
    return flat[offset : offset + 240], offset


def score_ticket(query: str, ticket: Ticket, *, now: datetime | None = None) -> dict[str, float]:
    query_tokens = tokenize(query)
    query_vector = sparse_vector(query)
    description = decrypt_field(ticket.description) or ""
    title_vector = sparse_vector(ticket.title)
    description_vector = sparse_vector(description)
    event_text = " ".join(decrypt_field(event.text) or "" for event in ticket.events)
    combined_vector = sparse_vector(f"{ticket.title} {description} {event_text}")

    exact = (
        sum(1 for token in query_tokens if token in combined_vector) / len(query_tokens)
        if query_tokens
        else 0.0
    )
    error_codes = [token for token in query_tokens if CODE_PATTERN.match(token)]
    error_hit = 1.0 if any(code in combined_vector for code in error_codes) else 0.0
    successes, failures = _counts(ticket)
    success_rate = successes / (successes + failures) if successes + failures else 0.0
    frequency = math.log1p(len(ticket.events)) / math.log1p(10)
    updated = as_utc(ticket.source_updated_at)
    reference = now or datetime.now(timezone.utc)
    age_days = (
        max(0.0, (reference - updated).total_seconds() / 86400) if updated else 90.0
    )
    recency = max(0.0, 1 - age_days / 90)

    features = {
        "semantic_similarity": cosine(query_vector, title_vector) * 0.4
        + cosine(query_vector, description_vector) * 0.6,
        "exact_terms": exact,
        "error_code_hit": error_hit,
        "verified_success_rate": success_rate,
        "frequency": frequency,
        "recency": recency,
    }
    features["score"] = sum(WEIGHTS[key] * value for key, value in features.items())
    return features


def _card(
    ticket: Ticket, features: dict[str, float], query: str, description: str
) -> EvidenceCard:
    excerpt, offset = _excerpt(description, query)
    successes, failures = _counts(ticket)
    reason_parts = [
        f"{name.replace('_', ' ')} {value:.2f}"
        for name, value in features.items()
        if name != "score"
    ]
    return EvidenceCard(
        entity_type="ticket",
        entity_id=str(ticket.id),
        title=f"{ticket.source_ticket_id} — {ticket.title}",
        excerpt=excerpt,
        citation_offset=offset,
        source_updated_at=as_utc(ticket.source_updated_at),
        cached_at=as_utc(ticket.cached_at),
        provenance=Provenance(
            source_system=ticket.source_system,
            source_ticket_id=ticket.source_ticket_id,
            source_type=ticket.source_type,
            cached_at=as_utc(ticket.cached_at),
            import_run_id=str(ticket.import_run_id) if ticket.import_run_id else None,
            sync_run_id=str(ticket.sync_run_id) if ticket.sync_run_id else None,
            parser_version=ticket.parser_version,
            source_reference=ticket.source_reference,
        ),
        success_count=successes,
        failure_count=failures,
        relevance=features["score"],
        confidence=min(1.0, features["score"]),
        rationale="Ranked features: " + ", ".join(reason_parts),
        features=features,
    )


def search_tickets(
    db: Session, user: Principal, query: str, *, limit: int = 10
) -> list[EvidenceCard]:
    """Same-user history first, then authorized organization-wide tickets."""
    if not query.strip():
        return []
    allowed = allowed_ticket_ids(db, user)
    if not allowed:
        return []
    tickets = db.query(Ticket).filter(Ticket.id.in_(allowed)).all()

    scored = [(ticket, score_ticket(query, ticket)) for ticket in tickets]
    scored = [
        (ticket, features)
        for ticket, features in scored
        if features["exact_terms"] > 0
        or features["semantic_similarity"] > 0
        or features["error_code_hit"] > 0
    ]
    scored.sort(
        key=lambda pair: (
            pair[0].assignment_subject != user.subject,
            -pair[1]["score"],
        )
    )
    top = scored[:limit]
    return [
        _card(ticket, features, query, decrypt_field(ticket.description) or "")
        for ticket, features in top
    ]
