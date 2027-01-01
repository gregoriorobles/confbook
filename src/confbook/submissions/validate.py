"""Server-side re-validation of submission payloads (constitution VII).

The client-side checks in ``site/assets/form-core.js`` are UX only; every
rule here is re-checked at processing time regardless of what the page sent.
Each rule returns a human-named error string — the rejection reply lists
them (FR-010, SC-002). Rules and their FR/SC references come from
``specs/002-participant-web-form/data-model.md`` § Validation rules.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Iterable, Mapping

from ..book.validation import validate_answers

USERNAME_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

#: Repository write access for conference setup (research.md R5, FR-024).
WRITE_ASSOCIATIONS = frozenset({"OWNER", "MEMBER", "COLLABORATOR"})

_FIELD_TYPES = frozenset({"text", "link", "choice"})


def _is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def validate_participant(
    payload: Mapping[str, Any],
    *,
    author_login: str,
    field_definitions: Any,
    countries: Iterable[str],
) -> list[str]:
    """Validate a confirmed participant payload; return named errors.

    An empty list means the payload is acceptable. Never raises.
    """
    errors: list[str] = []
    countries_set = {str(c) for c in countries}

    # 1. Identity (FR-017, SC-009): the username must exist, be well-formed,
    #    and belong to the issue author.
    username = payload.get("github_username")
    if _is_blank(username) or not isinstance(username, str):
        errors.append("github_username is missing or empty")
    elif not USERNAME_RE.match(username):
        errors.append(
            f"github_username {username!r} is not a valid GitHub username"
        )
    elif username.strip().lower() != (author_login or "").strip().lower():
        errors.append(
            f"github_username {username!r} does not match the issue author "
            f"{author_login!r} — submissions must be made by the participant "
            f"themselves"
        )

    # 2. Profile completeness (FR-008) and field rules (R9, FR-008 email).
    profile = payload.get("profile")
    if not isinstance(profile, Mapping):
        errors.append("profile is missing or is not an object")
        profile = {}

    for key, label in (
        ("primary_surname", "primary surname"),
        ("primary_given_name", "primary given name"),
        ("affiliation", "affiliation"),
    ):
        if _is_blank(profile.get(key)):
            errors.append(f"profile.{key} ({label}) is required")

    variants = profile.get("other_name_variants")
    if variants is not None:
        if not isinstance(variants, list) or not all(
            isinstance(v, str) and v.strip() for v in variants
        ):
            errors.append(
                "profile.other_name_variants must be a list of non-empty "
                "strings"
            )

    email = profile.get("email")
    if not _is_blank(email):
        if not isinstance(email, str) or not EMAIL_RE.match(email):
            errors.append(
                f"profile.email {email!r} is not a valid email address"
            )

    nationality = profile.get("nationality")
    if not _is_blank(nationality):
        if not isinstance(nationality, str) or nationality not in countries_set:
            errors.append(
                f"nationality {nationality!r} is not a recognised nationality "
                f"(leave it empty if unsure)"
            )

    # 3. Answers against the active conference's field definitions.
    answers = payload.get("answers")
    if answers is None:
        answers = {}
    if not isinstance(answers, Mapping):
        errors.append("answers must be an object keyed by field id")
        answers = {}
    for issue in validate_answers(answers, field_definitions):
        errors.append(f"answer '{issue.field}': {issue.detail}")
    for field, value in answers.items():
        definition = _definition_for(field_definitions, str(field))
        max_length = (definition or {}).get("max_length")
        if isinstance(max_length, int) and isinstance(value, str):
            if len(value) > max_length:
                errors.append(
                    f"answer '{field}' is {len(value)} characters long, "
                    f"over the {max_length}-character limit"
                )

    # 4. Consent (FR-005, SC-004): recorded text + date, always.
    consent = payload.get("consent")
    if not isinstance(consent, Mapping):
        errors.append("consent is missing — the public-data notice must be "
                      "accepted for every submission")
    else:
        if _is_blank(consent.get("text")):
            errors.append("consent.text is missing or empty")
        accepted_at = consent.get("accepted_at")
        if not _parse_datetime(accepted_at):
            errors.append(
                "consent.accepted_at is missing or not an ISO 8601 timestamp"
            )

    return errors


def validate_conference(
    payload: Mapping[str, Any],
    *,
    author_association: str,
    design_slugs: Iterable[str],
) -> list[str]:
    """Validate a confirmed conference-setup payload; return named errors.

    The write-access gate (FR-024, SC-010) is checked here, on the server,
    from the issue payload — a crafted page cannot bypass it (constitution
    IV). Never raises.
    """
    errors: list[str] = []

    # 1. Write access (FR-024, SC-010, research.md R5).
    if author_association not in WRITE_ASSOCIATIONS:
        errors.append(
            f"conference setup requires repository write access — author "
            f"association {author_association!r} is not one of OWNER, MEMBER "
            f"or COLLABORATOR"
        )

    conference = payload.get("conference")
    if not isinstance(conference, Mapping):
        errors.append("conference is missing or is not an object")
        return errors

    # 2. Identity fields.
    for key in ("title", "edition_label"):
        if _is_blank(conference.get(key)):
            errors.append(f"conference.{key} is required")

    # 3. Dates: ISO, end >= start.
    start = _parse_date(conference.get("start_date"))
    end = _parse_date(conference.get("end_date"))
    if start is None:
        errors.append("conference.start_date is missing or not an ISO date")
    if end is None:
        errors.append("conference.end_date is missing or not an ISO date")
    if start is not None and end is not None and end < start:
        errors.append("conference.end_date must not be before start_date")

    # 4. Design must exist (schema: design_slug REFERENCES design(slug)).
    known_slugs = sorted(str(s) for s in design_slugs)
    design_slug = conference.get("design_slug")
    if design_slug not in known_slugs:
        errors.append(
            f"conference.design_slug {design_slug!r} is not a built-in "
            f"design (known: {', '.join(known_slugs) or 'none'})"
        )

    # 5. Field definitions: non-empty, well-formed list (FR-023).
    definitions = conference.get("field_definitions")
    if not isinstance(definitions, list) or not definitions:
        errors.append(
            "conference.field_definitions must be a non-empty list"
        )
        definitions = []
    seen_ids: set[str] = set()
    for index, field in enumerate(definitions):
        where = f"field_definitions[{index}]"
        if not isinstance(field, Mapping):
            errors.append(f"{where} is not an object")
            continue
        field_id = field.get("id")
        if not isinstance(field_id, str) or not field_id.strip():
            errors.append(f"{where}.id must be a non-empty string")
        elif field_id in seen_ids:
            errors.append(f"{where}.id {field_id!r} is duplicated")
        else:
            seen_ids.add(field_id)
        if _is_blank(field.get("label")):
            errors.append(f"{where}.label ({field_id!r}) is required")
        ftype = field.get("type")
        if ftype not in _FIELD_TYPES:
            errors.append(
                f"{where}.type {ftype!r} is not one of text, link, choice "
                f"(field {field_id!r})"
            )
        if not isinstance(field.get("required"), bool):
            errors.append(
                f"{where}.required must be a boolean (field {field_id!r})"
            )
        choices = field.get("choices")
        if ftype == "choice":
            if (not isinstance(choices, list) or not choices
                    or not all(isinstance(c, str) and c.strip()
                               for c in choices)):
                errors.append(
                    f"{where}.choices must be a non-empty list of strings "
                    f"for a choice field (field {field_id!r})"
                )
        elif choices not in (None, []):
            errors.append(
                f"{where}.choices must be null for non-choice types "
                f"(field {field_id!r})"
            )

    # 6. Activation flag.
    if not isinstance(conference.get("activate"), bool):
        errors.append("conference.activate must be a boolean")

    return errors


def _definition_for(field_definitions: Any, field_id: str) -> Mapping | None:
    if not isinstance(field_definitions, list):
        return None
    for field in field_definitions:
        if isinstance(field, Mapping) and str(field.get("id")) == field_id:
            return field
    return None


def _parse_date(value: Any) -> date | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        return None


def _parse_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return datetime.fromisoformat(value.strip())
    except ValueError:
        return None