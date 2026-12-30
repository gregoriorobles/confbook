"""Unit tests for the LaTeX escaping choke point (T010).

FR-014: "No participant-provided text MUST be able to execute typesetting
commands or alter the book's structure; all participant text MUST be handled as
literal content." Research R10: escape, never filter — allowlist filtering
"would corrupt legitimate names in CJK/Arabic/Cyrillic (SC-006)".
"""
from __future__ import annotations

import pytest

from confbook.book import escaping

# Every LaTeX special character and its literal rendering.
EXPECTED = {
    "\\": r"\textbackslash{}",
    "{": r"\{",
    "}": r"\}",
    "$": r"\$",
    "&": r"\&",
    "%": r"\%",
    "#": r"\#",
    "_": r"\_",
    "^": r"\textasciicircum{}",
    "~": r"\textasciitilde{}",
}


def _unescape(text: str) -> str:
    """Inverse of latex_escape, for the reversibility property test."""
    ordered = sorted(EXPECTED.items(), key=lambda kv: len(kv[1]), reverse=True)
    out: list[str] = []
    i = 0
    while i < len(text):
        for char, replacement in ordered:
            if text.startswith(replacement, i):
                out.append(char)
                i += len(replacement)
                break
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def test_every_special_character_is_escaped():
    for char, expected in EXPECTED.items():
        assert escaping.latex_escape(char) == expected, repr(char)


def test_specials_in_context():
    assert escaping.latex_escape("100% sure & done") == r"100\% sure \& done"
    assert escaping.latex_escape("a_b^c~d") == (
        r"a\_b\textasciicircum{}c\textasciitilde{}d"
    )


def test_command_injection_becomes_literal_text():
    # \label / \include attempts render as visible text, never execute.
    assert escaping.latex_escape(r"\label{chap:evil}") == (
        r"\textbackslash{}label\{chap:evil\}"
    )
    assert escaping.latex_escape(r"\include{evil}") == (
        r"\textbackslash{}include\{evil\}"
    )
    # Text that merely looks pre-escaped is escaped again (single choke point:
    # the generator escapes raw input exactly once; nothing is trusted).
    assert escaping.latex_escape(r"\{") == r"\textbackslash{}\{"


def test_escaping_is_reversible_for_well_formed_input():
    samples = [
        "plain text",
        "100% $ & # _ ^ ~ { } \\",
        r"\label{evil}",
        "设置问题",
        "Привет, мир!",
        "Ωμέγα",
        "مرحبا",
        "Łóvélace ünicödé",
        "a\\b{c}d$e&f%g#h_i^j~k",
    ]
    for sample in samples:
        assert _unescape(escaping.latex_escape(sample)) == sample, sample


@pytest.mark.parametrize(
    "text",
    [
        "设置问题",
        "Привет, мир!",
        "Ωμέγα",
        "مرحبا بالعالم",
        "Łóvélace",
        "Ángel",
        "王小明",
        "Ελλάδα",
    ],
)
def test_non_latin_scripts_preserved_byte_for_byte(text):
    assert escaping.latex_escape(text) == text


def test_empty_and_none():
    assert escaping.latex_escape("") == ""
    assert escaping.latex_escape(None) == ""
    assert escaping.latex_escape("   \t \n ") == ""


def test_whitespace_runs_collapse_to_single_spaces():
    assert escaping.latex_escape("a\n\n  b\tc") == "a b c"


def test_control_characters_are_removed():
    assert escaping.latex_escape("a\x00b\x07c\x7fd") == "abcd"


def test_deterministic():
    text = "Ωμέγα 100% \\ {ok}"
    assert escaping.latex_escape(text) == escaping.latex_escape(text)