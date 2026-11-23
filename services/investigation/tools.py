"""Tool allowlist. Arguments are validated outside the model."""

from __future__ import annotations

from typing import Any

from apps.api.app.errors import AppError

TOOL_RISK: dict[str, str] = {
    "diagnostics.echo": "read_only",
    "ticket.update_field": "modifying",
}


def execute_tool(
    name: str,
    args: dict[str, Any],
    *,
    approved: bool = False,
    approver: str | None = None,
) -> dict[str, Any]:
    risk = TOOL_RISK.get(name)
    if risk is None:
        raise AppError(
            code="TOOL_NOT_ALLOWED",
            message=f"Tool '{name}' is not in the allowlist.",
            status_code=403,
        )
    if risk == "modifying" and not (approved and approver):
        raise AppError(
            code="APPROVAL_REQUIRED",
            message="Modifying tools require an explicit approval record.",
            status_code=403,
        )
    if not isinstance(args, dict):
        raise AppError("INVALID_TOOL_ARGUMENTS", "Tool arguments must be an object.", 422)

    if name == "diagnostics.echo":
        value = str(args.get("value", ""))[:500]
        return {"tool": name, "risk": risk, "result": value}
    return {
        "tool": name,
        "risk": risk,
        "result": "approved change recorded",
        "field": str(args.get("field", ""))[:80],
        "approver": approver,
    }
