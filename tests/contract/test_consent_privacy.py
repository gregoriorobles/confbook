"""US3 consent & privacy contract (feature 002, task T027).

SC-004: every accepted submission row carries the recorded consent text and
a parseable ISO 8601 acceptance date; a submission without the consent block
is rejected with a named error and stores nothing. FR-003: the built-in
forms must not request prohibited data categories (private email beyond the
optional published one, phone number, identity documents, health data,
allergies); nationality and photo must be optional, never required.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

import pytest

from confbook.db import connection
from confbook.seed import seed_fixtures
from confbook.submissions import process

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
SITE = Path(__file__).resolve().parents[2] / "site"


@pytest.fixture()
def db(tmp_path):
    path = tmp_path / "confbook-test.db"
    connection.apply_migrations(path)
    conn = connection.connect(path)
    try:
        seed_fixtures(conn)
    finally:
        conn.close()
    return path


def _issue(filename):
    return json.loads((FIXTURES / filename).read_text(encoding="utf-8"))


def test_accepted_row_records_consent_text_and_iso_date(db):
    result = process.process_issue(_issue("issue-accepted.json"),
                                   db_path=db, no_fetch=True)
    assert result["status"] == "accepted"

    conn = connection.connect(db, read_only=True)
    try:
        row = conn.execute(
            "SELECT consent_text, consent_at, status FROM submissions"
        ).fetchone()
    finally:
        conn.close()

    assert row["status"] == "accepted"
    # SC-004: the exact accepted text and a parseable timestamp are stored.
    assert row["consent_text"], "consent_text must be non-empty"
    assert "public" in row["consent_text"].lower()
    datetime.fromisoformat(row["consent_at"])  # raises if not ISO 8601


def test_missing_consent_block_is_rejected_and_stores_nothing(db):
    conn = connection.connect(db, read_only=True)
    try:
        before_profiles = [tuple(r) for r in conn.execute(
            "SELECT * FROM profile ORDER BY id")]
        entries_before = conn.execute(
            "SELECT COUNT(*) AS n FROM participant_entry").fetchone()["n"]
    finally:
        conn.close()

    result = process.process_issue(_issue("issue-no-consent.json"),
                                   db_path=db, no_fetch=True)
    assert result["status"] == "rejected"
    assert any("consent" in err for err in result["errors"]), result["errors"]
    assert result["comment"] and "consent" in result["comment"]

    conn = connection.connect(db, read_only=True)
    try:
        after_profiles = [tuple(r) for r in conn.execute(
            "SELECT * FROM profile ORDER BY id")]
        entries_after = conn.execute(
            "SELECT COUNT(*) AS n FROM participant_entry").fetchone()["n"]
    finally:
        conn.close()
    assert after_profiles == before_profiles   # nothing stored
    assert entries_after == entries_before     # no new participant entries


# --------------------------------------------------------------------------
# FR-003 field audit — static markup of the built-in pages.

PROHIBITED_INPUT = re.compile(
    r"phone|\btel\b|passport|identity|document|health|medical|allerg|"
    r"dietary|birth|ssn|nationalid|id_number",
    re.I,
)


def _input_tags(html):
    """Every <input>/<select>/<textarea> tag with its attributes."""
    tags = re.findall(r"<(?:input|select|textarea)\b[^>]*>", html, re.I)
    return tags


def _attrs(tag, name):
    m = re.search(rf'\b{name}\s*=\s*"([^"]*)"', tag, re.I)
    return m.group(1) if m else None


def _field_id(tag):
    return _attrs(tag, "name") or _attrs(tag, "id") or ""


@pytest.mark.parametrize("page", ["register.html"])
def test_forms_request_no_prohibited_data_categories(page):
    html = (SITE / page).read_text(encoding="utf-8")
    for tag in _input_tags(html):
        field = _field_id(tag)
        ftype = (_attrs(tag, "type") or "").lower()
        assert not PROHIBITED_INPUT.search(field), \
            f"{page} requests a prohibited category: {field}"
        assert ftype != "tel", f"{page} has a telephone input: {field}"
        # An email field is allowed (the optional published contact, FR-008)
        # but must never be required (FR-003: no *private* email harvesting).
        if "email" in field:
            assert "required" not in tag.lower(), \
                f"{page}: email must stay optional"


@pytest.mark.parametrize("field", ["nationality", "photo_url"])
def test_nationality_and_photo_are_optional_and_labelled_optional(field):
    html = (SITE / "register.html").read_text(encoding="utf-8")
    tags = [t for t in _input_tags(html) if field in _field_id(t)]
    assert tags, f"register.html has no {field} input"
    for tag in tags:
        assert "required" not in tag.lower(), \
            f"{field} must never be required (FR-003)"
        # The input points at its hint element…
        described = _attrs(tag, "aria-describedby") or ""
        assert f"hint-{field}" in described, \
            f"{field} must reference its hint via aria-describedby"
        # …and the hint element pulls its text from strings.js.
        assert re.search(rf'data-string="hints\.[^"]*"', html), \
            "hint text must come from strings.js (FR-021)"

    # The hint text itself says "Optional" (FR-021: it lives in strings.js,
    # inside the hints block).
    strings_src = (SITE / "assets" / "strings.js").read_text(encoding="utf-8")
    hints_at = strings_src.find("hints:")
    assert hints_at != -1, "strings.js has no hints block"
    key = "photoUrl" if field == "photo_url" else field
    m = re.search(rf"\b{key}\s*:\s*(.{{0,240}})", strings_src[hints_at:], re.S)
    assert m, f"strings.js hints block has no {key} hint"
    assert "optional" in m.group(1).lower(), \
        f"{key} hint must label the field optional"


def test_consent_checkbox_starts_unticked_and_precedes_fields():
    """FR-004/FR-005: the warning block comes before any editable field and
    the consent checkbox is never ticked by default."""
    html = (SITE / "register.html").read_text(encoding="utf-8")
    warning_at = html.find("publicDataWarning")
    consent_at = html.find('id="consent"')
    first_field = html.find('name="github_username"')
    assert warning_at != -1 and consent_at != -1 and first_field != -1
    assert warning_at < first_field, "the public warning must precede fields"
    assert "checked" not in re.search(
        r"<input\b[^>]*id=\"consent\"[^>]*>", html, re.I).group(0).lower(), \
        "the consent checkbox must start unticked"