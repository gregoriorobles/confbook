"""Performance sanity check (T045).

Generating a book for ~100 accepted participants must finish comfortably
inside the 30-minute budget. This exercises the full source-generation
pipeline (validation, escaping, sorting, images, report) at scale.
"""
from __future__ import annotations

import time

import pytest

from confbook import seed
from confbook.book.generator import generate
from confbook.db import connection

# Generous upper bound; the real budget is 30 minutes. Measured runtime is
# typically a few seconds, so this asserts "with margin", not a tight ceiling.
PERF_BUDGET_SECONDS = 120
TARGET_PARTICIPANTS = 100


@pytest.fixture()
def seeded_with_100(tmp_path):
    path = tmp_path / "confbook.db"
    connection.apply_migrations(path)
    conn = connection.connect(path)
    ids = seed.seed_fixtures(conn)
    conf_id = ids["conference"]
    for i in range(TARGET_PARTICIPANTS):
        cur = conn.execute(
            "INSERT INTO profile (primary_surname, primary_given_name) VALUES (?, ?)",
            (f"Perfson{i}", f"Given{i}"),
        )
        pid = cur.lastrowid
        conn.execute(
            """INSERT INTO participant_entry
               (conference_id, profile_id, acceptance_status, accepted_at)
               VALUES (?, ?, 'accepted', '2026-01-01T00:00:00Z')""",
            (conf_id, pid),
        )
    conn.commit()
    yield conn, tmp_path
    conn.close()


def test_100_participants_generate_well_inside_budget(seeded_with_100):
    conn, tmp_path = seeded_with_100
    start = time.monotonic()
    result = generate(conn, out_dir=tmp_path / "out", compile_pdf=False)
    elapsed = time.monotonic() - start

    assert result.status == "completed", result.error
    accepted = conn.execute(
        "SELECT COUNT(*) FROM participant_entry WHERE acceptance_status='accepted'"
    ).fetchone()[0]
    assert accepted >= TARGET_PARTICIPANTS
    assert elapsed < PERF_BUDGET_SECONDS, (
        f"generation took {elapsed:.1f}s, over the {PERF_BUDGET_SECONDS}s budget"
    )