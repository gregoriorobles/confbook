"""T042 / FR-019 design independence: switching Design changes ONLY design.tex.

main.tex and the whole content/ directory MUST stay byte-identical between the
classic and modern designs — the design is a pure presentation layer. This is
the contract that makes designs pluggable (and the book compilable first time
regardless of which design is selected).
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


def _tree(root):
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def test_switching_design_only_changes_design_tex(seeded):
    conn, tmp_path = seeded

    classic = generate(conn, out_dir=tmp_path / "classic",
                       design_slug="classic", compile_pdf=False)
    modern = generate(conn, out_dir=tmp_path / "modern",
                      design_slug="modern", compile_pdf=False)

    assert classic.status == "completed", classic.error
    assert modern.status == "completed", modern.error

    c_src = classic.package_dir / "sources"
    m_src = modern.package_dir / "sources"

    # main.tex is design-invariant.
    assert (c_src / "main.tex").read_bytes() == (m_src / "main.tex").read_bytes()

    # The entire content/ directory is byte-identical.
    c_content = _tree(c_src / "content")
    m_content = _tree(m_src / "content")
    assert c_content, "content must not be empty"
    assert c_content == m_content

    # design.tex differs — that is the whole point of switching.
    assert (c_src / "design.tex").read_bytes() != (m_src / "design.tex").read_bytes()


def test_both_builtin_designs_are_seeded(seeded):
    conn, _ = seeded
    # Designs are synced from src/confbook/designs/ at seed time; both
    # built-ins must be present for the switch to be meaningful.
    slugs = {r[0] for r in conn.execute("SELECT slug FROM design")}
    assert {"classic", "modern"} <= slugs