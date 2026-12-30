"""Re-validation of accepted answers and links before compilation (T030).

Constitution VII: all input is hostile. Answers are validated against the
conference ``field_definitions`` at acceptance time (data-model.md), but
generation re-validates them as defence-in-depth and records every problem as
exactly one issue row (FR-017). Validation never raises and never blocks (FR-016):
a bad answer is *reported*, the entry still renders.

A field definition is a mapping ``{"id", "label", "type", "required", ...}``.
The ``type`` drives the checks:

* ``required`` and the answer is empty  -> a missing-answer issue;
* ``type`` in ``link``/``url`` and the value is not an ``http(s)`` URL
                                          -> a malformed-link issue;
* ``type`` ``choice`` and the value is not among ``choices``
                                          -> an invalid-choice issue.

Everything else is a plain text answer and needs no check here (escaping and
omission of empty elements are handled by ``content.py``).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Mapping, Optional, Sequence

#: Field ``type`` values whose answer must be a well-formed http(s) URL.
LINK_TYPES = frozenset({"link", "url"})

#: A permissive but honest URL shape: an http(s) scheme followed by a
#: non-space run. We do not fetch or resolve links (FR-005: no network);
#: this only rejects obviously-malformed input such as "not a url at all".
_URL_RE = re.compile(r"^https?://\S+$", re.IGNORECASE)

#: Issue category recorded for every validation finding. The ``issue`` table's
#: category enum (data-model.md) has no link/choice-specific value, so all
#: answer-validation findings are reported as ``malformed_answer``.
CATEGORY = "malformed_answer"


@dataclass(frozen=True)
class ValidationIssue:
    """One validation finding, ready to become a :class:`ReportItem`."""

    field: str
    category: str
    detail: str


def _is_empty(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _is_valid_link(text: str) -> bool:
    return bool(_URL_RE.match(text.strip()))


def _as_definitions(field_definitions: Any) -> list[Mapping[str, Any]]:
    """Coerce ``field_definitions`` to a list of mappings, ignoring junk."""
    if not isinstance(field_definitions, Sequence) or isinstance(
        field_definitions, (str, bytes)
    ):
        return []
    return [f for f in field_definitions if isinstance(f, Mapping)]


def validate_answers(
    answers: Any,
    field_definitions: Any,
) -> list[ValidationIssue]:
    """Check one entry's answers against the conference field definitions.

    ``answers`` is the parsed answer mapping (``{}`` when absent);
    ``field_definitions`` is the conference's parsed field list (``None`` or a
    list of mappings). Returns one :class:`ValidationIssue` per problem; an
    empty list means the answers are clean. Never raises.
    """
    issues: list[ValidationIssue] = []
    if not isinstance(answers, Mapping):
        return issues

    for field in _as_definitions(field_definitions):
        field_id = str(field.get("id") or "").strip()
        if not field_id:
            continue
        label = str(field.get("label") or field_id)
        ftype = str(field.get("type") or "text").strip().lower()
        required = bool(field.get("required"))
        value = answers.get(field_id)

        if _is_empty(value):
            if required:
                issues.append(
                    ValidationIssue(
                        field=field_id,
                        category=CATEGORY,
                        detail=f"required answer '{label}' is missing",
                    )
                )
            continue

        text = value if isinstance(value, str) else str(value)

        if ftype in LINK_TYPES:
            if not _is_valid_link(text):
                issues.append(
                    ValidationIssue(
                        field=field_id,
                        category=CATEGORY,
                        detail=(
                            f"answer '{label}' is not a valid link "
                            "(expected an http:// or https:// URL)"
                        ),
                    )
                )
        elif ftype == "choice":
            choices = field.get("choices")
            if isinstance(choices, Sequence) and not isinstance(
                choices, (str, bytes)
            ):
                allowed = {str(c) for c in choices}
                if text.strip() not in allowed:
                    issues.append(
                        ValidationIssue(
                            field=field_id,
                            category=CATEGORY,
                            detail=(
                                f"answer '{label}' is not one of the allowed "
                                "choices for this field"
                            ),
                        )
                    )

    return issues