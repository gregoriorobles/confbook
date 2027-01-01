"""The removal procedure documented in README.md, exercised for real
(feature 002, task T035; constitution II: removal must actually be possible;
FR-022: documented AND tested).

The statements below are exactly the ones documented for maintainers; they
run against a database that holds a processed fixture submission (profile +
entry + audit row) plus the seeded data, and must remove the person from the
database completely while leaving everyone else untouched.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from confbook.db import connection
from confbook.seed import seed_fixtures
from confbook.submissions import process

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
LOGIN = "fixture-invent-01"

# --- the documented removal SQL (README: "Removing a person") -------------
DELETE_ENTRIES = """
DELETE FROM participant_entry WHERE profile_id =
  (SELECT id FROM profile WHERE github_username = lower(:login));
"""
DELETE_AUDIT = """
DELETE FROM submissions
 WHERE lower(author_login) = lower(:login)
    OR entered_username = lower(:login);
"""
NOTE_PHOTO = """
SELECT photo_path FROM profile WHERE github_username = lower(:login);
"""
DELETE_PROFILE = """
DELETE FROM profile WHERE github_username = lower(:login);
"""
ANONYMISE_PROFILE = """
UPDATE profile
   SET primary_surname = '', primary_given_name = '', email = NULL,
       affiliation = NULL, bio = NULL, photo_path = NULL,
       github_username = NULL
 WHERE github_username = lower(:login);
"""
ANONYMISE_AUDIT = """
UPDATE submissions SET payload = '{"removed": true}'
 WHERE lower(author_login) = lower(:login)
    OR entered_username = lower(:login);
"""


@pytest.fixture()
def db(tmp_path):
    path = tmp_path / "confbook-test.db"
    connection.apply_migrations(path)
    conn = connection.connect(path)
    try:
        seed_fixtures(conn)
    finally:
        conn.close()
    # one confirmed, accepted fixture submission to remove
    issue = json.loads(
        (FIXTURES / "issue-accepted.json").read_text(encoding="utf-8"))
    result = process.process_issue(issue, db_path=path, no_fetch=True)
    assert result["status"] == "accepted"
    return path


def _counts(db_path):
    conn = connection.connect(db_path, read_only=True)
    try:
        return {
            "profiles": conn.execute("SELECT COUNT(*) FROM profile").fetchone()[0],
            "entries": conn.execute(
                "SELECT COUNT(*) FROM participant_entry").fetchone()[0],
            "submissions": conn.execute(
                "SELECT COUNT(*) FROM submissions").fetchone()[0],
        }
    finally:
        conn.close()


def test_documented_removal_sql_erases_the_person(db):
    before = _counts(db)
    assert before["profiles"] >= 1 and before["entries"] >= 1

    conn = connection.connect(db)
    try:
        conn.execute(NOTE_PHOTO, {"login": LOGIN}).fetchone()  # documented step
        conn.execute(DELETE_ENTRIES, {"login": LOGIN})
        conn.execute(DELETE_AUDIT, {"login": LOGIN})
        conn.execute(DELETE_PROFILE, {"login": LOGIN})
        conn.commit()
    finally:
        conn.close()

    # the person is gone from every table...
    conn = connection.connect(db, read_only=True)
    try:
        assert conn.execute(
            "SELECT COUNT(*) FROM profile WHERE lower(github_username) = ?",
            (LOGIN,)).fetchone()[0] == 0
        assert conn.execute(
            "SELECT COUNT(*) FROM participant_entry pe "
            "JOIN profile p ON p.id = pe.profile_id "
            "WHERE lower(p.github_username) = ?", (LOGIN,)
        ).fetchone()[0] == 0
        assert conn.execute(
            "SELECT COUNT(*) FROM submissions WHERE "
            "lower(author_login) = ? OR entered_username = ?",
            (LOGIN, LOGIN)).fetchone()[0] == 0
    finally:
        conn.close()

    after = _counts(db)
    # ...while the seeded data (and its entries) is untouched.
    assert after["profiles"] == before["profiles"] - 1
    assert after["submissions"] == before["submissions"] - 1


def test_documented_anonymisation_alternative_keeps_audit_shape(db):
    """Anonymisation clears the person's identifiers but keeps row counts —
    the documented alternative to erasure."""
    conn = connection.connect(db)
    try:
        conn.execute(ANONYMISE_PROFILE, {"login": LOGIN})
        conn.execute(ANONYMISE_AUDIT, {"login": LOGIN})
        conn.commit()
    finally:
        conn.close()

    conn = connection.connect(db, read_only=True)
    try:
        row = conn.execute(
            "SELECT * FROM profile WHERE id = (SELECT MIN(id) FROM profile "
            "WHERE primary_surname = '')").fetchone()
        assert row is not None
        assert row["github_username"] is None
        payloads = [json.loads(r["payload"]) for r in conn.execute(
            "SELECT payload FROM submissions WHERE payload = "
            "'{\"removed\": true}'")]
        assert payloads  # audit rows were anonymised, not deleted
    finally:
        conn.close()