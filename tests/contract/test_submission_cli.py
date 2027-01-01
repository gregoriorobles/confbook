"""Contract tests for the feature-002 CLI subcommands (feature 002, T011).

Contract: ``specs/002-participant-web-form/contracts/cli.md`` — flag
signatures, exit codes (0 for any processed status, 2 for internal error),
the result record shape, the comment file, and ``--no-fetch`` behaviour.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from confbook import cli
from confbook.db import connection
from confbook.seed import seed_fixtures

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "issue-accepted.json"


@pytest.fixture()
def db(tmp_path):
    path = tmp_path / "dev.db"
    connection.apply_migrations(path)
    conn = connection.connect(path)
    try:
        seed_fixtures(conn)
    finally:
        conn.close()
    return path


def test_accepted_flow_end_to_end(tmp_path, db, monkeypatch):
    monkeypatch.chdir(tmp_path)
    issue_path = FIXTURE
    report = tmp_path / "result.json"
    rc = cli.main([
        "process-submission", "--issue-file", str(issue_path),
        "--db", str(db), "--no-fetch", "--report", str(report),
        "--snapshot", str(tmp_path / "confbook.json"),
    ])
    assert rc == 0
    record = json.loads(report.read_text(encoding="utf-8"))
    assert record["issue_number"] == 42
    assert record["kind"] == "participant"
    assert record["status"] == "accepted"
    assert record["errors"] == []
    assert record["db_changed"] is True
    assert record["photo"] is None

    # The comment file is written next to the report (contracts/cli.md).
    comment = tmp_path / "submission-comment.md"
    assert comment.is_file()
    assert record["comment_file"] == str(comment)

    # Database state: accepted entry attributed to the issue author (FR-013,
    # SC-012 — automatic acceptance, no administrator step).
    conn = connection.connect(db, read_only=True)
    try:
        entry = conn.execute(
            """SELECT pe.acceptance_status, pe.accepted_by, pe.submission_issue
               FROM participant_entry pe
               JOIN profile p ON p.id = pe.profile_id
               WHERE p.github_username = 'fixture-invent-01'"""
        ).fetchone()
        assert entry["acceptance_status"] == "accepted"
        assert entry["accepted_by"] == "fixture-invent-01"
        assert "42" in (entry["submission_issue"] or "")
        sub = conn.execute(
            "SELECT status, consent_text, consent_at, payload_hash "
            "FROM submissions WHERE issue_number = 42"
        ).fetchone()
        assert sub["status"] == "accepted"
        assert sub["consent_text"]  # recorded consent (FR-005)
        assert sub["consent_at"]
        assert sub["payload_hash"]
    finally:
        conn.close()

    # The public snapshot was regenerated for the forms (FR-015).
    assert (tmp_path / "confbook.json").is_file()


def test_processing_the_same_issue_twice_is_a_noop(tmp_path, db, monkeypatch):
    monkeypatch.chdir(tmp_path)
    argv = [
        "process-submission", "--issue-file", str(FIXTURE),
        "--db", str(db), "--no-fetch",
        "--report", str(tmp_path / "result.json"),
        "--snapshot", str(tmp_path / "confbook.json"),
    ]
    assert cli.main(argv) == 0
    assert cli.main(argv) == 0  # second run: same result (FR-013)
    record = json.loads((tmp_path / "result.json").read_text(encoding="utf-8"))
    assert record["status"] == "noop"
    assert record["db_changed"] is False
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


def test_close_by_non_author_never_confirms(tmp_path, db, monkeypatch):
    monkeypatch.chdir(tmp_path)
    issue = json.loads(FIXTURE.read_text(encoding="utf-8"))
    issue["_event"] = {"actor_login": "someone-else", "action": "closed"}
    # Change the payload's affiliation so we can prove it was NOT applied.
    body = issue["body"]
    start = body.index("```confbook-submission\n") + len("```confbook-submission\n")
    end = body.index("\n```", start)
    payload = json.loads(body[start:end])
    payload["profile"]["affiliation"] = "Changed University"
    issue["body"] = body[:start] + json.dumps(payload) + body[end:]
    issue_path = tmp_path / "issue.json"
    issue_path.write_text(json.dumps(issue, ensure_ascii=False),
                          encoding="utf-8")

    report = tmp_path / "result.json"
    rc = cli.main([
        "process-submission", "--issue-file", str(issue_path),
        "--db", str(db), "--no-fetch", "--report", str(report),
        "--snapshot", str(tmp_path / "confbook.json"),
    ])
    assert rc == 0
    record = json.loads(report.read_text(encoding="utf-8"))
    assert record["status"] == "not_confirmed"
    assert (tmp_path / "submission-comment.md").is_file()

    conn = connection.connect(db, read_only=True)
    try:
        row = conn.execute(
            "SELECT affiliation FROM profile WHERE github_username = "
            "'fixture-invent-01'"
        ).fetchone()
        assert row["affiliation"] != "Changed University"  # nothing applied
    finally:
        conn.close()


def test_photo_url_with_no_fetch_is_a_named_rejection(tmp_path, db,
                                                      monkeypatch):
    monkeypatch.chdir(tmp_path)
    issue = json.loads(FIXTURE.read_text(encoding="utf-8"))
    body = issue["body"]
    start = body.index("```confbook-submission\n") + len("```confbook-submission\n")
    end = body.index("\n```", start)
    payload = json.loads(body[start:end])
    payload["profile"]["photo_url"] = "https://example.org/jane.jpg"
    issue["body"] = body[:start] + json.dumps(payload) + body[end:]
    issue_path = tmp_path / "issue-photo.json"
    issue_path.write_text(json.dumps(issue, ensure_ascii=False),
                          encoding="utf-8")

    report = tmp_path / "result.json"
    rc = cli.main([
        "process-submission", "--issue-file", str(issue_path),
        "--db", str(db), "--no-fetch", "--report", str(report),
        "--snapshot", str(tmp_path / "confbook.json"),
    ])
    assert rc == 0
    record = json.loads(report.read_text(encoding="utf-8"))
    assert record["status"] == "rejected"
    assert any("photo fetching is disabled" in e for e in record["errors"])


def test_missing_issue_file_is_an_internal_error(tmp_path, db):
    rc = cli.main([
        "process-submission", "--issue-file", str(tmp_path / "nope.json"),
        "--db", str(db), "--no-fetch",
        "--report", str(tmp_path / "result.json"),
    ])
    assert rc == 2


def test_report_defaults_to_stdout(tmp_path, db, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    rc = cli.main([
        "process-submission", "--issue-file", str(FIXTURE),
        "--db", str(db), "--no-fetch", "--snapshot",
        str(tmp_path / "confbook.json"),
    ])
    assert rc == 0
    record = json.loads(capsys.readouterr().out)
    assert record["status"] == "accepted"
    assert record["comment_file"] == str(Path("submission-comment.md"))


def test_issue_without_a_confbook_label_is_a_silent_noop(tmp_path, db,
                                                         monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    issue = json.loads(FIXTURE.read_text(encoding="utf-8"))
    issue["labels"] = [{"name": "bug"}]
    issue_path = tmp_path / "issue-unlabelled.json"
    issue_path.write_text(json.dumps(issue, ensure_ascii=False),
                          encoding="utf-8")
    rc = cli.main([
        "process-submission", "--issue-file", str(issue_path),
        "--db", str(db), "--no-fetch",
    ])
    assert rc == 0
    record = json.loads(capsys.readouterr().out)
    assert record["status"] == "noop"
    assert not (tmp_path / "submission-comment.md").exists()


def test_export_site_data_cli(tmp_path, db):
    out = tmp_path / "confbook.json"
    rc = cli.main(["export-site-data", "--db", str(db), "--out", str(out)])
    assert rc == 0
    snap = json.loads(out.read_text(encoding="utf-8"))
    assert set(snap) == {"generated_at", "active_conference", "designs",
                         "profiles", "countries_version"}


def test_db_flag_is_required():
    with pytest.raises(SystemExit):
        cli.main(["process-submission", "--issue-file", "x.json"])