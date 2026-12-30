"""Serialization & concurrency of generation runs (T036).

Two generation requests issued in quick succession must be processed one at a
time. The workflow serializes them with a concurrency group, and each
``generation_run`` moves through a strict state machine
(``queued -> running -> completed | failed``) so no run is lost or merged into
another. Invalid transitions and invalid statuses are rejected.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from confbook import seed
from confbook.db import connection

REPO = Path(__file__).resolve().parents[2]
WORKFLOW = REPO / ".github" / "workflows" / "generate-book.yml"


@pytest.fixture()
def seeded(tmp_path):
    path = tmp_path / "confbook.db"
    connection.apply_migrations(path)
    conn = connection.connect(path)
    ids = seed.seed_fixtures(conn)
    yield conn, ids["conference"]
    conn.close()


def _new_run(conn, conf_id):
    return connection.create_generation_run(
        conn, conference_id=conf_id, design_slug="classic", triggered_by="tester"
    )


def test_workflow_serializes_with_a_concurrency_group():
    """The generate-book workflow declares a concurrency group so two
    back-to-back dispatches cannot run at the same time."""
    text = WORKFLOW.read_text()
    assert "concurrency:" in text
    assert "group: generate-book" in text
    assert "cancel-in-progress: false" in text


def test_state_machine_happy_path(seeded):
    conn, conf_id = seeded
    run = _new_run(conn, conf_id)
    assert connection.get_generation_run(conn, run)["status"] == "queued"
    connection.start_generation_run(conn, run)
    assert connection.get_generation_run(conn, run)["status"] == "running"
    connection.finish_generation_run(conn, run, status="completed")
    assert connection.get_generation_run(conn, run)["status"] == "completed"


def test_two_consecutive_requests_are_each_tracked_and_completed(seeded):
    """Back-to-back generation requests are each their own run: both are
    recorded and run to completion, so neither is lost or mixed into the other.
    """
    conn, conf_id = seeded

    first = _new_run(conn, conf_id)
    connection.start_generation_run(conn, first)
    connection.finish_generation_run(conn, first, status="completed")

    second = _new_run(conn, conf_id)
    connection.start_generation_run(conn, second)
    connection.finish_generation_run(conn, second, status="completed")

    runs = {
        row["id"]: row["status"]
        for row in conn.execute("SELECT id, status FROM generation_run").fetchall()
    }
    # Exactly the two runs we created, each completed — nothing lost, nothing merged.
    assert runs == {first: "completed", second: "completed"}


def test_cannot_complete_straight_from_queued(seeded):
    conn, conf_id = seeded
    run = _new_run(conn, conf_id)
    with pytest.raises(ValueError):
        connection.finish_generation_run(conn, run, status="completed")


def test_terminal_run_rejects_further_transitions(seeded):
    conn, conf_id = seeded
    run = _new_run(conn, conf_id)
    connection.start_generation_run(conn, run)
    connection.finish_generation_run(conn, run, status="completed")
    with pytest.raises(ValueError):
        connection.finish_generation_run(conn, run, status="failed")


def test_invalid_status_rejected_by_schema(seeded):
    conn, conf_id = seeded
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO generation_run (conference_id, status) VALUES (?, ?)",
            (conf_id, "bogus"),
        )