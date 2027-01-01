"""Integration test for the US1 core journey (feature 002, task T014).

The spec's independent test: an invented participant completes the form with
complete, correct data, confirms the issue, and the data appears in the
database as an accepted participant entry with an acceptance reply in the
issue — no other capability needed.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from confbook.db import connection
from confbook.seed import seed_fixtures
from confbook.submissions import process

FIXTURE = (Path(__file__).resolve().parents[1] / "fixtures"
           / "issue-accepted.json")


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


def _issue(**overrides):
    issue = json.loads(FIXTURE.read_text(encoding="utf-8"))
    issue.update(overrides)
    return issue


def _entry_for(conn):
    return conn.execute(
        """SELECT pe.acceptance_status, pe.accepted_by, pe.submission_issue,
                  pe.answers
           FROM participant_entry pe
           JOIN profile p ON p.id = pe.profile_id
           WHERE p.github_username = 'fixture-invent-01'"""
    ).fetchone()


def test_confirmed_complete_submission_is_accepted(db):
    result = process.process_issue(_issue(), db_path=db, no_fetch=True)

    assert result["status"] == "accepted"
    assert result["kind"] == "participant"
    assert result["errors"] == []
    assert "accepted" in result["comment"].lower()

    conn = connection.connect(db, read_only=True)
    try:
        entry = _entry_for(conn)
        # Automatic acceptance, attributed to the issue author (FR-013,
        # SC-012 — no administrator step).
        assert entry["acceptance_status"] == "accepted"
        assert entry["accepted_by"] == "fixture-invent-01"
        assert entry["submission_issue"] == "#42"
        # The submitted answers are what got stored (supersede semantics).
        answers = json.loads(entry["answers"])
        assert answers["position"] == "Researcher"

        # The audit row records the outcome, the consent and the hash.
        sub = conn.execute(
            "SELECT status, consent_text, consent_at, payload_hash, errors "
            "FROM submissions WHERE issue_number = 42"
        ).fetchone()
        assert sub["status"] == "accepted"
        assert sub["consent_text"]  # FR-005: consent recorded
        assert sub["consent_at"]
        assert sub["payload_hash"]
        assert json.loads(sub["errors"]) == []

        # Profile stored separately from the answers (FR-014, constitution V).
        profile = conn.execute(
            "SELECT affiliation, nationality FROM profile "
            "WHERE github_username = 'fixture-invent-01'"
        ).fetchone()
        assert profile["affiliation"] == "Uppsala Algorithmic Studies"
        assert profile["nationality"] == "Sweden"
    finally:
        conn.close()


def test_processing_the_same_issue_twice_produces_the_same_result(db):
    first = process.process_issue(_issue(), db_path=db, no_fetch=True)
    assert first["status"] == "accepted"

    second = process.process_issue(_issue(), db_path=db, no_fetch=True)
    assert second["status"] == "noop"  # FR-013
    assert second["db_changed"] is False
    assert second["errors"] == []

    conn = connection.connect(db, read_only=True)
    try:
        count = conn.execute(
            """SELECT COUNT(*) AS n FROM participant_entry pe
               JOIN profile p ON p.id = pe.profile_id
               WHERE p.github_username = 'fixture-invent-01'"""
        ).fetchone()["n"]
        assert count == 1  # no duplicate entry
    finally:
        conn.close()


def test_unconfirmed_issues_store_nothing(db):
    # An issue that is still open is not confirmed (FR-011, constitution II).
    open_result = process.process_issue(
        _issue(state="open"), db_path=db, no_fetch=True
    )
    assert open_result["status"] == "not_confirmed"

    # A close by a non-author never confirms (SC-011).
    non_author = process.process_issue(
        _issue(_event={"actor_login": "someone-else", "action": "closed"}),
        db_path=db, no_fetch=True,
    )
    assert non_author["status"] == "not_confirmed"
    assert "not confirmed" in non_author["comment"].lower()

    conn = connection.connect(db, read_only=True)
    try:
        accepted = conn.execute(
            "SELECT COUNT(*) AS n FROM submissions WHERE status = 'accepted'"
        ).fetchone()["n"]
        assert accepted == 0  # nothing was accepted
        entry = _entry_for(conn)
        answers = json.loads(entry["answers"]) if entry["answers"] else {}
        # The seed fixture's answers are untouched by the unconfirmed runs.
        assert answers.get("position") != "Researcher"
    finally:
        conn.close()


def test_a_later_author_close_confirms_after_a_non_author_close(db):
    # Edge case: non-author closes first (nothing stored), the author reopens
    # and closes it themselves — only then is the submission confirmed.
    process.process_issue(
        _issue(_event={"actor_login": "someone-else", "action": "closed"}),
        db_path=db, no_fetch=True,
    )
    result = process.process_issue(_issue(), db_path=db, no_fetch=True)
    assert result["status"] == "accepted"