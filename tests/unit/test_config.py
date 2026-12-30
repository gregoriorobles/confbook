"""Unit tests for conference setup loading and validation (T009, T032, T043).

spec Assumptions: "if setup data is missing when generation is triggered, the
missing items are listed in the issues report and generation proceeds with what
exists". data-model.md: "Conference.design_slug MUST reference a built-in
Design that exists" — an invalid slug is reported, never a crash, never a
silent fallback (T043).
"""
from __future__ import annotations

import pytest

from confbook import config
from confbook.db import connection


@pytest.fixture()
def db(tmp_path):
    path = tmp_path / "confbook-test.db"
    connection.apply_migrations(path)
    return path


@pytest.fixture()
def conn(db):
    c = connection.connect(db)
    try:
        yield c
    finally:
        c.close()


def _seed_design(conn, slug="classic"):
    conn.execute(
        "INSERT INTO design (slug, name, template_path) VALUES (?, ?, ?)",
        (slug, slug.title(), f"src/confbook/designs/{slug}/"),
    )
    conn.commit()


def _seed_conference(conn, *, active=1, **fields):
    defaults = dict(
        title="Test Conference",
        edition_label="2027",
        start_date="2027-03-01",
        end_date="2027-03-05",
        venue="Test Venue",
        organizers="Test Organizers",
        foreword_text="Welcome.",
        intro_text="Introduction.",
        design_slug="classic",
        chart_settings='["nationalities", "affiliations"]',
        field_definitions='[{"id": "position", "label": "Position"}]',
        is_active=active,
    )
    defaults.update(fields)
    conn.execute(
        """INSERT INTO conference
           (title, edition_label, start_date, end_date, venue, organizers,
            foreword_text, intro_text, design_slug, chart_settings,
            field_definitions, is_active)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        tuple(defaults.values()),
    )
    conn.commit()
    return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


def test_loads_complete_active_setup(conn):
    _seed_design(conn)
    conf_id = _seed_conference(conn)
    setup = config.load_conference_setup(conn)
    assert setup.conference_id == conf_id
    assert setup.data["title"] == "Test Conference"
    assert setup.data["edition_label"] == "2027"
    assert setup.data["design_slug"] == "classic"
    assert setup.missing_fields == []
    assert setup.issues == []
    assert setup.design is not None and setup.design["slug"] == "classic"


def test_explicit_conference_id_overrides_active(conn):
    _seed_design(conn)
    _seed_conference(conn, title="Active", active=1)
    other = _seed_conference(conn, title="Historic", active=0)
    setup = config.load_conference_setup(conn, conference_id=other)
    assert setup.data["title"] == "Historic"


def test_no_active_conference_raises(conn):
    with pytest.raises(config.ConferenceNotFoundError):
        config.load_conference_setup(conn)


def test_unknown_conference_id_raises(conn):
    _seed_design(conn)
    with pytest.raises(config.ConferenceNotFoundError):
        config.load_conference_setup(conn, conference_id=42)


def test_missing_required_fields_reported_not_raised(conn):
    _seed_design(conn)
    _seed_conference(
        conn,
        edition_label=None,
        start_date=None,
        end_date=None,
        venue=None,
        organizers=None,
        foreword_text=None,
        intro_text=None,
    )
    setup = config.load_conference_setup(conn)
    assert {"start_date", "end_date", "venue", "organizers"} <= set(
        setup.missing_fields
    )
    issue_fields = {i["field"] for i in setup.issues}
    assert {
        "start_date",
        "end_date",
        "venue",
        "organizers",
        "edition_label",
        "foreword_text",
        "intro_text",
    } <= issue_fields
    assert all(i["category"] == "missing_field" for i in setup.issues)


def test_optional_text_empty_reported_as_omitted(conn):
    _seed_design(conn)
    _seed_conference(conn, foreword_text=None, intro_text="")
    setup = config.load_conference_setup(conn)
    details = {i["field"]: i["detail"] for i in setup.issues}
    assert "foreword page is omitted" in details["foreword_text"]
    assert "intro page is omitted" in details["intro_text"]
    # Optional fields are not part of "missing required" fields.
    assert setup.missing_fields == []


def test_json_fields_parsed(conn):
    _seed_design(conn)
    _seed_conference(conn)
    setup = config.load_conference_setup(conn)
    assert setup.data["chart_settings"] == ["nationalities", "affiliations"]
    assert setup.data["field_definitions"] == [
        {"id": "position", "label": "Position"}
    ]
    assert setup.data["cover_images"] is None


def test_malformed_json_reported_not_raised(conn):
    _seed_design(conn)
    _seed_conference(conn, chart_settings="{not json")
    setup = config.load_conference_setup(conn)
    assert setup.data["chart_settings"] is None
    assert any(
        i["field"] == "chart_settings" and i["category"] == "other"
        for i in setup.issues
    )


def test_invalid_design_slug_reported_no_fallback(conn):
    # T043: an unknown design is a setup-data problem — reported, never a
    # crash, never a silent fallback to another design. The schema FK
    # normally prevents this state; simulate a legacy/corrupt row.
    _seed_design(conn)
    conn.execute("PRAGMA foreign_keys = OFF")
    _seed_conference(conn, design_slug="nosuchdesign")
    conn.execute("PRAGMA foreign_keys = ON")
    setup = config.load_conference_setup(conn)
    assert setup.design is None
    assert any(
        i["field"] == "design_slug" and i["category"] == "other"
        for i in setup.issues
    )


def test_missing_design_slug_reported(conn):
    _seed_design(conn)
    _seed_conference(conn, design_slug=None)
    setup = config.load_conference_setup(conn)
    assert setup.design is None
    assert "design_slug" in setup.missing_fields
    assert any(
        i["field"] == "design_slug" and i["category"] == "missing_field"
        for i in setup.issues
    )