"""FR-021: every user-facing display string lives in site/assets/strings.js.

Scans the form pages and their scripts (task T036):

1. register.html / configure.html must contain no visible text nodes outside
   elements carrying ``data-string`` / ``data-string-placeholder`` — all
   display text is injected from strings.js at runtime.
2. Every ``data-string`` key referenced by those pages must exist as a key
   in strings.js.
3. The scripts (form-core.js, register.js, configure.js) must not hard-code
   display text: any string literal that looks like prose (contains spaces
   or is a capitalised word) must appear verbatim in strings.js, unless it
   is a technical separator/CSS class list on the allowlist.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parents[2] / "site"
ASSETS = SITE / "assets"

PAGES = ["register.html", "configure.html"]
SCRIPTS = ["form-core.js", "register.js", "configure.js"]

# Technical literals: separators, CSS class lists, module pragmas — not
# display text.
ALLOWLIST = {
    "use strict",
    ", ",
    " ",
    " · ",
    "btn secondary small",
}


def _read(path):
    return path.read_text(encoding="utf-8")


class _TextFinder(HTMLParser):
    """Collects visible text that is NOT inside a data-string element."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []          # list of (tag, inside_data_string)
        self.stray_text = []     # (lineno, text) outside data-string scope

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        scoped = ("data-string" in a) or ("data-string-placeholder" in a)
        if tag not in ("br", "img", "input", "meta", "link", "hr"):
            self.stack.append((tag, scoped))

    def handle_endtag(self, tag):
        # pop to the matching open tag (tolerant of malformed nesting)
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if any(scoped for _, scoped in self.stack):
            return
        if data.strip():
            self.stray_text.append((self.getpos()[0], data.strip()))


@pytest.mark.parametrize("page", PAGES)
def test_pages_have_no_hardcoded_display_text(page):
    text = _read(SITE / page)
    # <script>/<style> content is not visible text; the parser would see it
    # as data, so drop it before parsing.
    text = re.sub(r"<script\b.*?</script>", "", text, flags=re.S | re.I)
    text = re.sub(r"<style\b.*?</style>", "", text, flags=re.S | re.I)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    # Only the visible body is in scope; <head> text (title, meta) is a
    # pre-JS fallback and is not injected display text.
    body = re.search(r"<body\b.*?>(.*)</body>", text, flags=re.S | re.I)
    assert body, f"{page}: no <body> found"
    finder = _TextFinder()
    finder.feed(body.group(1))
    assert finder.stray_text == [], (
        f"{page}: display text outside data-string elements: "
        f"{finder.stray_text}"
    )


def _strings_source():
    return _read(ASSETS / "strings.js")


@pytest.mark.parametrize("page", PAGES)
def test_every_data_string_key_exists_in_strings_js(page):
    strings = _strings_source()
    keys = re.findall(r'data-string(?:-placeholder)?="([^"]+)"',
                      _read(SITE / page))
    assert keys, f"{page}: no data-string references found"
    missing = []
    for key in keys:
        leaf = key.split(".")[-1]
        if not re.search(rf"(?<![\w$]){re.escape(leaf)}\s*:", strings):
            missing.append(key)
    assert missing == [], f"{page}: keys missing from strings.js: {missing}"


LITERAL_RE = re.compile(r'"((?:[^"\\\n]|\\.)*)"|\'((?:[^\'\\\n]|\\.)*)\'')


def _literals(script):
    out = []
    for a, b in LITERAL_RE.findall(script):
        lit = a if a is not None else b
        lit = (lit.replace("\\n", "\n").replace("\\'", "'")
                .replace('\\"', '"').replace("\\\\", "\\"))
        out.append(lit)
    return out


def _looks_like_prose(lit):
    if lit in ALLOWLIST:
        return False
    if " " in lit:
        return True
    # a single capitalised word could be display text ("Submit", "Retry")
    return bool(re.fullmatch(r"[A-Z][a-z]{2,}", lit))


@pytest.mark.parametrize("script", SCRIPTS)
def test_scripts_contain_no_hardcoded_display_text(script):
    strings = _strings_source()
    offenders = []
    for lit in set(_literals(_read(ASSETS / script))):
        if not _looks_like_prose(lit):
            continue
        if lit in strings:
            continue  # sourced from strings.js content
        offenders.append(lit)
    assert offenders == [], (
        f"{script}: hard-coded display text not found in strings.js: "
        f"{offenders}"
    )