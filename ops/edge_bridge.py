"""Local Edge bridge. Run this only on the employee's own Windows machine.

It exposes the read-only connector port plus the approval-gated closure post.
It uses an already-signed-in Microsoft Edge session over CDP and never reads
cookies, tokens, storage, or authorization headers. Protect it with a token and
a Cloudflare Tunnel when used from a deployed API.
"""

from __future__ import annotations

import os
from dataclasses import asdict
from datetime import datetime

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from services.connectors.base import ActionApprovalContext, ApprovedClosure
from services.connectors.discover import discover_candidates
from services.connectors.edge import AuthenticationRequired, EdgeSessionConnector
from services.connectors.profile import load_profile

TOKEN = os.getenv("BRIDGE_TOKEN", "")
PROFILE_PATH = os.getenv("ERP_PROFILE_PATH", "config/erp_profiles/mmcytech.example.json")
CDP_URL = os.getenv("EDGE_CDP_URL", "http://127.0.0.1:9222")

app = FastAPI(title="Local Edge bridge", version="0.1.0")


@app.middleware("http")
async def token_guard(request: Request, call_next):
    if not TOKEN or request.headers.get("x-bridge-token") != TOKEN:
        return JSONResponse(
            status_code=401,
            content={"code": "BRIDGE_UNAUTHORIZED", "message": "Bridge token rejected."},
        )
    return await call_next(request)


def _connector() -> EdgeSessionConnector:
    return EdgeSessionConnector(load_profile(PROFILE_PATH), CDP_URL)


@app.get("/health")
def health():
    connector = _connector()
    try:
        result = connector.health()
        return asdict(result)
    finally:
        connector.close()


@app.get("/tickets")
def tickets(subject: str = "", teams: str = "", cursor: str = ""):
    connector = _connector()
    try:
        try:
            page = connector.list_tickets(
                {"subject": subject or None, "teams": [t for t in teams.split(",") if t]},
                cursor or None,
            )
        except AuthenticationRequired as exc:
            raise HTTPException(status_code=401, detail=exc.instructions) from exc
        return {"items": [asdict(item) for item in page.items], "next_cursor": page.next_cursor}
    finally:
        connector.close()


@app.get("/tickets/{source_id}")
def ticket(source_id: str):
    connector = _connector()
    try:
        try:
            item = connector.get_ticket(source_id)
        except AuthenticationRequired as exc:
            raise HTTPException(status_code=401, detail=exc.instructions) from exc
        if item is None:
            raise HTTPException(status_code=404, detail="Ticket not found")
        return asdict(item)
    finally:
        connector.close()


@app.get("/changes")
def changes(watermark: str = ""):
    connector = _connector()
    try:
        page = connector.list_changes(watermark or None)
        return {"items": [asdict(item) for item in page.items], "watermark": page.watermark}
    finally:
        connector.close()


@app.post("/closure")
def closure(payload: dict):
    connector = _connector()
    try:
        approval_data = payload.get("approval") or {}
        approval = ActionApprovalContext(
            approver=str(approval_data.get("approver", "")),
            decision=str(approval_data.get("decision", "")),
            approved_at=datetime.fromisoformat(approval_data["approved_at"])
            if approval_data.get("approved_at")
            else datetime.now(),
            scope=str(approval_data.get("scope", "")),
            source=str(approval_data.get("source", "")),
        )
        result = connector.submit_closure(
            str(payload.get("source_id", "")),
            ApprovedClosure(
                source_id=str(payload.get("source_id", "")),
                issue_identification_method=str(payload.get("issue_identification_method", "")),
                problem_description=str(payload.get("problem_description", "")),
                solution_provided=str(payload.get("solution_provided", "")),
            ),
            approval,
        )
        return asdict(result)
    finally:
        connector.close()


@app.post("/discover")
def discover():
    connector = _connector()
    try:
        return discover_candidates(connector)
    finally:
        connector.close()
