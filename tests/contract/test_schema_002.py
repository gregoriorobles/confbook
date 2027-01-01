"""Contract test for migration 002 (feature 002, task T005).

Constitution III: the schema is versioned, every schema change ships with a
tested migration, and re-applying migrations is a no-op. Migration 002 adds
``profile.github_username`` (unique, nullable) and the ``submissions`` table
(data-model.md § Migration 002). These tests apply the real migrations to a
temporary database and exercise the structural constraints.
"""
from __future__ import annotations

import sqlite3

import pytest

from confbook.db import connection


@pytest.fixture()
def db(tmp_path):
    """A fresh temporary database with all migrations applied."""
    path = tmp_path / "confbook-test.db"
    connection.apply_migrations(path)
    return path


def _columns(db_path, table):
    conn = connection.connect(db_path)
    try:
        return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
    finally:
        conn.close()


def _insert_submission(conn, **overrides):
    values = {
        "issue_number": 1,
        "kind": "participant",
        "author_login": "fixture-invent-01",
        "payload": "{}",
        "payload_hash": "abc123",
    }
    values.update(overrides)
    columns = ["issue_number", "kind", "author_login", "payload",
               "payload_hash"]
    if "status" in overrides:
        columns.append("status")
    conn.execute(
        f"""INSERT INTO submissions ({", ".join(columns)})
            VALUES ({", ".join("?" for _ in columns)})""",
        tuple(values[column] for column in columns),
    )


def test_profile_has_github_username_column(db):
    assert "github_username" in _columns(db, "profile")


def test_github_username_is_unique_but_allows_multiple_nulls(db):
    conn = connection.connect(db)
    try:
        # Legacy/fixture rows keep NULL: SQLite permits multiple NULLs in a
        # unique index (data-model.md § Migration 002).
        conn.execute(
            "INSERT INTO profile (primary_surname, primary_given_name) "
            "VALUES ('Legacy', 'One')"
        )
        conn.execute(
            "INSERT INTO profile (primary_surname, primary_given_name) "
            "VALUES ('Legacy', 'Two')"
        )
        conn.execute(
            "INSERT INTO profile (primary_surname, primary_given_name, "
            "github_username) VALUES ('Named', 'One', 'fixture-invent-99')"
        )
        conn.commit()
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO profile (primary_surname, primary_given_name, "
                "github_username) VALUES ('Named', 'Two', 'fixture-invent-99')"
            )
    finally:
        conn.close()


def test_submissions_table_has_all_data_model_columns(db):
    expected = {
        "id", "issue_number", "kind", "author_login", "entered_username",
        "status", "payload", "payload_hash", "consent_text", "consent_at",
        "errors", "result_comment", "created_at", "processed_at",
    }
    assert expected <= _columns(db, "submissions")


def test_submissions_defaults_and_check_constraints(db):
    conn = connection.connect(db)
    try:
        _insert_submission(conn)
        conn.commit()
        row = conn.execute(
            "SELECT status FROM submissions WHERE issue_number = 1"
        ).fetchone()
        assert row["status"] == "pending"  # DEFAULT 'pending'

        with pytest.raises(sqlite3.IntegrityError):
            _insert_submission(conn, issue_number=2, kind="bogus")
        with pytest.raises(sqlite3.IntegrityError):
            _insert_submission(conn, issue_number=3, status="done")
        # UNIQUE(issue_number) — idempotency key (FR-013).
        with pytest.raises(sqlite3.IntegrityError):
            _insert_submission(conn, issue_number=1)
    finally:
        conn.close()


def test_valid_kinds_and_statuses_are_accepted(db):
    conn = connection.connect(db)
    try:
        _insert_submission(conn, issue_number=10, kind="conference")
        _insert_submission(conn, issue_number=11, kind="participant")
        conn.commit()
        conn.execute(
            "UPDATE submissions SET status = 'accepted' WHERE issue_number = 10"
        )
        conn.execute(
            "UPDATE submissions SET status = 'rejected' WHERE issue_number = 11"
        )
        conn.commit()  # no IntegrityError: the CHECK permits all three states
    finally:
        conn.close()


def test_migrations_are_idempotent(db):
    # Re-applying is a no-op via the schema_version table (constitution III).
    assert connection.apply_migrations(db) == []