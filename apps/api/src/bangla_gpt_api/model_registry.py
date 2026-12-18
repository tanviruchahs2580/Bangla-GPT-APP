"""Dated registry of provider models the deployment may be configured with.

A vendor shutdown discovered by accident is an outage; discovered by a
scheduled check (`scripts/check_model_registry.py`) it is a planned
migration. Each entry records its source and the date it was verified, so a
stale entry is visible as stale. `shutdown_date=None` means the vendor has
announced no shutdown for that model as of `verified_on` — not a promise.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

_OPENAI_DEPRECATIONS = "https://developers.openai.com/api/docs/deprecations"
_GEMINI_MODELS = "https://ai.google.dev/gemini-api/docs/models"


@dataclass(frozen=True)
class ModelEntry:
    model_id: str
    provider: str
    status: str  # active | deprecated
    shutdown_date: date | None
    replacement: str
    source_url: str
    verified_on: date


MODEL_REGISTRY: tuple[ModelEntry, ...] = (
    ModelEntry(
        model_id="gpt-4o-mini",
        provider="openai",
        status="deprecated",
        shutdown_date=date(2027, 1, 14),
        replacement="gpt-6-luna",
        source_url=_OPENAI_DEPRECATIONS,
        verified_on=date(2026, 12, 18),
    ),
    ModelEntry(
        model_id="gpt-6-luna",
        provider="openai",
        status="active",
        shutdown_date=None,
        replacement="",
        source_url=_OPENAI_DEPRECATIONS,
        verified_on=date(2026, 12, 18),
    ),
    ModelEntry(
        model_id="gemini-3.1-flash-lite",
        provider="google",
        status="active",
        shutdown_date=None,
        replacement="",
        source_url=_GEMINI_MODELS,
        verified_on=date(2026, 12, 18),
    ),
)


def shutdown_within(
    days: int,
    *,
    today: date,
    entries: tuple[ModelEntry, ...] = MODEL_REGISTRY,
) -> list[ModelEntry]:
    """Entries shutting down within `days` of `today`, or already shut down."""
    flagged: list[ModelEntry] = []
    for entry in entries:
        if entry.shutdown_date is None:
            continue
        if (entry.shutdown_date - today).days <= days:
            flagged.append(entry)
    return flagged
