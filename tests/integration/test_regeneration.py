"""Regeneration after a late correction (T035).

A correction applied after the first generation must show up in the
regenerated book, while content unrelated to the corrected participant stays
byte-identical (US3 acceptance 2, FR-020, SC-007). Compilation is skipped;
the sources hash covers sources/ only.
"""
from __future__ import annotations

import pytest

from confbook import seed
from confbook.book.generator import generate
from confbook.db import connection


@pytest.fixture()
def seeded(tmp_path):
    path = tmp_path / "confbook.db"
    connection.apply_migrations(path)
    conn = connection.connect(path)
    seed.seed_fixtures(conn)
    try:
        yield conn, tmp_path
    finally:
        conn.close()


def _snapshot(sources_dir):
    """Byte content of every source file, keyed by relative POSIX path."""
    return {
        p.relative_to(sources_dir).as_posix(): p.read_bytes()
        for p in sorted(sources_dir.rglob("*"))
        if p.is_file()
    }


def test_late_affiliation_correction_is_reflected_on_regeneration(seeded):
    conn, tmp_path = seeded

    first = generate(conn, out_dir=tmp_path / "run1", compile_pdf=False)
    assert first.status == "completed", first.error

    # Apply one late affiliation correction through the acceptance path. This
    # stands in for the correction flow by updating the stored participant data
    # the generator renders: Profile.affiliation, which
    # connection.get_accepted_entries joins onto every accepted entry.
    row = conn.execute(
        "SELECT profile_id FROM participant_entry "
        "WHERE acceptance_status = 'accepted' ORDER BY id LIMIT 1"
    ).fetchone()
    assert row is not None, "seed produced no accepted entries"
    corrected = "Corrected Affiliation ZQX-77813"
    conn.execute(
        "UPDATE profile SET affiliation = ? WHERE id = ?",
        (corrected, row["profile_id"]),
    )
    conn.commit()

    second = generate(conn, out_dir=tmp_path / "run2", compile_pdf=False)
    assert second.status == "completed", second.error

    before = _snapshot(first.package_dir / "sources")
    after = _snapshot(second.package_dir / "sources")

    # The regenerated book reflects the correction...
    assert corrected in after["content/entries.tex"].decode("utf-8")
    assert corrected not in before["content/entries.tex"].decode("utf-8")

    # ...and its content otherwise matches the previous book: every file that
    # cannot carry a participant affiliation is byte-identical, and the run
    # recorded a new sources hash.
    for stable in (
        "main.tex",
        "design.tex",
        "content/cover.tex",
        "content/foreword.tex",
        "content/intro.tex",
    ):
        if stable in before:
            assert before[stable] == after.get(stable), f"{stable} changed unexpectedly"
    assert second.sources_hash != first.sources_hash