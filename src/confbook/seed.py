"""Idempotent fixture seeding for local development (T014; contracts/cli.md).

Seeds a local/dev database with:

* an **invented** conference (constitution VI: every name, venue and URL is
  invented — reserved ``example.org`` domains, fictional people and places),
* the built-in Designs, synced from ``src/confbook/designs/`` into the design
  catalog table (T018/T041),
* participant entries covering the edge cases generation must survive:
  a missing photo, a corrupt photo, malformed answers JSON, an unrecognised
  nationality, an empty nationality, and names/bios in Latin, Cyrillic,
  Greek, Arabic and CJK scripts (FR-014, SC-006),
* two non-accepted entries (submitted/rejected) that must never be rendered
  (FR-018).

``seed-fixtures`` targets a local/dev database; in the upstream repository
the committed source-of-truth ``data/confbook.db`` is only written by the
Actions workflow (contracts/cli.md). The CLI warns when the default path is
targeted explicitly.

Idempotent: fixed ids + upserts — running it twice leaves the same state
(constitution III: processing the same issue twice produces the same result).
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

DESIGNS_DIR = Path(__file__).resolve().parent / "designs"

CONFERENCE_ID = 1

#: (id, surname, given, variants, email, affiliation, bio, photo_path, nationality)
_PROFILES: tuple[tuple[Any, ...], ...] = (
    (1, "Bergström", "Elin", (), "elin.bergstrom@example.org",
     "Uppsala Algorithmic Studies",
     "Elin Bergström studies automated book production and the typography of "
     "conference proceedings.",
     "data/fixtures/photos/01-bergstrom.png", "Sweden"),
    (2, "Okonkwo", "Adaeze", (), "adaeze.okonkwo@example.org",
     "Lagos Combinatorics Group",
     "Adaeze Okonkwo works on the combinatorics of meeting schedules.",
     "data/fixtures/photos/02-okonkwo.png", "Nigeria"),
    (3, "李", "明", ("Li, Ming",), "li.ming@example.org",
     "Beijing Institute of Curious Computation",
     "李明研究分布式计算与会议编排，喜欢用 LaTeX 写书。",
     "data/fixtures/photos/03-liming.png", "China"),
    (4, "Петрова", "Анна", ("Petrova, Anna",), "anna.petrova@example.org",
     "Moscow Institute of Theoretical Curiosities",
     "Анна Петрова изучает автоматизированную генерацию книг.",
     "data/fixtures/photos/04-petrova.png", "Russia"),
    (5, "Παπαδόπουλος", "Δημήτρης", (), "dimitris.papadopoulos@example.org",
     "Athens School of Computation",
     "Ο Δημήτρης Παπαδόπουλος μελετά τη θεωρία παιγνίων και την τυπογραφία.",
     "data/fixtures/photos/05-papadopoulos.png", "Greece"),
    (6, "الزهراني", "فاطمة", ("Al-Zahrani, Fatima",), "fatima.alzahrani@example.org",
     "Riyadh Institute of Data",
     "فاطمة الزهراني تعمل في علوم البيانات وتنظيم المؤتمرات.",
     "data/fixtures/photos/06-zahra.png", "Saudi Arabia"),
    # Missing photo on file (edge case: missing_photo, entry renders without it).
    (7, "佐藤", "凛", ("Sato, Rin",), "rin.sato@example.org",
     "Tokyo Applied Cryptography Lab",
     "佐藤凛は応用暗号学研究している。",
     "data/fixtures/photos/07-sato.png", "Japan"),
    # Corrupt photo (edge case: unreadable file, same category).
    (8, "García", "Zoé", (), "zoe.garcia@example.org",
     "Universidad de las Maravillas",
     "Zoé García diseña portadas y tipografía.",
     "data/fixtures/corrupt/not-an-image.png", "Mexico"),
    # Unrecognised nationality (edge case: US2 issue, no flag).
    (9, "Wandbury", "Gwen", (), "gwen.wandbury@example.org",
     "Independent",
     "Gwen Wandbury consults on data governance.",
     "data/fixtures/photos/09-wandbury.png", "Wakanda"),
    # Malformed answers JSON (edge case: malformed_answer, entry still renders).
    (10, "O'Brien", "Séamus", (), "seamus.obrien@example.org",
     "Dublin Logic Group",
     "Séamus O'Brien works on automated reasoning.",
     "data/fixtures/photos/10-obrien.png", "Ireland"),
    # Empty nationality + empty affiliation + hostile bio (edge cases:
    # US1-AS3 reports nothing; escaping must neutralise the LaTeX specials).
    (11, "Smith", "Alex", (), None, "",
     r"LaTeX \textbf{HACKED} \input{etc/passwd} $50\% \& \#$_{}^~",
     "data/fixtures/photos/11-smith.png", ""),
    # Non-accepted participants (FR-018: never rendered).
    (12, "Rejected", "Rex", (), None, "Nowhere University", "",
     None, "Atlantis"),
    (13, "Submitted", "Sam", (), None, "Almost University", "",
     None, "Atlantis"),
)

#: Feature 002 (T006): invented GitHub usernames for the fixture profiles
#: (constitution VI — invented data only). Fixture issues authenticate as
#: fixture-invent-01; the registration form pre-fills from these (FR-015).
_PROFILE_USERNAMES: dict[int, str] = {
    1: "fixture-invent-01",
    2: "fixture-invent-02",
    3: "fixture-invent-03",
    4: "fixture-invent-04",
    5: "fixture-invent-05",
    6: "fixture-invent-06",
    7: "fixture-invent-07",
    8: "fixture-invent-08",
    9: "fixture-invent-09",
    10: "fixture-invent-10",
    11: "fixture-invent-11",
    12: "fixture-invent-12",
    13: "fixture-invent-13",
}

_MALFORMED_ANSWERS = "{not valid json"

#: (entry_id, profile_id, answers, status, accepted_at, accepted_by, issue_ref)
_ENTRIES: tuple[tuple[Any, ...], ...] = (
    (1, 1, {"position": "Senior Researcher", "links": "https://example.org/elin",
            "dietary": "vegetarian"}, "accepted", "2027-01-15T10:00:00Z",
     "demo-admin", None),
    (2, 2, {"position": "Postdoctoral Fellow",
            "links": "https://example.org/adaeze", "dietary": ""},
     "accepted", "2027-01-15T10:00:00Z", "demo-admin", None),
    (3, 3, {"position": "Professor", "links": "https://example.org/liming",
            "dietary": "none"}, "accepted", "2027-01-15T10:00:00Z",
     "demo-admin", None),
    (4, 4, {"position": "Researcher", "links": "https://example.org/anna",
            "dietary": "halal"}, "accepted", "2027-01-15T10:00:00Z",
     "demo-admin", None),
    (5, 5, {"position": "Lecturer", "links": "https://example.org/dimitris",
            "dietary": "none"}, "accepted", "2027-01-15T10:00:00Z",
     "demo-admin", None),
    (6, 6, {"position": "Data Scientist", "links": "https://example.org/fatima",
            "dietary": "halal"}, "accepted", "2027-01-15T10:00:00Z",
     "demo-admin", None),
    (7, 7, {"position": "Engineer", "links": "https://example.org/rin",
            "dietary": "vegetarian"}, "accepted", "2027-01-15T10:00:00Z",
     "demo-admin", "https://github.com/example/confbook/issues/7"),
    (8, 8, {"position": "Designer", "links": "https://example.org/zoe",
            "dietary": "none"}, "accepted", "2027-01-15T10:00:00Z",
     "demo-admin", "https://github.com/example/confbook/issues/8"),
    (9, 9, {"position": "Consultant", "links": "not a url at all",
            "dietary": "none"}, "accepted", "2027-01-15T10:00:00Z",
     "demo-admin", None),
    (10, 10, _MALFORMED_ANSWERS, "accepted", "2027-01-15T10:00:00Z",
     "demo-admin", "https://github.com/example/confbook/issues/10"),
    (11, 11, {"position": "Volunteer", "links": "", "dietary": "none"},
     "accepted", "2027-01-15T10:00:00Z", "demo-admin", None),
    (12, 12, {"position": "Reviewer", "links": "https://example.org/rex"},
     "rejected", None, None, None),
    (13, 13, {"position": "Reviewer", "links": "https://example.org/sam"},
     "submitted", None, None, None),
)

_CONFERENCE = {
    "id": CONFERENCE_ID,
    "title": "ConfBook 2027: The Curious Computation Congress",
    "edition_label": "2027",
    "start_date": "2027-03-15",
    "end_date": "2027-03-18",
    "venue": "Great Hall, Institute of Curious Computation, Vilnius",
    "organizers": "The ConfBook Society (invented demo data)",
    "foreword_text": (
        "Welcome to ConfBook 2027. This book is generated, not typeset by "
        "hand — every name, including فاطمة and 李明 and Иван, arrives from "
        "the database, escaped and ready."
    ),
    "intro_text": (
        "The introduction explains how accepted participants are collected, "
        "validated and typeset into this book, and how the issues report is "
        "produced alongside it."
    ),
    "cover_images": [
        "data/fixtures/covers/cover-1.png",
        "data/fixtures/covers/cover-2.png",
    ],
    "design_slug": "classic",
    "chart_settings": ["countries", "affiliations"],
    "field_definitions": [
        {"id": "position", "label": "Position", "type": "text", "required": True},
        {"id": "links", "label": "Links", "type": "link", "required": False},
        {"id": "dietary", "label": "Dietary requirements", "type": "text",
         "required": False},
    ],
    "is_active": 1,
}


def _sync_designs(conn: sqlite3.Connection) -> int:
    """Upsert one design-catalog row per design directory (T018).

    A directory only counts as a Design when it ships a ``design.tex`` —
    stray/empty directories never enter the catalog (a catalog row without
    a template would fail generation with a confusing error).
    """
    count = 0
    for design_dir in sorted(p for p in DESIGNS_DIR.iterdir() if p.is_dir()):
        if not (design_dir / "design.tex").is_file():
            continue
        template = design_dir.name
        name = template.capitalize()
        params_file = design_dir / "design.json"
        if params_file.is_file():
            try:
                params = json.loads(params_file.read_text(encoding="utf-8"))
                name = str(params.get("name") or name)
            except (OSError, ValueError):
                pass
        conn.execute(
            "INSERT INTO design (slug, name, template_path) VALUES (?, ?, ?) "
            "ON CONFLICT(slug) DO UPDATE SET "
            "name = excluded.name, template_path = excluded.template_path",
            (template, name, template),
        )
        count += 1
    return count


def _answers_json(answers: Any) -> str:
    if isinstance(answers, str):
        return answers  # stored as-is (malformed fixture)
    return json.dumps(answers, ensure_ascii=False, sort_keys=True)


def seed_fixtures(conn: sqlite3.Connection) -> dict[str, int]:
    """Seed (or re-seed) the invented fixtures; idempotent upserts."""
    # At most one active conference (partial unique index): retire others first.
    conn.execute(
        "UPDATE conference SET is_active = 0 WHERE is_active = 1 AND id != ?",
        (CONFERENCE_ID,),
    )

    designs = _sync_designs(conn)

    c = _CONFERENCE
    conn.execute(
        """INSERT INTO conference (
               id, title, edition_label, start_date, end_date, venue,
               organizers, foreword_text, intro_text, cover_images,
               design_slug, chart_settings, field_definitions, is_active
           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(id) DO UPDATE SET
               title = excluded.title,
               edition_label = excluded.edition_label,
               start_date = excluded.start_date,
               end_date = excluded.end_date,
               venue = excluded.venue,
               organizers = excluded.organizers,
               foreword_text = excluded.foreword_text,
               intro_text = excluded.intro_text,
               cover_images = excluded.cover_images,
               design_slug = excluded.design_slug,
               chart_settings = excluded.chart_settings,
               field_definitions = excluded.field_definitions,
               is_active = excluded.is_active""",
        (
            c["id"], c["title"], c["edition_label"], c["start_date"],
            c["end_date"], c["venue"], c["organizers"], c["foreword_text"],
            c["intro_text"],
            json.dumps(c["cover_images"], ensure_ascii=False),
            c["design_slug"],
            json.dumps(c["chart_settings"], ensure_ascii=False),
            json.dumps(c["field_definitions"], ensure_ascii=False),
            c["is_active"],
        ),
    )

    for (pid, surname, given, variants, email, affiliation, bio,
         photo_path, nationality) in _PROFILES:
        conn.execute(
            """INSERT INTO profile (
                   id, primary_surname, primary_given_name, other_name_variants,
                   email, affiliation, bio, photo_path, nationality,
                   github_username
               ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(id) DO UPDATE SET
                   primary_surname = excluded.primary_surname,
                   primary_given_name = excluded.primary_given_name,
                   other_name_variants = excluded.other_name_variants,
                   email = excluded.email,
                   affiliation = excluded.affiliation,
                   bio = excluded.bio,
                   photo_path = excluded.photo_path,
                   nationality = excluded.nationality,
                   github_username = excluded.github_username""",
            (
                pid, surname, given,
                json.dumps(list(variants), ensure_ascii=False),
                email, affiliation, bio, photo_path, nationality,
                _PROFILE_USERNAMES.get(pid),
            ),
        )

    accepted = 0
    for (eid, profile_id, answers, status, accepted_at, accepted_by,
         issue_ref) in _ENTRIES:
        if status == "accepted":
            accepted += 1
        conn.execute(
            """INSERT INTO participant_entry (
                   id, conference_id, profile_id, answers, submission_issue,
                   acceptance_status, accepted_at, accepted_by
               ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(conference_id, profile_id) DO UPDATE SET
                   answers = excluded.answers,
                   submission_issue = excluded.submission_issue,
                   acceptance_status = excluded.acceptance_status,
                   accepted_at = excluded.accepted_at,
                   accepted_by = excluded.accepted_by""",
            (
                eid, CONFERENCE_ID, profile_id, _answers_json(answers),
                issue_ref, status, accepted_at, accepted_by,
            ),
        )

    conn.commit()
    return {
        "conference": CONFERENCE_ID,
        "designs": designs,
        "profiles": len(_PROFILES),
        "entries": len(_ENTRIES),
        "accepted": accepted,
    }