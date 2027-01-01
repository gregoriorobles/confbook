"""US2 rejection flows (feature 002, task T022).

Every rejection path must name every error, reply in the issue, and store
nothing: no profile write, no participant_entry, no answers. The rejected
submissions audit row is the only trace (by design — it is the audit trail,
not participant data).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from confbook.db import connection
from confbook.seed import seed_fixtures
from confbook.submissions import process

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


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


def _data_state(db_path):
    """Full contents of every table a submission may write participant data into."""
    conn = connection.connect(db_path, read_only=True)
    try:
        return {
            table: [tuple(row) for row in
                    conn.execute(f"SELECT * FROM {table} ORDER BY 1, 2")]
            for table in ("profile", "participant_entry", "conference", "issues")
        }
    finally:
        conn.close()


# (fixture, substring that must appear in one of the named errors)
SIMPLE_REJECTIONS = [
    ("issue-mismatch.json", "does not match the issue author"),
    ("issue-missing-surname.json", "primary surname"),
    ("issue-missing-affiliation.json", "affiliation"),
    ("issue-bad-email.json", "not a valid email address"),
    ("issue-bad-nationality.json", "not a recognised nationality"),
    ("issue-missing-answer.json", "position"),
    ("issue-no-fence.json", "missing or malformed"),
    ("issue-duplicate-fence.json", "duplicated"),
    ("issue-malformed-json.json", "not valid JSON"),
]


@pytest.mark.parametrize("filename,expected_error", SIMPLE_REJECTIONS)
def test_rejection_names_error_stores_nothing_and_replies(db, filename,
                                                          expected_error):
    before = _data_state(db)
    result = process.process_issue(_issue(filename), db_path=db, no_fetch=True)

    assert result["status"] == "rejected"
    assert result["errors"], "every rejection names at least one error"
    assert any(expected_error in err for err in result["errors"]), result["errors"]

    # The reply in the issue lists every error (constitution II: every
    # submission gets a reply, and a rejection must be explained).
    comment = result["comment"] or ""
    for err in result["errors"]:
        assert err in comment

    # Nothing was stored: no profile, entry, conference or issue writes.
    assert _data_state(db) == before


def _update_field_definitions(db_path, mutate):
    conn = connection.connect(db_path)
    try:
        row = conn.execute(
            "SELECT field_definitions FROM conference WHERE is_active = 1"
        ).fetchone()
        defs = json.loads(row["field_definitions"])
        mutate(defs)
        conn.execute(
            "UPDATE conference SET field_definitions = ? WHERE is_active = 1",
            (json.dumps(defs),),
        )
        conn.commit()
    finally:
        conn.close()


def test_choice_answer_outside_choices_is_rejected(db):
    _update_field_definitions(
        db,
        lambda defs: defs.append({
            "id": "talk_format", "label": "Presentation format",
            "type": "choice", "choices": ["oral", "poster"], "required": False,
        }),
    )
    before = _data_state(db)
    result = process.process_issue(_issue("issue-bad-choice.json"),
                                   db_path=db, no_fetch=True)

    assert result["status"] == "rejected"
    assert any("talk_format" in err for err in result["errors"]), result["errors"]
    assert _data_state(db) == before


def test_answer_over_length_limit_is_rejected(db):
    def shrink(defs):
        for d in defs:
            if d["id"] == "position":
                d["max_length"] = 20

    _update_field_definitions(db, shrink)
    before = _data_state(db)
    result = process.process_issue(_issue("issue-answer-too-long.json"),
                                   db_path=db, no_fetch=True)

    assert result["status"] == "rejected"
    assert any("over the 20-character limit" in err
               for err in result["errors"]), result["errors"]
    assert _data_state(db) == before


def test_photo_nofetch_is_named_rejected_then_clean_resubmission_accepted(db):
    """SC-013: with fetching disabled a photo_url is rejected by name and
    nothing is stored; the identical submission without a photo_url is accepted."""
    before = _data_state(db)
    result = process.process_issue(_issue("issue-photo-nofetch.json"),
                                   db_path=db, no_fetch=True)

    assert result["status"] == "rejected"
    assert any("photo fetching is disabled" in err
               for err in result["errors"]), result["errors"]
    assert result["comment"] and "photo" in result["comment"]
    # Not even the profile was written — a rejected submission stores nothing.
    assert _data_state(db) == before

    clean = process.process_issue(_issue("issue-photo-clean.json"),
                                  db_path=db, no_fetch=True)
    assert clean["status"] == "accepted"
    assert clean["errors"] == []