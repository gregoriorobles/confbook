"""Contract: the generated package matches the layout contract (T013).

``sources/`` holds only editable LaTeX + the design fragment + per-participant
content; images live under ``images/``; build byproducts never leak into
``sources/``.
"""
from __future__ import annotations

import pytest

from confbook import seed
from confbook.book.generator import generate
from confbook.db import connection


@pytest.fixture()
def pkg(tmp_path):
    path = tmp_path / "confbook.db"
    connection.apply_migrations(path)
    conn = connection.connect(path)
    seed.seed_fixtures(conn)
    result = generate(conn, out_dir=tmp_path / "out", compile_pdf=False)
    conn.close()
    assert result.status == "completed", result.error
    return result.package_dir


def test_required_layout_entries_present(pkg):
    assert (pkg / "sources" / "main.tex").is_file()
    assert (pkg / "sources" / "design.tex").is_file()
    assert (pkg / "sources" / "content").is_dir()
    assert (pkg / "sources" / "images").is_dir()
    assert (pkg / "COMPILE.txt").is_file()
    assert (pkg / "REPORT.md").is_file()


def test_content_holds_core_files(pkg):
    content = pkg / "sources" / "content"
    assert (content / "cover.tex").is_file()
    assert (content / "entries.tex").is_file()
    assert list(content.glob("*.tex")), "expected participant content files"


def test_sources_hold_no_build_byproducts(pkg):
    # LaTeX aux/log/byproducts must never be written into sources/ (T013).
    forbidden = ("*.aux", "*.log", "*.out", "*.toc", "*.fls", "*.fdb_latexmk")
    for pattern in forbidden:
        hits = list((pkg / "sources").rglob(pattern))
        assert not hits, f"build byproduct {pattern} leaked into sources/: {hits}"