"""Freshness semantics shared by API responses and the UI."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

Freshness = str  # "fresh", "stale", "unknown"


def status(
    source_updated_at: datetime | None,
    cached_at: datetime | None,
    *,
    now: datetime | None = None,
    max_age_seconds: int = 300,
) -> Freshness:
    if source_updated_at is None or cached_at is None:
        return "unknown"
    reference = now or datetime.now(timezone.utc)
    if source_updated_at.tzinfo is None:
        source_updated_at = source_updated_at.replace(tzinfo=timezone.utc)
    if cached_at.tzinfo is None:
        cached_at = cached_at.replace(tzinfo=timezone.utc)
    observed = max(source_updated_at, cached_at)
    if observed > reference + timedelta(minutes=5):
        return "unknown"
    return "fresh" if reference - observed <= timedelta(seconds=max_age_seconds) else "stale"


def age_seconds(
    moment: datetime | None, *, now: datetime | None = None
) -> int | None:
    if moment is None:
        return None
    reference = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return max(0, int((reference - moment).total_seconds()))
