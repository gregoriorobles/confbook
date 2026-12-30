"""End-to-end generation test (T015).

Constitution (Development Workflow): "An end-to-end test MUST configure a
conference, process submissions from invented participants, generate the zip
and compile it." This is that test: it runs the FULL pipeline — seed (a
conference + submissions from invented participants, several deliberately
hostile), generate, real XeLaTeX compile, zip — and asserts every deliverable.

It is the slowest test by design (two XeLaTeX passes). The other integration
tests pass ``compile_pdf=False`` and stay fast.
"""
from __future__ import annotations

import zipfile

import pytest

from confbook import seed
from confbook.book.generator import generate
from confbook.db import connection


@pytest.fixture()
def seeded(tmp_path):
    """A migrated database loaded with the invented seed fixtures."""
    path = tmp_path / "confbook.db"
    connection.apply_migrations(path)
    conn = connection.connect(path)
    seed.seed_fixtures(conn)
    try:
        yield conn, tmp_path
    finally:
        conn.close()


def test_end_to_end_generates_and_compiles_package(seeded):
    conn, tmp_path = seeded
    out = tmp_path / "out"

    result = generate(conn, out_dir=out, compile_pdf=True)

    # The run completes and delivers every artifact.
    assert result.status == "completed", result.error
    assert result.run_id >= 1
    assert result.package_dir is not None and result.package_dir.is_dir()
    assert result.zip_path is not None and result.zip_path.is_file()
    assert result.pdf_path is not None and result.pdf_path.is_file()
    assert result.report_path is not None and result.report_path.is_file()
    assert result.sources_hash

    # Package layout (FR-007/FR-008): editable sources, images, compile cmd.
    pkg = result.package_dir
    assert (pkg / "sources" / "main.tex").is_file()
    assert (pkg / "sources" / "design.tex").is_file()
    assert (pkg / "sources" / "content").is_dir()
    assert (pkg / "COMPILE.txt").is_file()
    assert (pkg / "REPORT.md").is_file()

    # The PDF is a real compile, not an empty stub.
    assert result.pdf_path.stat().st_size > 10_000

    # The zip carries the deliverables (never the build/ byproducts).
    with zipfile.ZipFile(result.zip_path) as zf:
        names = set(zf.namelist())
    assert any(n.startswith("sources/") for n in names)
    assert "COMPILE.txt" in names
    assert "REPORT.md" in names
    assert not any(n.startswith("build/") for n in names)


def test_end_to_end_reports_seed_edge_cases(seeded):
    """The invented fixtures include hostile submissions; each must surface as
    an issue, never a crash (FR-016/FR-017)."""
    conn, tmp_path = seeded
    result = generate(conn, out_dir=tmp_path / "out", compile_pdf=False)

    assert result.status == "completed"
    categories = {i.category for i in result.issues}
    # A missing photo and a malformed answer (bad JSON and/or bad link) are
    # both designed into the fixtures.
    assert "missing_photo" in categories
    assert "malformed_answer" in categories
    # Every reported issue is attributed to a participant or is a setup issue.
    assert all(i.participant or i.category for i in result.issues)