"""Load and validate the conference setup for generation (T009, T032, T043).

The active Conference carries the setup data: title, edition label, dates,
venue, organizers, foreword/intro text, design choice, chart settings, and the
JSON-encoded field definitions / cover images (research R6). This module

- loads the setup via the parameterised queries in ``connection.py``,
- validates ``design_slug`` against the design catalog ("Conference.design_slug
  MUST reference a built-in Design that exists" — data-model.md),
- returns the present setup data plus an explicit list of missing setup fields
  and issue items, so incomplete setup is *reported*, never blocking (spec
  Assumptions: "if setup data is missing when generation is triggered, the
  missing items are listed in the issues report and generation proceeds with
  what exists").

A design slug that does not reference an existing Design is a setup-data
problem (T043): it is returned as an issue and ``design`` is None — never a
crash and never a silent fallback to another design.
"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from typing import Any, Optional

from confbook.db import connection

#: Setup fields loaded from the conference row (T009).
SETUP_FIELDS = (
    "title",
    "edition_label",
    "start_date",
    "end_date",
    "venue",
    "organizers",
    "foreword_text",
    "intro_text",
    "design_slug",
    "chart_settings",
)

#: JSON-encoded setup columns (research R6: chart_settings and field_definitions
#: are text JSON; cover_images is a JSON list).
JSON_FIELDS = ("chart_settings", "cover_images", "field_definitions")

#: Required for a complete cover and an active conference (data-model.md):
#: title always; start/end dates, venue and organizers "required for the
#: cover"; design_slug "MUST reference a built-in Design that exists".
REQUIRED_FIELDS = (
    "title",
    "start_date",
    "end_date",
    "venue",
    "organizers",
    "design_slug",
)

#: Optional free text; when empty the corresponding page is omitted and the
#: omission is reported as a setup-data issue (T032).
OPTIONAL_TEXT_FIELDS = ("foreword_text", "intro_text")


class ConferenceNotFoundError(LookupError):
    """No conference could be resolved for generation (CLI maps this to exit 1)."""


@dataclass
class ConferenceSetup:
    """The resolved conference setup: present data + what is missing/wrong."""

    conference_id: int
    data: dict[str, Any]
    missing_fields: list[str]
    issues: list[dict[str, str]]
    design: Optional[dict[str, Any]]


def _is_empty(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _issue(field_name: str, category: str, detail: str) -> dict[str, str]:
    return {"field": field_name, "category": category, "detail": detail}


def load_conference_setup(
    conn: sqlite3.Connection, conference_id: Optional[int] = None
) -> ConferenceSetup:
    """Load and validate the setup of one conference (default: the active one).

    Raises :class:`ConferenceNotFoundError` when the conference cannot be
    resolved; every other problem is returned as data (``issues``), never
    raised, so generation can proceed with what exists and report the rest.
    """
    if conference_id is not None:
        row = conn.execute(
            "SELECT * FROM conference WHERE id = ?", (conference_id,)
        ).fetchone()
        if row is None:
            raise ConferenceNotFoundError(f"conference {conference_id} not found")
    else:
        row = connection.get_active_conference(conn)
        if row is None:
            raise ConferenceNotFoundError(
                "no active conference; pass --conference ID"
            )

    conference_id = int(row["id"])
    data: dict[str, Any] = {}
    issues: list[dict[str, str]] = []

    for name in (*SETUP_FIELDS, "cover_images", "field_definitions"):
        data[name] = row[name]

    # JSON columns: parse what is well-formed; report what is not.
    for name in JSON_FIELDS:
        raw = data.get(name)
        if _is_empty(raw):
            data[name] = None
            continue
        try:
            data[name] = json.loads(raw)
        except (TypeError, ValueError):
            issues.append(
                _issue(name, "other", f"{name} is not valid JSON; it was ignored")
            )
            data[name] = None

    # Missing required setup fields: reported, never blocking.
    missing = [name for name in REQUIRED_FIELDS if _is_empty(data.get(name))]
    for name in missing:
        issues.append(
            _issue(
                name,
                "missing_field",
                f"{name} is missing; the book was generated with what exists",
            )
        )

    # edition_label: optional, but its absence changes the package name.
    if _is_empty(data.get("edition_label")):
        issues.append(
            _issue(
                "edition_label",
                "missing_field",
                "edition_label is empty; the package name falls back to "
                "the conference title",
            )
        )

    # Optional text pages: an empty foreword/intro is reported (T032).
    for name in OPTIONAL_TEXT_FIELDS:
        if _is_empty(data.get(name)):
            page = "foreword page" if name == "foreword_text" else "intro page"
            issues.append(
                _issue(
                    name,
                    "missing_field",
                    f"{name} is empty; the {page} is omitted",
                )
            )

    # Design validation against the catalog (T043): never crash, never fall back.
    design = None
    slug = data.get("design_slug")
    if not _is_empty(slug):
        row_design = connection.get_design(conn, slug)
        if row_design is None:
            issues.append(
                _issue(
                    "design_slug",
                    "other",
                    f"design_slug '{slug}' does not reference an existing "
                    "Design; no design was substituted",
                )
            )
        else:
            design = dict(row_design)

    return ConferenceSetup(
        conference_id=conference_id,
        data=data,
        missing_fields=missing,
        issues=issues,
        design=design,
    )