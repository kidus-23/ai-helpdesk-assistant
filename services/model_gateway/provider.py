"""Provider abstraction with local default and explicit routing decisions."""

from __future__ import annotations

from typing import Protocol

from apps.api.app.config import Settings
from contracts import EvidenceCard
from policy import RoutingDecision, redact, route


class ModelProvider(Protocol):
    name: str

    def generate(self, prompt: str, evidence: list[EvidenceCard]) -> str: ...


class LocalStubProvider:
    name = "local-stub-v1"

    def generate(self, prompt: str, evidence: list[EvidenceCard]) -> str:
        cleaned = redact(prompt)[:300]
        if not evidence:
            return f"Local analysis of the reported symptoms: {cleaned}"
        titles = ", ".join(card.title for card in evidence[:3])
        return (
            f"Local analysis of the reported symptoms ({cleaned}) drew on "
            f"recorded cases: {titles}. Verify each step before applying it."
        )


class CloudProvider:
    name = "cloud-disabled"

    def generate(self, prompt: str, evidence: list[EvidenceCard]) -> str:
        raise RuntimeError("Cloud provider is disabled by routing policy")


def resolve_provider(settings: Settings) -> tuple[ModelProvider, RoutingDecision]:
    decision = route(
        "sensitive",
        default_provider=settings.model_default_provider,
        cloud_enabled=settings.cloud_model_enabled,
        policy=settings.data_routing_policy,
    )
    if decision.provider == "cloud" and settings.cloud_model_enabled:
        return CloudProvider(), decision
    return LocalStubProvider(), decision
