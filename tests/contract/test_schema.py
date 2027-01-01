"""Contract test for the ConfBook schema and migrations (T007).

Constitution III: the schema is versioned, every schema change ships with a
tested migration, and "Processing the same issue twice MUST produce the same
result" (re-applying migrations is a no-op). These tests apply the real
migrations to a temporary database and exercise the structural constraints
declared in schema.sql / migrations/001_initial.sql.
"""
from __future__ import annotations

import sqlite3

import pytest

from confbook.db import connection

SIX_TABLES = {
    "design",
    "conference",
    "profile",
    "participant_entry",
    "generation_run",
    "issues",
}


@pytest.fixture()
def db(tmp_path):
    """A fresh temporary database with all migrations applied."""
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


def _table_names(c):
    return {
        r["name"]
        for r in c.execute("SELECT name, type FROM sqlite_master")
        if r["type"] == "table"
    }


def _columns(c, table):
    return {r["name"] for r in c.execute(f"PRAGMA table_info({table})")}


def _seed_design(c, slug="classic"):
    c.execute(
        "INSERT INTO design (slug, name, template_path) VALUES (?, ?, ?)",
        (slug, slug.title(), f"src/confbook/designs/{slug}/"),
    )
    c.commit()


def _seed_conference(c, *, active=1, slug="classic", title="Test Conf"):
    c.execute(
        "INSERT INTO conference (title, design_slug, is_active) VALUES (?, ?, ?)",
        (title, slug, active),
    )
    c.commit()
    return c.execute("SELECT last_insert_rowid()").fetchone()[0]


def _seed_profile(c, surname="Lovelace", given="Ada"):
    c.execute(
        "INSERT INTO profile (primary_surname, primary_given_name) VALUES (?, ?)",
        (surname, given),
    )
    c.commit()
    return c.execute("SELECT last_insert_rowid()").fetchone()[0]


# --- Structure ---------------------------------------------------------------


def test_all_six_tables_exist(conn):
    assert SIX_TABLES <= _table_names(conn)


def test_key_columns_present(conn):
    assert {
        "id", "title", "edition_label", "start_date", "end_date", "venue",
        "organizers", "foreword_text", "intro_text", "cover_images",
        "design_slug", "chart_settings", "field_definitions", "is_active",
    } <= _columns(conn, "conference")
    assert {
        "id", "primary_surname", "primary_given_name", "other_name_variants",
        "email", "affiliation", "bio", "photo_path", "nationality",
    } <= _columns(conn, "profile")
    assert {
        "id", "conference_id", "profile_id", "answers", "submission_issue",
        "acceptance_status", "accepted_at", "accepted_by",
    } <= _columns(conn, "participant_entry")
    assert {"slug", "name", "template_path"} <= _columns(conn, "design")
    assert {
        "id", "conference_id", "design_slug_snapshot", "triggered_by",
        "started_at", "finished_at", "status", "artifact_url", "report_path",
        "sources_hash",
    } <= _columns(conn, "generation_run")
    assert {
        "id", "generation_id", "participant_name", "profile_id", "category",
        "detail",
    } <= _columns(conn, "issues")


# --- Migration framework (constitution III) ---------------------------------


def test_reapplying_migrations_is_idempotent(db):
    # The fixture already applied migration 1; applying again must be a no-op.
    assert connection.apply_migrations(db) == []
    c = connection.connect(db)
    try:
        assert SIX_TABLES <= _table_names(c)
    finally:
        c.close()


def test_schema_version_tracked_and_queryable(db):
    c = connection.connect(db)
    try:
        versions = [
            r["version"]
            for r in c.execute("SELECT version FROM schema_version ORDER BY version")
        ]
        # 002 = feature 002 (submissions table + profile.github_username).
        assert versions == [1, 2]
    finally:
        c.close()


# --- Declared constraints ----------------------------------------------------


def test_only_one_active_conference(conn):
    _seed_design(conn)
    _seed_conference(conn, active=1, title="A")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO conference (title, is_active) VALUES ('B', 1)")
        conn.commit()


def test_design_slug_fk_enforced(conn):
    # conference.design_slug MUST reference a built-in Design that exists.
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO conference (title, design_slug, is_active) VALUES ('X', 'nosuch', 0)"
        )
        conn.commit()


def test_acceptance_status_enum_enforced(conn):
    _seed_design(conn)
    conf = _seed_conference(conn)
    prof = _seed_profile(conn)
    conn.execute(
        "INSERT INTO participant_entry (conference_id, profile_id, acceptance_status)"
        " VALUES (?, ?, 'accepted')",
        (conf, prof),
    )
    conn.commit()
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO participant_entry (conference_id, profile_id, acceptance_status)"
            " VALUES (?, ?, 'bogus')",
            (conf, prof),
        )
        conn.commit()


def test_one_entry_per_conference_profile(conn):
    _seed_design(conn)
    conf = _seed_conference(conn)
    prof = _seed_profile(conn)
    conn.execute(
        "INSERT INTO participant_entry (conference_id, profile_id) VALUES (?, ?)",
        (conf, prof),
    )
    conn.commit()
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO participant_entry (conference_id, profile_id) VALUES (?, ?)",
            (conf, prof),
        )
        conn.commit()


def test_participant_entry_foreign_keys_enforced(conn):
    # An entry MUST reference an existing Conference and Profile.
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO participant_entry (conference_id, profile_id) VALUES (9999, 9999)"
        )
        conn.commit()


def test_issues_category_enum_enforced(conn):
    _seed_design(conn)
    conf = _seed_conference(conn)
    run = connection.create_generation_run(
        conn, conference_id=conf, design_slug="classic", triggered_by="admin"
    )
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO issues (generation_id, category, detail) VALUES (?, 'nonsense', 'x')",
            (run,),
        )
        conn.commit()


def test_read_only_connection_rejects_writes(db):
    ro = connection.connect(db, read_only=True)
    try:
        with pytest.raises(sqlite3.OperationalError):
            ro.execute(
                "INSERT INTO design (slug, name, template_path) VALUES ('x', 'x', 'x')"
            )
    finally:
        ro.close()