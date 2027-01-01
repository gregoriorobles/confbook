"""US2 adversarial-input guarantee (feature 002, task T026).

All input is hostile (constitution VII). This is the integration test that
proves it end to end:

* a submission whose free text carries LaTeX commands, SQL fragments and
  HTML/script markup is accepted as a *valid* submission (it is merely text),
  stored byte-for-byte verbatim, and later rendered as literal content —
  never interpreted (FR-018, US2 acceptance scenario 4);
* processing the submission changes no schema (sqlite_master identical);
* non-Latin scripts (CJK, Greek, Arabic, accents) are accepted unchanged.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from confbook.book.escaping import latex_escape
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
    """Mutate the fenced payload in place, keeping the issue shape intact."""
    m = FENCE_RE.search(doc["body"])
    payload = json.loads(m.group(0).split("\n", 1)[1].rsplit("\n```", 1)[0])
    mutate(payload)
    new_fence = ("```confbook-submission\n"
                 + json.dumps(payload, indent=2, ensure_ascii=False)
                 + "\n```")
    doc["body"] = doc["body"].replace(m.group(0), new_fence)
    return doc


def _schema_dump(db_path):
    conn = connection.connect(db_path, read_only=True)
    try:
        return [tuple(row) for row in conn.execute(
            "SELECT type, name, sql FROM sqlite_master ORDER BY type, name")]
    finally:
        conn.close()


def _stored_participant(db_path):
    conn = connection.connect(db_path, read_only=True)
    try:
        profile = conn.execute(
            "SELECT * FROM profile WHERE github_username = 'fixture-invent-01'"
        ).fetchone()
        entry = conn.execute(
            """SELECT pe.answers FROM participant_entry pe
               JOIN profile p ON p.id = pe.profile_id
               WHERE p.github_username = 'fixture-invent-01'"""
        ).fetchone()
        return profile, entry
    finally:
        conn.close()


def test_hostile_text_is_accepted_stored_verbatim_and_renders_literal(db):
    doc = _issue("issue-hostile-text.json")
    bio = json.loads(FENCE_RE.search(doc["body"]).group(0)
                     .split("\n", 1)[1].rsplit("\n```", 1)[0])
    hostile_bio = bio["profile"]["bio"]
    assert "\\usepackage" in hostile_bio and "<script>" in hostile_bio

    schema_before = _schema_dump(db)
    result = process.process_issue(doc, db_path=db, no_fetch=True)
    assert result["status"] == "accepted", result["errors"]

    profile, entry = _stored_participant(db)
    # Verbatim storage: the hostile characters survive byte-for-byte…
    assert profile["bio"] == hostile_bio
    assert profile["primary_given_name"] == "林"  # non-Latin script accepted
    answers = json.loads(entry["answers"])
    assert answers["position"] == "\\label{hack} \\\\author{me}"

    # …and when rendered into the LaTeX book they are literal text, not
    # commands: the escape pass neutralises every LaTeX metacharacter.
    escaped = latex_escape(answers["position"])
    assert "\\textbackslash" in escaped
    assert "\\{" in escaped and "\\}" in escaped
    assert "\\label{" not in escaped  # no live command survives escaping
    # SQL fragments and markup are inert text in LaTeX; verbatim storage
    # keeps them auditable, escaping renders them literally, and they can
    # never execute against the committed database (parameterized writes
    # only — see the contract suite).
    assert "DROP TABLE" in profile["bio"]
    assert "DROP TABLE" in latex_escape(profile["bio"])
    assert "<script>" in latex_escape(profile["bio"])

    # Processing never alters the schema.
    assert _schema_dump(db) == schema_before


def test_non_latin_scripts_round_trip_unchanged(db):
    doc = _issue("issue-accepted.json")

    def multilingual(p):
        p["profile"]["primary_given_name"] = "Σοφία"
        p["profile"]["primary_surname"] = "المعتمدة"
        p["profile"]["affiliation"] = "日本語大学"
        p["answers"]["links"] = "https://example.org/Σοφία"

    result = process.process_issue(_reencoded(doc, multilingual),
                                   db_path=db, no_fetch=True)
    assert result["status"] == "accepted", result["errors"]

    profile, entry = _stored_participant(db)
    assert profile["primary_given_name"] == "Σοφία"
    assert profile["primary_surname"] == "المعتمدة"
    assert profile["affiliation"] == "日本語大学"
    assert json.loads(entry["answers"])["links"] == "https://example.org/Σοφία"