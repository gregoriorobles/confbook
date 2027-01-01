"""Unit tests for the public snapshot export (feature 002, task T013).

Contract: ``contracts/cli.md`` § export-site-data and data-model.md § Public
snapshot. The snapshot is the form's lookup source (FR-015): it contains only
already-public data (constitution VI) — no issue numbers, no rejection
history, no consent data — and is deterministic (stable diffs, byte-identical
re-runs).
"""
from __future__ import annotations

import hashlib
import json

import pytest

from confbook.db import connection
from confbook.db.connection import REPO_ROOT
from confbook.seed import seed_fixtures
from confbook.submissions import export

COUNTRIES = REPO_ROOT / "site" / "assets" / "countries.json"


@pytest.fixture()
def db(tmp_path):
    path = tmp_path / "confbook-test.db"
    connection.apply_migrations(path)
    conn = connection.connect(path)
    try:
        seed_fixtures(conn)
    finally:
        conn.close()
    return path


def test_snapshot_has_exactly_the_contract_keys(db):
    snap = export.build_snapshot(db, COUNTRIES)
    assert set(snap) == {"generated_at", "active_conference", "designs",
                         "profiles", "countries_version"}


def test_snapshot_designs_are_complete_and_deterministic(db):
    """T032: the snapshot carries the design catalog so the conference
    setup form can enumerate designs without touching the server."""
    snap = export.build_snapshot(db, COUNTRIES)
    designs = snap["designs"]
    assert [d["slug"] for d in designs] == ["classic", "modern"]
    assert all(set(d) == {"slug", "name"} and d["name"] for d in designs)
    # Deterministic: two builds of the same state produce the same list.
    snap2 = export.build_snapshot(db, COUNTRIES)
    assert designs == snap2["designs"]


def test_active_conference_shape(db):
    snap = export.build_snapshot(db, COUNTRIES)
    conf = snap["active_conference"]
    assert set(conf) == {"title", "edition_label", "field_definitions",
                         "design_slug"}
    assert conf["edition_label"] == "2027"
    # field_definitions arrives parsed (the forms render questions from it).
    assert isinstance(conf["field_definitions"], list)
    assert conf["field_definitions"][0]["id"] == "position"


def test_profiles_are_keyed_by_github_username(db):
    snap = export.build_snapshot(db, COUNTRIES)
    assert "fixture-invent-01" in snap["profiles"]
    profile = snap["profiles"]["fixture-invent-01"]
    assert profile["primary_surname"] == "Bergström"
    assert profile["nationality"] == "Sweden"
    assert isinstance(profile["other_name_variants"], list)
    assert set(profile) == {"primary_surname", "primary_given_name",
                            "other_name_variants", "affiliation", "bio",
                            "email", "nationality"}


def test_profiles_without_username_are_excluded(db):
    conn = connection.connect(db)
    try:
        conn.execute(
            "INSERT INTO profile (primary_surname, primary_given_name) "
            "VALUES ('Anonymous', 'Nobody')"
        )
        conn.commit()
    finally:
        conn.close()
    snap = export.build_snapshot(db, COUNTRIES)
    assert all(p["primary_surname"] != "Anonymous"
               for p in snap["profiles"].values())


def test_snapshot_contains_no_issue_consent_or_rejection_data(db):
    snap = export.build_snapshot(db, COUNTRIES)
    text = json.dumps(snap, ensure_ascii=False)
    for forbidden in ("issue_number", "consent_text", "consent_at",
                      "result_comment", "payload_hash", "author_login",
                      "submission_issue"):
        assert forbidden not in text


def test_snapshot_is_deterministic(db, tmp_path):
    a = export.build_snapshot(db, COUNTRIES)
    b = export.build_snapshot(db, COUNTRIES)
    out_a = tmp_path / "a.json"
    out_b = tmp_path / "b.json"
    export.write_snapshot(a, out_a)
    export.write_snapshot(b, out_b)
    assert out_a.read_bytes() == out_b.read_bytes()


def test_countries_version_is_a_hash_of_the_countries_file(db):
    snap = export.build_snapshot(db, COUNTRIES)
    expected = hashlib.sha256(COUNTRIES.read_bytes()).hexdigest()[:16]
    assert snap["countries_version"] == expected


def test_missing_active_conference_yields_null(db):
    conn = connection.connect(db)
    try:
        conn.execute("UPDATE conference SET is_active = 0")
        conn.commit()
    finally:
        conn.close()
    snap = export.build_snapshot(db, COUNTRIES)
    assert snap["active_conference"] is None


def test_write_snapshot_round_trips(db, tmp_path):
    snap = export.build_snapshot(db, COUNTRIES)
    out = tmp_path / "confbook.json"
    export.write_snapshot(snap, out)
    assert json.loads(out.read_text(encoding="utf-8")) == snap