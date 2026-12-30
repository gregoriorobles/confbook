"""Deterministic entry ordering (T011).

data-model.md "Determinism notes": entries are ordered by "primary_surname
(case/accent-folded), then primary_given_name, then Participant entry.id as a
stable tie-break". Spec Assumptions: "a name without a distinct surname sorts
by its full recorded form".

Folding uses NFKD decomposition + combining-mark removal + casefold, so É == E,
Š == S, etc. Scripts without case or combining marks (CJK, Arabic, Greek) pass
through unchanged and still compare deterministically (codepoint order). The
entry-id tie-break makes the total order strict and regeneration-stable.
"""
from __future__ import annotations

import unicodedata
from typing import Iterable, Any


def fold_name_part(part: str | None) -> str:
    """Case/accent-fold a name component for comparison (never mutates it)."""
    if not part:
        return ""
    decomposed = unicodedata.normalize("NFKD", part)
    without_marks = "".join(
        ch for ch in decomposed if not unicodedata.combining(ch)
    )
    return without_marks.casefold()


def sort_key(
    primary_surname: str | None,
    primary_given_name: str | None,
    entry_id: int,
) -> tuple[str, str, int]:
    """The deterministic sort key for one participant entry.

    A name without a distinct surname sorts by its full recorded form (spec
    Assumptions); the entry id is the final, stable tie-break.
    """
    surname = fold_name_part(primary_surname)
    given = fold_name_part(primary_given_name)
    if not surname:
        full = " ".join(
            part
            for part in (primary_given_name, primary_surname)
            if part and part.strip()
        )
        surname = fold_name_part(full)
        given = ""
    return (surname, given, int(entry_id))


def sort_entries(entries: Iterable[Any]) -> list[Any]:
    """Return ``entries`` in deterministic order (input is not mutated).

    Each entry must support ``["primary_surname"]``, ``["primary_given_name"]``
    and ``["entry_id"]`` access (sqlite3.Row or dict both work).
    """
    return sorted(
        entries,
        key=lambda e: sort_key(
            e["primary_surname"], e["primary_given_name"], e["entry_id"]
        ),
    )