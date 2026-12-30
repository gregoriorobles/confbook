"""Content assembly (T019, T037, T042).

Produces the five content files plus the design-invariant ``main.tex``
skeleton for a generated package (contracts/generated-package.md).

Design-invariance (T042, FR-019): every file produced here is byte-identical
for any selected Design. All participant and setup data is escaped
(:func:`confbook.book.escaping.latex_escape`, FR-014 — escaping, never
filtering: non-Latin scripts pass through byte-for-byte) and Arabic runs are
wrapped in ``{\\confbookarabic ...}`` for the design's Arabic font. Every
appearance decision (sizes, labels, sectioning, chart styling) belongs to the
Design's ``design.tex`` — never to this module.

Determinism (research R11, FR-006): no timestamps, no randomness, stable
iteration and sort orders — identical inputs produce byte-identical files.
Timestamps live only in the run record and REPORT.md, never in these files.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any, Mapping, Optional, Sequence

from .escaping import latex_escape
from .sorting import fold_name_part

#: Charts content.py knows how to build. Unknown chart_settings ids are
#: skipped (a setup-data matter for the issues report, T032), so unknown ids
#: never reach TeX — the design maps only these ids to labels.
KNOWN_CHARTS = ("countries", "affiliations")

#: Default chart order when chart_settings is unset (config.py reports
#: malformed JSON separately).
DEFAULT_CHARTS = ("countries", "affiliations")

_MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)

_ARABIC_RANGES = (
    (0x0600, 0x06FF),  # Arabic
    (0x0750, 0x077F),  # Arabic Supplement
    (0x08A0, 0x08FF),  # Arabic Extended-A
    (0xFB50, 0xFDFF),  # Arabic Presentation Forms-A
    (0xFE70, 0xFEFF),  # Arabic Presentation Forms-B
)


# --- text helpers ---------------------------------------------------------------
def _is_arabic(ch: str) -> bool:
    cp = ord(ch)
    return any(lo <= cp <= hi for lo, hi in _ARABIC_RANGES)


def _wrap_arabic(text: str) -> str:
    """Wrap maximal Arabic runs in ``{\\confbookarabic ...}`` (design macro).

    Runs break at every non-Arabic character (including the backslashes of
    escaping), so mixed text keeps its Latin rendering outside the group.
    """
    if not text or not any(_is_arabic(c) for c in text):
        return text
    out: list[str] = []
    run: list[str] = []
    for ch in text:
        if _is_arabic(ch):
            run.append(ch)
        else:
            if run:
                out.append("{\\confbookarabic " + "".join(run) + "}")
                run = []
            out.append(ch)
    if run:
        out.append("{\\confbookarabic " + "".join(run) + "}")
    return "".join(out)


def esc(text: Any) -> str:
    """Escape one value for LaTeX and wrap Arabic runs (FR-014)."""
    if text is None:
        return ""
    if not isinstance(text, str):
        text = str(text)
    return _wrap_arabic(latex_escape(text))


def _parse_iso(value: str) -> Optional[datetime.date]:
    try:
        return datetime.date.fromisoformat(value)
    except ValueError:
        return None


def _fmt_one(day: datetime.date) -> str:
    return f"{day.day} {_MONTHS[day.month - 1]} {day.year}"


def format_dates(start: Any, end: Any) -> str:
    """Format ISO start/end dates for the cover, e.g. ``15--18 March 2027``.

    Unparseable input is returned as given (escaped later); empty bounds are
    dropped. Deterministic: no locale, no ``now()``.
    """
    s = str(start).strip() if start is not None else ""
    e = str(end).strip() if end is not None else ""
    if not s and not e:
        return ""
    if not s:
        return e
    if not e or e == s:
        day = _parse_iso(s)
        return _fmt_one(day) if day else s
    fs, fe = _parse_iso(s), _parse_iso(e)
    if fs is None or fe is None:
        return f"{s} -- {e}"
    if (fs.year, fs.month) == (fe.year, fe.month):
        if fs.day == fe.day:
            return _fmt_one(fs)
        return f"{fs.day}--{fe.day} {_MONTHS[fs.month - 1]} {fs.year}"
    return f"{_fmt_one(fs)} -- {_fmt_one(fe)}"


# --- public types -----------------------------------------------------------------
@dataclass(frozen=True)
class EntryRender:
    """One accepted entry, parsed by the generator and ready to render.

    ``answers`` is the decoded answer mapping (``{}`` when the stored JSON is
    malformed — the generator has already reported that as an issue);
    ``other_name_variants`` is decoded (empty when absent or malformed).
    """

    entry_id: int
    profile_id: int
    display_name: str
    nationality: str
    affiliation: str
    bio: str
    answers: Mapping[str, Any]
    other_name_variants: tuple[str, ...] = ()


@dataclass(frozen=True)
class EntryMarker:
    """Line-accurate attribution of a line in ``content/entries.tex`` to one
    participant (T031: compile-log findings are attributed via these markers).
    """

    line: int  #: 1-based line number of the marker comment
    entry_id: int
    profile_id: int
    display_name: str


@dataclass(frozen=True)
class BookContent:
    """All generated text files, keyed by package-relative path."""

    files: Mapping[str, str]
    entry_markers: tuple[EntryMarker, ...]


# --- assembly ----------------------------------------------------------------------
def _cover_file(setup: Mapping[str, Any], cover_relpaths: Sequence[str]) -> str:
    lines = [
        "% ConfBook cover — generated content (FR-008). Design-invariant (T042).",
        "\\confbookcover{%s}{%s}{%s}{%s}{%s}"
        % (
            esc(setup.get("title")),
            esc(setup.get("edition_label")),
            esc(format_dates(setup.get("start_date"), setup.get("end_date"))),
            esc(setup.get("venue")),
            esc(setup.get("organizers")),
        ),
    ]
    for relpath in cover_relpaths:
        lines.append(f"\\confbookcoverimage{{{relpath}}}")
    return "\n".join(lines) + "\n"


def _foreword_file(setup: Mapping[str, Any]) -> str:
    return (
        "% ConfBook foreword — generated content. The design omits the page\n"
        "% when the text is empty (setup-data issues are reported separately).\n"
        f"\\confbookforeword{{{esc(setup.get('foreword_text'))}}}\n"
    )


def _intro_file(setup: Mapping[str, Any]) -> str:
    return (
        "% ConfBook introduction — generated content (FR-009). The design omits\n"
        "% the page when the text is empty.\n"
        f"\\confbookintro{{{esc(setup.get('intro_text'))}}}\n"
    )


def _answer_text(answers: Mapping[str, Any], field_id: str) -> str:
    value = answers.get(field_id)
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return ""  # structured value where text is expected: render nothing
    return str(value)


def _entries_file(
    entries: Sequence[EntryRender],
    photo_relpaths: Mapping[int, Optional[str]],
    flag_relpaths: Mapping[int, Optional[str]],
) -> tuple[str, tuple[EntryMarker, ...]]:
    lines = [
        "% ConfBook participant entries — generated content.",
        "% FR-018: accepted participants only. Order: deterministic surname sort.",
        "% The marker comments attribute compile-log findings (T031).",
    ]
    markers: list[EntryMarker] = []
    for entry in entries:
        marker_line = len(lines) + 1
        safe_name = " ".join(entry.display_name.split())
        lines.append(
            f"% [confbook-entry id={entry.entry_id} "
            f"profile={entry.profile_id}] {safe_name}"
        )
        variants = ", ".join(v for v in entry.other_name_variants if v)
        lines.append(
            "\\confbookentry{%s}{%s}{%s}{%s}{%s}{%s}{%s}{%s}"
            % (
                photo_relpaths.get(entry.profile_id) or "",
                esc(entry.display_name),
                esc(variants),
                esc(entry.affiliation),
                esc(_answer_text(entry.answers, "position")),
                esc(entry.bio),
                esc(_answer_text(entry.answers, "links")),
                flag_relpaths.get(entry.profile_id) or "",
            )
        )
        markers.append(
            EntryMarker(
                line=marker_line,
                entry_id=entry.entry_id,
                profile_id=entry.profile_id,
                display_name=entry.display_name,
            )
        )
    return "\n".join(lines) + "\n", tuple(markers)


def _chart_rows(
    entries: Sequence[EntryRender], getter: Any
) -> list[tuple[str, int]]:
    """Group entries by a text field; rows sorted by count desc, then label."""
    order: dict[str, str] = {}
    counts: dict[str, int] = {}
    for entry in entries:
        raw = (getter(entry) or "").strip()
        if not raw:
            continue
        key = fold_name_part(raw)
        if not key:
            continue
        if key not in order:
            order[key] = raw
            counts[key] = 0
        counts[key] += 1
    rows = sorted(counts.items(), key=lambda kv: (-kv[1], order[kv[0]]))
    return [(order[key], count) for key, count in rows]


_CHART_GETTERS = {
    "countries": lambda e: e.nationality,
    "affiliations": lambda e: e.affiliation,
}


def _lists_file(setup: Mapping[str, Any], entries: Sequence[EntryRender]) -> str:
    raw_settings = setup.get("chart_settings")
    if raw_settings is None:
        chart_ids: Sequence[str] = DEFAULT_CHARTS
    elif isinstance(raw_settings, list):
        chart_ids = [str(c) for c in raw_settings]
    else:
        chart_ids = DEFAULT_CHARTS  # config.py already reported the malformed JSON
    lines = [
        "% ConfBook charts and lists — generated content.",
        "% Chart order follows the conference chart_settings (T019).",
    ]
    for chart_id in chart_ids:
        if chart_id not in KNOWN_CHARTS:
            continue  # unknown ids never reach TeX (design maps known ids only)
        rows = _chart_rows(entries, _CHART_GETTERS[chart_id])
        if not rows:
            continue  # nothing to show: skip the chart entirely
        lines.append(f"\\confbookchartstart{{{chart_id}}}")
        for label, count in rows:
            lines.append(f"\\confbookchartrow{{{esc(label)}}}{{{int(count)}}}")
        lines.append("\\confbookchartend")
    return "\n".join(lines) + "\n"


#: The design-invariant root document. Only ``design.tex`` changes when the
#: Design is switched (FR-019); this skeleton is identical for every Design.
MAIN_TEX = """\
% ConfBook root document — generated; do not edit unless you know what you
% are doing. Appearance lives in design.tex; participant data lives in
% content/. Recompile (twice) from this directory — see ../COMPILE.txt:
%   xelatex -no-shell-escape -interaction=nonstopmode -output-directory=../build main.tex
\\input{design}
\\begin{document}
\\input{content/cover}
\\frontmatter
\\tableofcontents
\\input{content/foreword}
\\input{content/intro}
\\mainmatter
\\input{content/entries}
\\input{content/lists}
\\end{document}
"""


def assemble(
    setup: Mapping[str, Any],
    entries: Sequence[EntryRender],
    *,
    photo_relpaths: Mapping[int, Optional[str]],
    flag_relpaths: Mapping[int, Optional[str]],
    cover_relpaths: Sequence[str],
) -> BookContent:
    """Assemble all generated text files from parsed setup + entry data.

    Pure function: same inputs ⇒ byte-identical outputs (research R11).
    """
    entries_text, markers = _entries_file(entries, photo_relpaths, flag_relpaths)
    files = {
        "main.tex": MAIN_TEX,
        "content/cover.tex": _cover_file(setup, cover_relpaths),
        "content/foreword.tex": _foreword_file(setup),
        "content/intro.tex": _intro_file(setup),
        "content/entries.tex": entries_text,
        "content/lists.tex": _lists_file(setup, entries),
    }
    return BookContent(files=files, entry_markers=markers)