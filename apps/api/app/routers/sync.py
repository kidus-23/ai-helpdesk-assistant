"""Sync run requests and status."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Request
from contracts import Principal, SyncRun as SyncRunContract
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..audit import emit
from ..auth import require_permission
from ..db import as_utc, get_db
from ..models import SyncRun
from services.ingestion.sync import run_sync

router = APIRouter(prefix="/sync-runs", tags=["sync"])


class SyncRequest(BaseModel):
    mode: Literal["initial", "incremental", "on_demand"] = "initial"


def _contract(run: SyncRun) -> SyncRunContract:
    return SyncRunContract(
        id=str(run.id),
        connector=run.connector,
        scope=run.scope,
        mode=run.mode,
        status=run.status,
        started_at=as_utc(run.started_at),
        finished_at=as_utc(run.finished_at),
        counts=run.counts or {},
        cursor=run.cursor,
        error_summary=run.error_summary,
    )


@router.post("", response_model=SyncRunContract)
def request_sync(
    payload: SyncRequest,
    request: Request,
    user: Principal = Depends(require_permission("ticket:refresh")),
    db: Session = Depends(get_db),
) -> SyncRunContract:
    run = run_sync(db, user=user, mode=payload.mode)
    emit(
        db,
        correlation_id=getattr(request.state, "correlation_id", "unknown"),
        actor=user.subject,
        action="sync.run",
        resource=run.connector,
        decision="allowed",
        metadata={"mode": run.mode, "counts": run.counts},
    )
    db.commit()
    return _contract(run)


@router.get("", response_model=list[SyncRunContract])
def list_sync_runs(
    user: Principal = Depends(require_permission("ticket:refresh")),
    db: Session = Depends(get_db),
) -> list[SyncRunContract]:
    runs = db.query(SyncRun).order_by(SyncRun.started_at.desc()).all()
    return [_contract(run) for run in runs]
