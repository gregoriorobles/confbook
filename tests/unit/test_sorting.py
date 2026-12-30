"""Unit tests for deterministic entry ordering (T011).

data-model.md "Determinism notes": "primary_surname (case/accent-folded), then
primary_given_name, then Participant entry.id as a stable tie-break"; spec
Assumptions: "a name without a distinct surname sorts by its full recorded form".
"""
from __future__ import annotations

from confbook.book import sorting


def _entry(entry_id: int, surname: str | None, given: str | None) -> dict:
    return {
        "entry_id": entry_id,
        "primary_surname": surname,
        "primary_given_name": given,
    }


def test_orders_by_surname_then_given_name():
    entries = [
        _entry(1, "Zoster", "Ada"),
        _entry(2, "Anand", "Zoe"),
        _entry(3, "Anand", "Bea"),
    ]
    ordered = sorting.sort_entries(entries)
    # Anand/Bea < Anand/Zoe < Zoster/Ada.
    assert [e["entry_id"] for e in ordered] == [3, 2, 1]


def test_accent_and_case_folding_make_ties():
    entries = [
        _entry(1, "Šajin", "Ivan"),
        _entry(2, "Sajin", "Ana"),
    ]
    # Šajin folds to Sajin; the given name breaks the tie (Ana < Ivan).
    assert [e["entry_id"] for e in sorting.sort_entries(entries)] == [2, 1]


def test_entry_id_is_the_final_tie_break():
    entries = [
        _entry(7, "Smith", "Ada"),
        _entry(3, "Smith", "Ada"),
        _entry(5, "Smith", "Ada"),
    ]
    assert [e["entry_id"] for e in sorting.sort_entries(entries)] == [3, 5, 7]


def test_mononym_sorts_by_full_recorded_form():
    # Spec Assumptions: a name without a distinct surname sorts by its full
    # recorded form.
    entries = [
        _entry(1, None, "Madonna"),
        _entry(2, "Anand", "Zoe"),
    ]
    # "madonna" > "anand" -> Anand first.
    assert [e["entry_id"] for e in sorting.sort_entries(entries)] == [2, 1]
    # Two mononyms order by their full form, then by entry id.
    mononyms = [
        _entry(1, "", "Zoe"),
        _entry(2, "", "Ada"),
    ]
    assert [e["entry_id"] for e in sorting.sort_entries(mononyms)] == [2, 1]


def test_mixed_scripts_are_deterministic_and_intact():
    entries = [
        _entry(2, "王", "小明"),
        _entry(1, "Smith", "Ada"),
    ]
    ordered = sorting.sort_entries(entries)
    # Latin 's' (U+0073) sorts before CJK (U+738B): deterministic codepoint
    # order, and CJK names are never corrupted by folding.
    assert [e["entry_id"] for e in ordered] == [1, 2]
    assert sorting.fold_name_part("王小明") == "王小明"


def test_empty_and_none_fields_do_not_crash():
    entries = [
        _entry(1, None, None),
        _entry(2, "", "  "),
    ]
    ordered = sorting.sort_entries(entries)
    assert len(ordered) == 2  # no exception; total order via entry id


def test_sort_does_not_mutate_input():
    entries = [_entry(2, "B", "x"), _entry(1, "A", "y")]
    original = list(entries)
    sorting.sort_entries(entries)
    assert entries == original