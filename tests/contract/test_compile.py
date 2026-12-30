"""Contract: compilation (T014).

The recorded compile command is reproduced verbatim in COMPILE.txt; build
byproducts land in ``build/`` *outside* ``sources/`` and are excluded from the
zip; a compile failure is an internal error (``ok=False``), never a silent
success and never a crash.
"""
from __future__ import annotations

import zipfile

import pytest

from confbook import seed
from confbook.book.compile import COMPILE_COMMAND, compile_package
from confbook.book.generator import generate
from confbook.db import connection


def _seeded(tmp_path):
    path = tmp_path / "confbook.db"
    connection.apply_migrations(path)
    conn = connection.connect(path)
    seed.seed_fixtures(conn)
    return conn


def test_compile_txt_records_the_command_verbatim(tmp_path):
    conn = _seeded(tmp_path)
    result = generate(conn, out_dir=tmp_path / "out", compile_pdf=False)
    conn.close()
    txt = (result.package_dir / "COMPILE.txt").read_text()
    assert COMPILE_COMMAND in txt


@pytest.fixture()
def compiled(tmp_path):
    conn = _seeded(tmp_path)
    result = generate(conn, out_dir=tmp_path / "out", compile_pdf=True)
    conn.close()
    return result


def test_build_byproducts_stay_outside_sources_and_zip_excludes_build(compiled):
    pkg = compiled.package_dir
    sources = pkg / "sources"
    # Byproducts (if any) live in build/, never inside sources/.
    for pattern in ("*.aux", "*.log", "*.out"):
        assert not list(sources.rglob(pattern)), f"{pattern} leaked into sources/"

    if compiled.zip_path is None:
        pytest.skip("no zip produced")
    with zipfile.ZipFile(compiled.zip_path) as zf:
        names = zf.namelist()
    assert not any(n.startswith("build/") for n in names), "build/ must be zip-excluded"
    assert any(n.startswith("sources/") for n in names)


def test_compile_failure_is_an_internal_error(tmp_path):
    # A syntactically broken main.tex must yield ok=False, not an exception.
    sources = tmp_path / "sources"
    sources.mkdir()
    (sources / "main.tex").write_text(
        "\\documentclass{article}\\begin{document}\n"  # missing \end{document}
    )
    result = compile_package(sources)
    assert result.ok is False
    assert result.error