"""Unit tests for answer re-validation (T030; constitution VII, FR-016/FR-017).

Every business rule here gets an edge case: required-vs-optional empties,
valid-vs-malformed links, in-vs-out-of-range choices, and hostile non-mapping
input that must never raise.
"""
from __future__ import annotations

from confbook.book.validation import (
    CATEGORY,
    ValidationIssue,
    validate_answers,
)

DEFS = [
    {"id": "position", "label": "Position", "type": "text", "required": True},
    {"id": "links", "label": "Links", "type": "link", "required": False},
    {"id": "meal", "label": "Meal", "type": "choice", "required": False,
     "choices": ["veg", "meat", "fish"]},
]


def _fields(issues):
    return {i.field for i in issues}


def test_clean_answers_produce_no_issues():
    answers = {"position": "Professor", "links": "https://example.invalid/x",
               "meal": "veg"}
    assert validate_answers(answers, DEFS) == []


def test_missing_required_answer_is_reported():
    issues = validate_answers({"links": "https://example.invalid"}, DEFS)
    assert _fields(issues) == {"position"}
    assert all(i.category == CATEGORY for i in issues)


def test_blank_required_answer_is_reported_but_optional_empty_is_not():
    # position is required and blank -> issue; links is optional and blank -> fine.
    issues = validate_answers({"position": "   ", "links": ""}, DEFS)
    assert "position" in _fields(issues)
    assert "links" not in _fields(issues)


def test_malformed_link_is_reported():
    issues = validate_answers({"position": "Dr", "links": "not a url at all"},
                              DEFS)
    assert "links" in _fields(issues)


def test_valid_link_shapes_accepted():
    for url in ("http://example.invalid", "https://x.invalid/a?b=c",
                "HTTPS://X.INVALID", "http://localhost"):
        assert validate_answers({"position": "Dr", "links": url}, DEFS) == [], url


def test_invalid_choice_is_reported():
    issues = validate_answers({"position": "Dr", "meal": "pasta"}, DEFS)
    assert "meal" in _fields(issues)


def test_valid_choice_accepted():
    assert validate_answers({"position": "Dr", "meal": "fish"}, DEFS) == []


def test_optional_absent_fields_are_not_reported():
    # links + meal are optional and absent -> no issues.
    assert validate_answers({"position": "Dr"}, DEFS) == []


def test_non_mapping_answers_never_raise():
    for bad in (None, "string", 42, [], object()):
        assert validate_answers(bad, DEFS) == []


def test_junk_field_definitions_are_ignored():
    # Non-mapping entries and a definition without an id are skipped, never raise.
    defs = [None, "junk", 42, {"label": "no id"},
            {"id": "ok", "label": "Ok", "type": "link"}]
    issues = validate_answers({"ok": "not a url"}, defs)
    assert _fields(issues) == {"ok"}


def test_none_definitions_means_no_checks():
    assert validate_answers({"position": ""}, None) == []


def test_issue_shape_is_report_ready():
    issues = validate_answers({"links": "nope"}, DEFS)
    assert issues and all(isinstance(i, ValidationIssue) for i in issues)
    assert all(i.category == CATEGORY for i in issues)
    assert all(isinstance(i.field, str) and isinstance(i.detail, str)
               for i in issues)