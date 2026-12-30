"""FR-016: generation never fails on hostile *data* — problems are reported as
issues and the package is still produced. Compilation is skipped here so the
suite stays fast; the compile-failure path is covered separately."""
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


def test_hostile_seed_input_completes_with_issues(seeded):
    conn, tmp_path = seeded
    # The seed carries a malformed answers JSON, a missing photo and a
    # malformed link. None may crash generation; all must be reported.
    result = generate(conn, out_dir=tmp_path / "out", compile_pdf=False)

    assert result.status == "completed"
    assert result.package_dir is not None and result.package_dir.is_dir()
    assert result.zip_path is not None and result.zip_path.is_file()
    # The designed edge cases are present as issues.
    assert len(result.issues) >= 3
    categories = {i.category for i in result.issues}
    assert "missing_photo" in categories
    assert "malformed_answer" in categories


def test_malformed_answers_json_is_reported_not_fatal(seeded):
    conn, tmp_path = seeded
    result = generate(conn, out_dir=tmp_path / "out", compile_pdf=False)

    assert result.status == "completed"
    answers_issues = [i for i in result.issues if i.field == "answers"]
    assert answers_issues, "the '{not valid json' fixture entry must be caught"
    assert all(i.category == "malformed_answer" for i in answers_issues)


def test_malformed_link_is_reported_not_fatal(seeded):
    conn, tmp_path = seeded
    result = generate(conn, out_dir=tmp_path / "out", compile_pdf=False)

    assert result.status == "completed"
    link_issues = [i for i in result.issues if i.field == "links"]
    assert link_issues, "the malformed-link fixture entry must be caught"
    assert all(i.category == "malformed_answer" for i in link_issues)