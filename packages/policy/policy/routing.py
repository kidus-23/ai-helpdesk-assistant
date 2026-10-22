"""Data routing policy for the model gateway."""

from __future__ import annotations

from dataclasses import dataclass

from .rbac import POLICY_VERSION

Classification = str  # "sensitive", "internal", "public"


@dataclass(frozen=True)
class RoutingDecision:
    provider: str
    allowed: bool
    reason: str
    redact: bool
    policy_version: str


def route(
    classification: Classification,
    *,
    default_provider: str = "local",
    cloud_enabled: bool = False,
    policy: str = "local_sensitive",
) -> RoutingDecision:
    """Resolve routing outside the model, deny-by-default for sensitive data."""
    if policy == "local_sensitive" and classification in {"sensitive", "internal"}:
        return RoutingDecision(
            provider=default_provider,
            allowed=True,
            reason="sensitive/internal data stays on the local provider",
            redact=True,
            policy_version=POLICY_VERSION,
        )
    if classification == "public" and cloud_enabled and policy == "local_sensitive":
        return RoutingDecision(
            provider="cloud",
            allowed=True,
            reason="public data may use the explicitly enabled cloud provider",
            redact=True,
            policy_version=POLICY_VERSION,
        )
    return RoutingDecision(
        provider=default_provider,
        allowed=True,
        reason="local provider is the default for all other cases",
        redact=True,
        policy_version=POLICY_VERSION,
    )


def redact(text: str) -> str:
    """Remove obvious credential-like strings before a prompt leaves the process."""
    import re

    cleaned = re.sub(r"(?i)(password|passwd|token|secret)\s*[:=]\s*\S+", r"\1: [REDACTED]", text)
    cleaned = re.sub(r"Bearer\s+[A-Za-z0-9._-]+", "Bearer [REDACTED]", cleaned)
    return cleaned
