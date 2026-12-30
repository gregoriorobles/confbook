"""Contract tests for the data access layer (T008).

Covers T008 (a)–(d): active Conference, Design via slug, accepted entries only
(FR-018), and generation_run rows read/written through the state machine
``queued -> running -> completed | failed``. Constitution VII: every statement
is parameterised — participant text containing quotes, backslashes or SQL
metacharacters round-trips as literal content, never interpreted.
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


@pytest.fixture()
def conn(db):
    c = connection.connect(db)
    try:
        yield c
    finally:
        c.close()


def _seed_design(c, slug="classic"):
    c.execute(
        "INSERT INTO design (slug, name, template_path) VALUES (?, ?, ?)",
        (slug, slug.title(), f"src/confbook/designs/{slug}/"),
    )
    c.commit()


def _seed_conference(c, *, title="Test Conf", active=1, slug="classic"):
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


def _seed_entry(c, conf, prof, status="accepted"):
    c.execute(
        "INSERT INTO participant_entry (conference_id, profile_id, acceptance_status)"
        " VALUES (?, ?, ?)",
        (conf, prof, status),
    )
    c.commit()


def _new_run(c, conf):
    return connection.create_generation_run(
        c, conference_id=conf, design_slug="classic", triggered_by="admin"
    )


# --- (a) the active Conference ------------------------------------------------


def test_get_active_conference(conn):
    _seed_design(conn)
    conf = _seed_conference(conn, title="Only Active")
    row = connection.get_active_conference(conn)
    assert row is not None
    assert row["id"] == conf
    assert row["title"] == "Only Active"


def test_get_active_conference_none_when_inactive(conn):
    _seed_design(conn)
    _seed_conference(conn, active=0)
    assert connection.get_active_conference(conn) is None


# --- (b) the Design via design_slug -------------------------------------------


def test_get_design_by_slug(conn):
    _seed_design(conn, slug="modern")
    row = connection.get_design(conn, "modern")
    assert row is not None
    assert row["name"] == "Modern"


def test_get_design_unknown_slug_returns_none(conn):
    assert connection.get_design(conn, "nosuchdesign") is None


# --- (c) accepted entries only (FR-018) ----------------------------------------


def test_get_accepted_entries_filters_status_and_conference(conn):
    _seed_design(conn)
    conf_a = _seed_conference(conn, title="Conf A")
    conf_b = _seed_conference(conn, title="Conf B", active=0)
    p1 = _seed_profile(conn, "Accepted", "One")
    p2 = _seed_profile(conn, "Submitted", "Two")
    p3 = _seed_profile(conn, "Validated", "Three")
    p4 = _seed_profile(conn, "Rejected", "Four")
    p5 = _seed_profile(conn, "OtherConf", "Five")
    _seed_entry(conn, conf_a, p1, "accepted")
    _seed_entry(conn, conf_a, p2, "submitted")
    _seed_entry(conn, conf_a, p3, "validated")
    _seed_entry(conn, conf_a, p4, "rejected")
    _seed_entry(conn, conf_b, p5, "accepted")  # other conference: excluded

    rows = connection.get_accepted_entries(conn, conf_a)
    assert {r["primary_surname"] for r in rows} == {"Accepted"}
    row = rows[0]
    # Joined Profile columns the book builder needs, plus the stable
    # entry-id tie-break for deterministic sorting (data-model).
    assert row["profile_id"] == p1
    assert {"entry_id", "primary_given_name", "answers", "photo_path"} <= set(
        row.keys()
    )


def test_get_accepted_entries_empty_for_unknown_conference(conn):
    assert connection.get_accepted_entries(conn, 9999) == []


# --- Constitution VII: parameterised SQL ---------------------------------------


def test_participant_text_round_trips_literally(conn):
    # Quotes, backslashes and SQL metacharacters are data, never instructions.
    _seed_design(conn)
    conf = _seed_conference(conn)
    bio = r"100% \LaTeX{} $x^2$ & 'quote'; -- not SQL"
    conn.execute(
        "INSERT INTO profile (primary_surname, primary_given_name, bio)"
        " VALUES (?, ?, ?)",
        ("O'Brien", "Ada", bio),
    )
    conn.commit()
    prof = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    _seed_entry(conn, conf, prof, "accepted")

    row = connection.get_accepted_entries(conn, conf)[0]
    assert row["primary_surname"] == "O'Brien"
    assert row["bio"] == bio


# --- (d) generation_run state machine (T008d) ----------------------------------


def test_run_lifecycle_queued_running_completed(conn):
    _seed_design(conn)
    conf = _seed_conference(conn)
    run = _new_run(conn, conf)

    row = connection.get_generation_run(conn, run)
    assert row["status"] == "queued"
    assert row["started_at"] is None

    connection.start_generation_run(conn, run)
    row = connection.get_generation_run(conn, run)
    assert row["status"] == "running"
    assert row["started_at"] is not None

    connection.finish_generation_run(
        conn,
        run,
        status="completed",
        artifact_url="https://example.invalid/artifact",
        report_path="package/REPORT.md",
        sources_hash="abc123",
    )
    row = connection.get_generation_run(conn, run)
    assert row["status"] == "completed"
    assert row["finished_at"] is not None
    assert row["artifact_url"] == "https://example.invalid/artifact"
    assert row["report_path"] == "package/REPORT.md"
    assert row["sources_hash"] == "abc123"


def test_run_fails_from_running(conn):
    _seed_design(conn)
    conf = _seed_conference(conn)
    run = _new_run(conn, conf)
    connection.start_generation_run(conn, run)
    connection.finish_generation_run(conn, run, status="failed")
    assert connection.get_generation_run(conn, run)["status"] == "failed"


def test_run_queued_can_fail_without_starting(conn):
    # An internal error before the run starts must not orphan a queued row.
    _seed_design(conn)
    conf = _seed_conference(conn)
    run = _new_run(conn, conf)
    connection.finish_generation_run(conn, run, status="failed")
    assert connection.get_generation_run(conn, run)["status"] == "failed"


def test_invalid_transitions_rejected(conn):
    _seed_design(conn)
    conf = _seed_conference(conn)
    run = _new_run(conn, conf)

    # queued -> completed is not a transition.
    with pytest.raises(ValueError):
        connection.finish_generation_run(conn, run, status="completed")

    connection.start_generation_run(conn, run)

    # running -> running is not a transition.
    with pytest.raises(ValueError):
        connection.start_generation_run(conn, run)

    connection.finish_generation_run(conn, run, status="completed")

    # completed is terminal.
    with pytest.raises(ValueError):
        connection.finish_generation_run(conn, run, status="failed")
    with pytest.raises(ValueError):
        connection.start_generation_run(conn, run)


def test_finish_requires_completed_or_failed(conn):
    _seed_design(conn)
    conf = _seed_conference(conn)
    run = _new_run(conn, conf)
    connection.start_generation_run(conn, run)
    with pytest.raises(ValueError):
        connection.finish_generation_run(conn, run, status="running")
    with pytest.raises(ValueError):
        connection.finish_generation_run(conn, run, status="queued")


def test_unknown_run_id_rejected(conn):
    with pytest.raises(ValueError):
        connection.start_generation_run(conn, 9999)
    with pytest.raises(ValueError):
        connection.finish_generation_run(conn, 9999, status="failed")


def test_generation_reads_work_read_only(db):
    # T008: generation opens the committed database read-only; reads must work.
    c = connection.connect(db)
    try:
        _seed_design(c)
        conf = _seed_conference(c)
        prof = _seed_profile(c)
        _seed_entry(c, conf, prof, "accepted")
    finally:
        c.close()

    ro = connection.connect(db, read_only=True)
    try:
        assert connection.get_active_conference(ro) is not None
        assert len(connection.get_accepted_entries(ro, conf)) == 1
        with pytest.raises(sqlite3.OperationalError):
            ro.execute("UPDATE conference SET title = 'x'")
    finally:
        ro.close()