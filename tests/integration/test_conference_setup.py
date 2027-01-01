"""US5 conference-setup integration tests (feature 002, task T030).

SC-010: an OWNER-configured conference is upserted and activated — the
previously active conference is deactivated in the same transaction —
while CONTRIBUTOR/NONE authors are rejected with the named permission
error and change nothing. Invalid field definitions are rejected by name.
FR-026: changing a conference's field definitions leaves already-accepted
participant_entry.answers byte-identical.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from confbook.db import connection
from confbook.seed import seed_fixtures
from confbook.submissions import process

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
FENCE_RE = re.compile(r"```confbook-submission\n.*?\n```", re.S)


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


def _reencoded(doc, mutate):
    m = FENCE_RE.search(doc["body"])
    payload = json.loads(m.group(0).split("\n", 1)[1].rsplit("\n```", 1)[0])
    mutate(payload)
    new_fence = ("```confbook-submission\n"
                 + json.dumps(payload, indent=2, ensure_ascii=False)
                 + "\n```")
    doc["body"] = doc["body"].replace(m.group(0), new_fence)
    return doc


def _conference_state(db_path):
    conn = connection.connect(db_path, read_only=True)
    try:
        return [tuple(row) for row in conn.execute(
            "SELECT * FROM conference ORDER BY id")]
    finally:
        conn.close()


def test_owner_setup_is_upserted_and_activated_atomically(db):
    result = process.process_issue(_issue("issue-conference-owner.json"),
                                   db_path=db, no_fetch=True)
    assert result["status"] == "accepted", result["errors"]

    conn = connection.connect(db, read_only=True)
    try:
        conf = conn.execute(
            "SELECT * FROM conference "
            "WHERE title = 'Symposium on Synthetic Bibliography'"
        ).fetchone()
        assert conf is not None, "the new conference was not stored"
        assert conf["is_active"] == 1
        assert conf["design_slug"] == "modern"
        defs = json.loads(conf["field_definitions"])
        assert [d["id"] for d in defs] == ["position", "talk_format", "links"]

        # FR-025 / ux_conference_one_active: the previously active seeded
        # conference is retired — exactly one conference stays active.
        active = conn.execute(
            "SELECT COUNT(*) AS n FROM conference WHERE is_active = 1"
        ).fetchone()["n"]
        assert active == 1
        seeded = conn.execute(
            "SELECT is_active FROM conference WHERE id = 1").fetchone()
        assert seeded["is_active"] == 0

        row = conn.execute(
            "SELECT kind, status FROM submissions WHERE issue_number = 43"
        ).fetchone()
        assert (row["kind"], row["status"]) == ("conference", "accepted")
    finally:
        conn.close()


@pytest.mark.parametrize("filename", [
    "issue-conference-contributor.json",
    "issue-conference-none.json",
])
def test_non_writer_is_rejected_and_changes_nothing(db, filename):
    before = _conference_state(db)
    result = process.process_issue(_issue(filename), db_path=db, no_fetch=True)

    assert result["status"] == "rejected"
    assert any("write access" in err for err in result["errors"]), \
        result["errors"]
    assert result["comment"] and "write access" in result["comment"]
    # No conference data changes, not even a new row.
    assert _conference_state(db) == before


INVALID_DEFINITIONS = {
    "empty-list": [],
    "duplicate-ids": [
        {"id": "position", "label": "Position", "type": "text",
         "required": True},
        {"id": "position", "label": "Duplicated", "type": "text",
         "required": False},
    ],
    "invalid-type": [
        {"id": "audio_note", "label": "Audio note", "type": "audio",
         "required": False},
    ],
    "choice-without-choices": [
        {"id": "talk_format", "label": "Presentation format",
         "type": "choice", "choices": [], "required": False},
    ],
}


@pytest.mark.parametrize("case", sorted(INVALID_DEFINITIONS))
def test_invalid_field_definitions_are_rejected_by_name(db, case):
    doc = _issue("issue-conference-owner.json")
    _reencoded(doc, lambda p: p["conference"].update(
        field_definitions=INVALID_DEFINITIONS[case]))
    before = _conference_state(db)

    result = process.process_issue(doc, db_path=db, no_fetch=True)
    assert result["status"] == "rejected"
    assert result["errors"], "rejections must be named"
    assert _conference_state(db) == before


def test_changing_definitions_leaves_accepted_answers_untouched(db):
    """FR-026: the update fixture adds a 'dietary' field to the seeded
    conference; every accepted participant_entry.answers must stay
    byte-identical."""
    conn = connection.connect(db, read_only=True)
    try:
        answers_before = [row["answers"] for row in conn.execute(
            "SELECT answers FROM participant_entry ORDER BY id")]
    finally:
        conn.close()
    assert answers_before, "the seed must include accepted entries"

    result = process.process_issue(_issue("issue-conference-update.json"),
                                   db_path=db, no_fetch=True)
    assert result["status"] == "accepted", result["errors"]

    conn = connection.connect(db, read_only=True)
    try:
        answers_after = [row["answers"] for row in conn.execute(
            "SELECT answers FROM participant_entry ORDER BY id")]
        defs = json.loads(conn.execute(
            "SELECT field_definitions FROM conference WHERE id = 1"
        ).fetchone()["field_definitions"])
        active = conn.execute(
            "SELECT COUNT(*) AS n FROM conference WHERE is_active = 1"
        ).fetchone()["n"]
    finally:
        conn.close()

    assert answers_after == answers_before          # byte-identical
    assert "dietary" in [d["id"] for d in defs]     # definitions did change
    assert active == 1