"""R11 / FR-006 determinism: the same committed data produces byte-identical
LaTeX sources and an identical sources_hash across runs, so regeneration noise
is measurable. Compilation is skipped (the hash covers sources/ only)."""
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


def test_same_data_yields_identical_sources_and_hash(seeded):
    conn, tmp_path = seeded
    r1 = generate(conn, out_dir=tmp_path / "out1", compile_pdf=False)
    r2 = generate(conn, out_dir=tmp_path / "out2", compile_pdf=False)

    assert r1.status == "completed" and r2.status == "completed"
    # Identical sources hash (FR-006).
    assert r1.sources_hash == r2.sources_hash
    # Byte-identical sources, not merely an equal hash.
    s1 = _snapshot(r1.package_dir / "sources")
    s2 = _snapshot(r2.package_dir / "sources")
    assert s1, "sources must not be empty"
    assert s1 == s2