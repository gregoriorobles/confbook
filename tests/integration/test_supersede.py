"""US4 corrections and supersede (feature 002, task T034).

A participant corrects an accepted entry by resubmitting through the same
flow: the new issue supersedes the old one in place — exactly one entry per
person per conference remains (SC-008), the earlier issue stays as an audit
row in ``submissions``, and profile updates submitted for a later conference
never alter past participations (FR-016, SC-006). A close by anyone other
than the issue author never confirms (SC-011).
"""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pytest

from confbook.db import connection
from confbook.seed import seed_fixtures
from confbook.submissions import process

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
FENCE_RE = re.compile(r"```confbook-submission\n.*?\n```", re.S)

USERNAME = "fixture-invent-01"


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


def _rewrite_issue(doc, *, number=None, actor=None, payload=None):
    """Return a copy of an issue doc with a mutated fence payload."""
    doc = copy.deepcopy(doc)
    if number is not None:
        doc["number"] = number
    if actor is not None:
        doc["_event"]["actor_login"] = actor
    if payload is not None:
        body, count = FENCE_RE.subn(
            "```confbook-submission\n" + json.dumps(payload, indent=2,
                                                   ensure_ascii=False) +
            "\n```",
            doc["body"],
        )
        assert count == 1
        doc["body"] = body
    return doc


def _payload_of(doc):
    match = FENCE_RE.search(doc["body"])
    return json.loads(match.group(0).removeprefix("```confbook-submission\n")
                      .removesuffix("\n```"))


def _profile_id(db_path):
    conn = connection.connect(db_path, read_only=True)
    try:
        row = conn.execute(
            "SELECT id FROM profile WHERE github_username = ?", (USERNAME,)
        ).fetchone()
    finally:
        conn.close()
    assert row is not None, "fixture participant profile was not created"
    return row["id"]


def _entry(db_path, conference_id, profile_id):
    conn = connection.connect(db_path, read_only=True)
    try:
        rows = [tuple(row) for row in conn.execute(
            "SELECT * FROM participant_entry "
            "WHERE conference_id = ? AND profile_id = ?",
            (conference_id, profile_id),
        )]
    finally:
        conn.close()
    return rows


def _submission_row(db_path, issue_number):
    conn = connection.connect(db_path, read_only=True)
    try:
        row = conn.execute(
            "SELECT * FROM submissions WHERE issue_number = ?",
            (issue_number,),
        ).fetchone()
        return None if row is None else dict(row)
    finally:
        conn.close()


def test_author_resubmission_supersedes_in_place(db):
    """SC-008: a new issue from the same author replaces the entry — one row
    per person per conference, updated in place, with the old issue kept as
    an audit row."""
    first = _issue("issue-accepted.json")
    result = process.process_issue(first, db_path=db, no_fetch=True)
    assert result["status"] == "accepted"

    profile_id = _profile_id(db)
    entries_before = _entry(db, 1, profile_id)
    assert len(entries_before) == 1
    audit_before = _submission_row(db, first["number"])

    # The participant corrects two answers and resubmits as a NEW issue.
    payload = _payload_of(first)
    payload["answers"]["position"] = "Chief Abstract Officer"
    payload["answers"]["dietary"] = "vegetarian"
    second = _rewrite_issue(first, number=51, payload=payload)

    result = process.process_issue(second, db_path=db, no_fetch=True)
    assert result["status"] == "accepted"

    entries = _entry(db, 1, profile_id)
    assert len(entries) == 1, "exactly one entry per person per conference"
    row = entries[0]
    columns = [d["name"] for d in conn_columns(db, "participant_entry")]
    record = dict(zip(columns, row))
    answers = json.loads(record["answers"])
    assert answers["position"] == "Chief Abstract Officer"
    assert answers["dietary"] == "vegetarian"
    assert record["submission_issue"] == "#51"
    assert record["acceptance_status"] == "accepted"
    assert record["accepted_by"] == USERNAME
    assert record["accepted_at"]

    # The earlier issue remains as an audit row, untouched (audit trail).
    audit_after = _submission_row(db, first["number"])
    assert audit_after is not None
    assert audit_after["payload_hash"] == audit_before["payload_hash"]
    assert _submission_row(db, 51) is not None


def conn_columns(db_path, table):
    conn = connection.connect(db_path, read_only=True)
    try:
        return conn.execute(f"PRAGMA table_info({table})").fetchall()
    finally:
        conn.close()


def test_profile_update_for_new_conference_leaves_old_entry_unchanged(db):
    """FR-016 / SC-006: a profile update submitted for conference B leaves
    conference A's stored entry byte-identical."""
    first = _issue("issue-accepted.json")
    assert process.process_issue(first, db_path=db, no_fetch=True)["status"] \
        == "accepted"
    profile_id = _profile_id(db)
    entry_a_before = _entry(db, 1, profile_id)
    assert len(entry_a_before) == 1

    # Conference B is configured and activated by a maintainer.
    conf_setup = _issue("issue-conference-owner.json")
    assert process.process_issue(conf_setup, db_path=db, no_fetch=True)["status"] \
        == "accepted"
    conn = connection.connect(db, read_only=True)
    try:
        active = conn.execute(
            "SELECT id, title FROM conference WHERE is_active = 1"
        ).fetchone()
    finally:
        conn.close()
    conf_b = active["id"]
    assert conf_b != 1

    # The same participant submits for conference B with a new affiliation.
    payload = _payload_of(first)
    payload["conference"] = {"title": active["title"], "edition_label": "2027"}
    payload["profile"]["affiliation"] = "New Algorithmic Institute"
    payload["answers"] = {"position": "Senior Researcher",
                          "talk_format": "poster", "links": ""}
    issue_b = _rewrite_issue(first, number=52, payload=payload)

    result = process.process_issue(issue_b, db_path=db, no_fetch=True)
    assert result["status"] == "accepted", result.get("errors")

    # Profile carries the new affiliation...
    conn = connection.connect(db, read_only=True)
    try:
        affiliation = conn.execute(
            "SELECT affiliation FROM profile WHERE id = ?", (profile_id,)
        ).fetchone()["affiliation"]
    finally:
        conn.close()
    assert affiliation == "New Algorithmic Institute"

    # ...conference B has the new entry...
    entries_b = _entry(db, conf_b, profile_id)
    assert len(entries_b) == 1

    # ...and conference A's stored entry is untouched (FR-016).
    assert _entry(db, 1, profile_id) == entry_a_before


def test_close_by_non_author_never_confirms(db):
    """SC-011: confirmation requires the issue author's own close event;
    anyone else closing the issue changes nothing."""
    doc = _issue("issue-accepted.json")
    before_conn = connection.connect(db, read_only=True)
    try:
        before = {
            t: [tuple(r) for r in before_conn.execute(f"SELECT * FROM {t}")]
            for t in ("profile", "participant_entry", "submissions")
        }
    finally:
        before_conn.close()

    result = process.process_issue(_rewrite_issue(doc, actor="bystander-99"),
                                   db_path=db, no_fetch=True)
    assert result["status"] in ("not_confirmed", "noop"), result["status"]

    after_conn = connection.connect(db, read_only=True)
    try:
        after = {
            t: [tuple(r) for r in after_conn.execute(f"SELECT * FROM {t}")]
            for t in ("profile", "participant_entry", "submissions")
        }
    finally:
        after_conn.close()
    assert after == before