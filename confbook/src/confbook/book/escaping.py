"""LaTeX escaping — the single choke point for participant-supplied text (T010).

FR-014: "No participant-provided text MUST be able to execute typesetting
commands or alter the book's structure; all participant text MUST be handled as
literal content." Research R10: escaping (never filtering) is the only safe
approach — allowlist filtering "would corrupt legitimate names in CJK/Arabic/
Cyrillic (SC-006)". Non-Latin scripts therefore pass through byte-for-byte;
only the LaTeX special characters are replaced by their literal renderings,
and whitespace/control characters are normalised so no participant text can
inject structure (blank lines, paragraphs, control sequences).
"""
from __future__ import annotations

import re

# Each LaTeX special character maps to its literal TeX rendering. Every
# replacement is safe in text mode under XeLaTeX and introduces no unescaped
# special character of its own.
_SPECIALS = {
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

# str.translate table: special characters -> literal replacements; C0 control
# characters (except nothing — \t \n \r are normalised below) and DEL removed.
_TABLE: dict[int, str] = {ord(ch): repl for ch, repl in _SPECIALS.items()}
for _cp in list(range(0, 9)) + [11, 12] + list(range(14, 32)) + [127]:
    _TABLE[_cp] = ""

# Any run of whitespace (including newlines/tabs) collapses to one space, so
# participant text can neither create paragraphs nor break lines structureally.
_WHITESPACE_RUN = re.compile(r"\s+")


def latex_escape(text: str | None) -> str:
    """Escape participant-supplied ``text`` as literal LaTeX content.

    - Every LaTeX special character (``\\ { } $ & % # _ ^ ~``) becomes its
      literal rendering, so command injection attempts (``\\label``,
      ``\\include``, …) render as visible text and never execute.
    - All other Unicode — CJK, Cyrillic, Greek, Arabic, diacritics — is
      preserved byte-for-byte and never filtered (research R10, SC-006).
    - Whitespace runs collapse to single spaces and control characters are
      removed, so participant text cannot alter the book's structure.
    - ``None`` and whitespace-only input return ``""``.
    """
    if text is None:
        return ""
    if not isinstance(text, str):
        text = str(text)
    escaped = text.translate(_TABLE)
    escaped = _WHITESPACE_RUN.sub(" ", escaped)
    return escaped.strip()