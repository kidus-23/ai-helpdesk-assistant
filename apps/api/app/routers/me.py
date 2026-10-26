"""Current identity and effective policy summary."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from contracts import Principal
from policy import POLICY_VERSION, permissions_for
from services.connectors.mock import MockERPConnector

from ..auth import get_current_user

router = APIRouter(tags=["identity"])


@router.get("/me")
def me(user: Principal = Depends(get_current_user)) -> dict:
    connector = MockERPConnector()
    capabilities = connector.capabilities()
    return {
        "principal": user.model_dump(),
        "policy": {
            "version": POLICY_VERSION,
            "permissions": permissions_for(user.roles),
            "data_routing": "local_sensitive",
        },
        "connector": {
            "name": connector.name,
            "health": connector.health().__dict__,
            "capabilities": capabilities.__dict__,
        },
    }
