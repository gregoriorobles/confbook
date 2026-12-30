"""Nationality recognition and the built-in flag assets (T016).

The book shows a flag beside each accepted participant whose nationality
matches a country in a **fixed built-in list** (FR-015). Flags are bundled
PNG assets (:mod:`confbook.book.flag_assets`, generated deterministically by
``flag_assets/generate.py``) — never uploads (constitution VII).

Recognition rules:

* a recognised nationality resolves to ``images/flags/<code>.png`` for LaTeX
  inclusion (relative path inside the generated ``sources/`` tree);
* an *unrecognised* nationality yields no flag; US2 adds an issue row with
  category ``other`` naming the country — see
  :attr:`FlagResolution.should_report`;
* an *empty or missing* nationality yields no flag and **nothing is
  reported** (US1-AS3 — deliberately distinct from unrecognised).

Matching is exact after Unicode folding (NFKD, combining marks removed,
casefold — the same folding used for sorting,
:func:`confbook.book.sorting.fold_name_part`) with a leading ``the ``
stripped. There is deliberately no fuzzy matching: all input is hostile
(constitution VII) and a wrong flag is worse than no flag.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .sorting import fold_name_part

#: Directory holding the bundled flag PNGs (``<code>.png``, 150x100).
FLAG_ASSETS_DIR = Path(__file__).resolve().parent / "flag_assets"

#: Relative path (inside ``sources/``) under which flag PNGs are copied.
FLAG_RELDIR = "images/flags"


@dataclass(frozen=True)
class Country:
    """One entry of the fixed built-in country list."""

    code: str  #: ISO 3166-1 alpha-2, lowercase; flag file ``<code>.png``
    name: str  #: canonical short English name
    demonyms: tuple[str, ...]  #: recognised adjectival/demonym forms
    aliases: tuple[str, ...] = ()  #: other recognised forms


#: The fixed built-in list (T016). Extended only by a code change — the set
#: is fixed for a release so generation stays deterministic (research R11).
COUNTRIES: tuple[Country, ...] = (
    Country("ae", "United Arab Emirates", ("Emirati",), ("UAE", "U.A.E.", "Emirates")),
    Country("at", "Austria", ("Austrian",)),
    Country("au", "Australia", ("Australian",)),
    Country("be", "Belgium", ("Belgian",)),
    Country("br", "Brazil", ("Brazilian",), ("Brasil",)),
    Country("ca", "Canada", ("Canadian",)),
    Country("ch", "Switzerland", ("Swiss",), ("Switzerland",)),
    Country("cl", "Chile", ("Chilean",)),
    Country("cn", "China", ("Chinese",), ("PRC", "P.R.C.")),
    Country("co", "Colombia", ("Colombian",)),
    Country("cz", "Czechia", ("Czech",), ("Czech Republic",)),
    Country("de", "Germany", ("German",)),
    Country("dk", "Denmark", ("Danish", "Dane")),
    Country("eg", "Egypt", ("Egyptian",)),
    Country("es", "Spain", ("Spanish", "Spaniard"), ("España", "Espana")),
    Country("fi", "Finland", ("Finnish", "Finn")),
    Country("fr", "France", ("French",)),
    Country("gb", "United Kingdom",
            ("British", "English", "Scottish", "Welsh", "Briton"),
            ("UK", "U.K.", "United Kingdom", "Great Britain", "Britain", "England")),
    Country("gr", "Greece", ("Greek", "Hellenic"), ("Hellas",)),
    Country("hu", "Hungary", ("Hungarian", "Magyar")),
    Country("ie", "Ireland", ("Irish",)),
    Country("il", "Israel", ("Israeli",)),
    Country("in", "India", ("Indian",), ("Bharat",)),
    Country("is", "Iceland", ("Icelandic", "Icelander")),
    Country("it", "Italy", ("Italian",)),
    Country("jp", "Japan", ("Japanese",), ("Nippon",)),
    Country("kr", "South Korea", ("Korean",), ("Korea", "Republic of Korea")),
    Country("ma", "Morocco", ("Moroccan",)),
    Country("mx", "Mexico", ("Mexican",)),
    Country("my", "Malaysia", ("Malaysian",)),
    Country("ng", "Nigeria", ("Nigerian",)),
    Country("nl", "Netherlands", ("Dutch",)),
    Country("no", "Norway", ("Norwegian",)),
    Country("nz", "New Zealand", ("New Zealander",), ("Kiwi",)),
    Country("ph", "Philippines", ("Filipino", "Philippine"), ("Philippines",)),
    Country("pl", "Poland", ("Polish", "Pole")),
    Country("pt", "Portugal", ("Portuguese",)),
    Country("ro", "Romania", ("Romanian",), ("Rumania",)),
    Country("ru", "Russia", ("Russian",), ("Rus",)),
    Country("sa", "Saudi Arabia", ("Saudi", "Saudi Arabian")),
    Country("se", "Sweden", ("Swedish", "Swede")),
    Country("sg", "Singapore", ("Singaporean", "Singapore"), ("Singapore",)),
    Country("th", "Thailand", ("Thai",)),
    Country("tr", "Turkey", ("Turkish", "Turk"), ("Türkiye", "Turkiye")),
    Country("ua", "Ukraine", ("Ukrainian",)),
    Country("us", "United States", ("American", "US American"),
            ("USA", "U.S.A.", "U.S.", "United States", "United States of America")),
    Country("vn", "Vietnam", ("Vietnamese",), ("Viet Nam",)),
    Country("za", "South Africa", ("South African",)),
)


@dataclass(frozen=True)
class FlagResolution:
    """Outcome of resolving one nationality string against the built-in list."""

    recognized: bool  #: the text matched a built-in country
    empty: bool  #: the nationality was missing/blank (US1-AS3)
    code: Optional[str]  #: matched country code (None when not recognized)
    asset_path: Optional[Path]  #: absolute path to the flag PNG (None if none)
    relpath: Optional[str]  #: ``images/flags/<code>.png`` for LaTeX inclusion
    raw: Optional[str] = None  #: original text when present but unrecognised

    @property
    def should_report(self) -> bool:
        """US2: a present-but-unrecognised nationality is reported as an
        issue (category ``other``) naming :attr:`raw`; an empty nationality
        never is (US1-AS3).
        """
        return not self.recognized and not self.empty


def _normalize(text: str) -> str:
    """Fold for matching: NFKD + strip marks + casefold, drop ``the ``."""
    folded = fold_name_part(text)
    folded = folded.strip().strip(".").strip()
    if folded.startswith("the "):
        folded = folded[4:].strip()
    return folded


def _build_index() -> dict[str, str]:
    index: dict[str, str] = {}
    for country in COUNTRIES:
        forms = (country.code, country.name, *country.demonyms, *country.aliases)
        for form in forms:
            key = _normalize(form)
            if key:
                index.setdefault(key, country.code)
    return index


_INDEX: Optional[dict[str, str]] = None


def _index() -> dict[str, str]:
    global _INDEX
    if _INDEX is None:
        _INDEX = _build_index()
    return _INDEX


def resolve_flag(nationality: Optional[str]) -> FlagResolution:
    """Resolve one nationality string to a flag asset (T016).

    Never raises: unparseable or hostile input simply resolves to "no flag"
    (constitution VII). Empty/missing nationalities are reported as ``empty``
    so callers can distinguish them from unrecognised ones (US1-AS3 vs US2).
    """
    if nationality is None or not nationality.strip():
        return FlagResolution(
            recognized=False, empty=True, code=None, asset_path=None, relpath=None
        )
    code = _index().get(_normalize(nationality))
    if code is None:
        return FlagResolution(
            recognized=False,
            empty=False,
            code=None,
            asset_path=None,
            relpath=None,
            # The raw (stripped) text is kept for the US2 issue detail.
            raw=nationality.strip(),
        )
    asset = FLAG_ASSETS_DIR / f"{code}.png"
    return FlagResolution(
        recognized=True,
        empty=False,
        code=code,
        asset_path=asset,
        relpath=f"{FLAG_RELDIR}/{code}.png",
    )