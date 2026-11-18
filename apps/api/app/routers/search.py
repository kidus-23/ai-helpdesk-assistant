"""Authorized local search over cached tickets."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from contracts import EvidenceCard, Principal
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..audit import emit
from ..auth import require_permission
from ..db import get_db
from services.retrieval.search import search_tickets

router = APIRouter(tags=["search"])


class SearchResponse(BaseModel):
    query: str
    evidence: list[EvidenceCard]
    sufficiency_note: str | None = None


@router.get("/search", response_model=SearchResponse)
def search(
    request: Request,
    q: str = Query(..., min_length=2, max_length=200),
    user: Principal = Depends(require_permission("search:read")),
    db: Session = Depends(get_db),
) -> SearchResponse:
    evidence = search_tickets(db, user, q)
    emit(
        db,
        correlation_id=getattr(request.state, "correlation_id", "unknown"),
        actor=user.subject,
        action="search.query",
        resource="local-cache",
        decision="allowed",
        metadata={"result_count": len(evidence), "query_length": len(q)},
    )
    db.commit()
    note = None
    if len(evidence) < 5:
        note = (
            f"Only {len(evidence)} supported records were found. "
            "Suggestions will not be padded with invented evidence."
        )
    return SearchResponse(query=q, evidence=evidence, sufficiency_note=note)
