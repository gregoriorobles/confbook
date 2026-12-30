"""Unit tests for ``book/flags.py`` (T016, T029).

Nationality -> flag resolution is case-, accent- and alias-insensitive. A
recognized country yields ``images/flags/<code>.png``; an unknown nationality
is *reported* (never a crash, never a silently-wrong flag); empty input is
simply not reported.
"""
from __future__ import annotations

from confbook.book.flags import FLAG_ASSETS_DIR, resolve_flag


def test_germany_resolves_to_bundled_asset():
    res = resolve_flag("Germany")
    assert res.recognized is True
    assert res.empty is False
    assert res.should_report is False
    assert res.code == "de"
    assert res.relpath == "images/flags/de.png"
    assert (FLAG_ASSETS_DIR / "de.png").is_file()


def test_demonym_and_alias_resolve():
    assert resolve_flag("German").code == "de"     # demonym
    assert resolve_flag("UAE").code == "ae"        # alias
    assert resolve_flag("Nippon").code == "jp"     # alias


def test_accent_is_folded():
    # "España" (accented) and "Espana" fold to the same country (T016 accent).
    assert resolve_flag("España").code == "es"
    assert resolve_flag("Espana").code == "es"
    assert resolve_flag("ESPAÑA").code == "es"


def test_case_and_whitespace_insensitive():
    assert resolve_flag("  gERMANY \n").code == "de"
    assert resolve_flag("Germany").code == resolve_flag("GERMANY").code


def test_iso_code_itself_resolves():
    # The ISO code is an index key too.
    assert resolve_flag("de").code == "de"
    assert resolve_flag("DE").code == "de"


def test_unknown_nationality_is_reported_not_a_crash():
    res = resolve_flag("Wakanda")
    assert res.recognized is False
    assert res.empty is False
    assert res.should_report is True       # surfaced in the issues report
    assert res.code is None
    assert res.relpath is None


def test_empty_input_is_not_reported():
    # Empty nationality is silently omitted, not flagged (T029).
    for value in (None, "", "   "):
        res = resolve_flag(value)
        assert res.empty is True
        assert res.should_report is False
        assert res.code is None