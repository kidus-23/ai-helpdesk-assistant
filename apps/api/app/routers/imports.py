"""Legacy export upload and import reports."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Request, UploadFile
from contracts import ImportReport, Principal
from sqlalchemy.orm import Session

from ..audit import emit
from ..auth import require_permission
from ..config import get_settings
from ..db import get_db
from ..errors import AppError
from ..models import ImportRowError, ImportRun
from services.connectors.profile import load_profile
from services.ingestion.importer import MAX_FILE_BYTES, import_export

router = APIRouter(prefix="/imports", tags=["imports"])
write_imports = require_permission("import:write")


@router.post("", response_model=ImportReport)
def upload_export(
    request: Request,
    file: UploadFile = File(...),
    user: Principal = Depends(write_imports),
    db: Session = Depends(get_db),
) -> ImportReport:
    # Read one byte past the limit so oversized uploads are rejected without
    # ever buffering the whole body in memory. parse_file() rejects the payload.
    payload = file.file.read(MAX_FILE_BYTES + 1)
    correlation = getattr(request.state, "correlation_id", "unknown")
    try:
        profile = load_profile(get_settings().erp_profile_path)
        report = import_export(
            db,
            filename=file.filename or "export.csv",
            payload=payload,
            actor=user.subject,
            aliases=profile.import_aliases or None,
        )
    except ValueError as exc:
        db.rollback()
        emit(
            db,
            correlation_id=correlation,
            actor=user.subject,
            action="import.rejected",
            resource=file.filename or "unknown",
            decision="denied",
            metadata={"reason": str(exc)},
        )
        db.commit()
        raise AppError(
            code="INVALID_IMPORT_FILE",
            message=str(exc),
            status_code=400,
            retry_guidance="Use a CSV/TSV/XLSX/XLS export with a header row.",
        ) from exc

    emit(
        db,
        correlation_id=correlation,
        actor=user.subject,
        action="import.completed",
        resource=report.filename,
        decision="allowed",
        metadata={"fingerprint": report.fingerprint, "counts": report.model_dump()},
    )
    db.commit()
    return report


@router.get("")
def list_imports(
    user: Principal = Depends(write_imports),
    db: Session = Depends(get_db),
) -> list[dict]:
    runs = db.query(ImportRun).order_by(ImportRun.created_at.desc()).all()
    return [
        {
            "id": str(run.id),
            "filename": run.filename,
            "fingerprint": run.fingerprint,
            "parser_version": run.parser_version,
            "status": run.status,
            "counts": run.counts,
            "actor": run.actor,
            "created_at": run.created_at.isoformat(),
        }
        for run in runs
    ]


@router.get("/{run_id}")
def import_report(
    run_id: int,
    user: Principal = Depends(write_imports),
    db: Session = Depends(get_db),
) -> dict:
    run = db.query(ImportRun).filter(ImportRun.id == run_id).first()
    if run is None:
        raise AppError("IMPORT_RUN_NOT_FOUND", "No import run has that id.", 404)
    quarantined = (
        db.query(ImportRowError)
        .filter(ImportRowError.import_run_id == run_id)
        .order_by(ImportRowError.row_number)
        .all()
    )
    return {
        "id": str(run.id),
        "filename": run.filename,
        "fingerprint": run.fingerprint,
        "status": run.status,
        "counts": run.counts,
        "errors": run.errors,
        "quarantined_rows": [
            {"row_number": row.row_number, "errors": row.errors, "raw_fields": row.raw_fields}
            for row in quarantined
        ],
    }
