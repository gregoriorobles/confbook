"""The confirmation → parse → validate → write → reply orchestrator (T009).

One issue = one submission attempt (research.md R2/R3). The workflow feeds
this module one issue JSON (``gh api`` output plus the injected ``_event``);
the module is also runnable locally via ``confbook process-submission`` so
every rule is testable without GitHub (Development Workflow).

Result statuses (contracts/cli.md):

- ``accepted``      — confirmed + valid; entry/profile/conference written.
- ``rejected``      — confirmed but invalid; every error named; nothing but
                      the audit row is written (FR-009, FR-010).
- ``not_confirmed`` — not confirmed yet (open issue, or closed by a non-
                      author — SC-011); the reply explains; nothing stored.
- ``noop``          — already terminal with the same payload hash, or no
                      ConfBook label (FR-013: same result on re-processing).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from ..db import connection
from . import export, payload as payload_lib, photo, validate

LABEL_PARTICIPANT = "submission"
LABEL_CONFERENCE = "conference-setup"


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _default_countries() -> Path:
    return connection.REPO_ROOT / "site" / "assets" / "countries.json"


def _default_photos_dir() -> Path:
    return connection.REPO_ROOT / "data" / "photos"


def _labels(issue: dict) -> set[str]:
    labels = issue.get("labels") or []
    names = {
        str(item.get("name", "")) if isinstance(item, dict) else str(item)
        for item in labels
    }
    return names


def _is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _stored_relpath(stored: Path) -> str:
    """Repo-relative storage path for ``profile.photo_path`` (v1 convention)."""
    try:
        return str(Path(stored).resolve().relative_to(connection.REPO_ROOT))
    except ValueError:
        return str(stored)


def _result(issue_number, kind, status, errors, *, db_changed=False,
            photo_info=None, comment=""):
    return {
        "issue_number": issue_number,
        "kind": kind,
        "status": status,
        "errors": list(errors),
        "comment": comment,
        "comment_file": None,
        "db_changed": db_changed,
        "photo": photo_info,
    }


# --- Reply comments (FR-010: every submission receives a reply) -------------


def _accepted_comment(kind: str, issue_number: int, payload: dict,
                      conference_label: str) -> str:
    if kind == "participant":
        profile = payload.get("profile") or {}
        name = " ".join(
            part for part in (
                str(profile.get("primary_given_name", "")).strip(),
                str(profile.get("primary_surname", "")).strip(),
            ) if part
        )
        return (
            "## ConfBook submission accepted\n\n"
            f"Thank you{name and ' ' + name} — your data has been accepted "
            f"into **{conference_label}**.\n\n"
            "- Your participation is now part of the conference book's "
            "accepted participant data.\n"
            "- Your profile was stored so the registration form can pre-fill "
            "it next time.\n\n"
            "To correct something, submit a new entry through the "
            "registration form — the newer submission supersedes this one. "
            "This issue remains as the audit trail.\n"
        )
    conference = payload.get("conference") or {}
    label = str(conference.get("title", ""))
    if conference.get("edition_label"):
        label += f" ({conference['edition_label']})"
    activated = " and activated" if conference.get("activate") else ""
    return (
        "## Conference setup accepted\n\n"
        f"**{label}** has been saved{activated}.\n\n"
        "The registration form now uses its field definitions. Changing the "
        "definitions later does not alter already-accepted participant "
        "entries.\n"
    )


def _rejected_comment(errors: list[str]) -> str:
    lines = [
        "## ConfBook submission not accepted\n",
        "Your submission was **not** stored. The following problem(s) must "
        "be fixed:\n",
    ]
    lines += [f"{index}. {error}" for index, error in enumerate(errors, 1)]
    lines.append(
        "\nFix the problem(s) and submit again through the form — every "
        "attempt opens a new issue. Nothing from this attempt was saved.\n"
    )
    return "\n".join(lines)


def _not_confirmed_comment(actor: Optional[str], author: Optional[str]) -> str:
    return (
        "## ConfBook submission not confirmed\n\n"
        f"This issue was closed by {actor or 'someone other than its author'}"
        f", not by its author ({author}). A submission is confirmed only "
        "when the issue's **author** closes it, so nothing has been stored.\n\n"
        "To confirm: reopen the issue and close it yourself. If the close "
        "was accidental, no harm done — the data was not submitted.\n"
    )


# --- Audit record ------------------------------------------------------------


def _upsert_submission(conn, *, issue_number, kind, author_login,
                       entered_username, status, payload_text, payload_hash,
                       consent_text=None, consent_at=None, errors=None,
                       result_comment=""):
    conn.execute(
        """INSERT INTO submissions (
               issue_number, kind, author_login, entered_username, status,
               payload, payload_hash, consent_text, consent_at, errors,
               result_comment, processed_at
           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(issue_number) DO UPDATE SET
               kind = excluded.kind,
               author_login = excluded.author_login,
               entered_username = excluded.entered_username,
               status = excluded.status,
               payload = excluded.payload,
               payload_hash = excluded.payload_hash,
               consent_text = excluded.consent_text,
               consent_at = excluded.consent_at,
               errors = excluded.errors,
               result_comment = excluded.result_comment,
               processed_at = excluded.processed_at""",
        (
            issue_number, kind, author_login, entered_username, status,
            payload_text, payload_hash, consent_text, consent_at,
            json.dumps(errors or [], ensure_ascii=False), result_comment,
            _now(),
        ),
    )


def _reject(conn, issue_number, kind, author, payload, payload_hash, errors):
    comment = _rejected_comment(errors)
    entered = payload.get("github_username") if isinstance(
        payload.get("github_username"), str) else None
    _upsert_submission(
        conn, issue_number=issue_number, kind=kind, author_login=author,
        entered_username=entered, status="rejected",
        payload_text=payload_lib.canonical_payload(payload),
        payload_hash=payload_hash, errors=errors, result_comment=comment,
    )
    return "rejected", errors, None


# --- Write paths --------------------------------------------------------------


def _write_participant(conn, payload, *, issue_number, author, conf_id,
                       photo_relpath):
    profile = payload["profile"]
    username = str(payload["github_username"]).strip().lower()
    variants = [str(v).strip()
                for v in (profile.get("other_name_variants") or [])]
    email = (profile.get("email") or "").strip() or None
    nationality = (profile.get("nationality") or "").strip() or None

    existing = conn.execute(
        "SELECT id, photo_path FROM profile WHERE github_username = ?",
        (username,),
    ).fetchone()
    if existing is not None:
        profile_id = existing["id"]
        # A submission without a photo keeps any stored one (optional field).
        photo_path = photo_relpath if photo_relpath else existing["photo_path"]
        conn.execute(
            """UPDATE profile SET
                   primary_surname = ?, primary_given_name = ?,
                   other_name_variants = ?, email = ?, affiliation = ?,
                   bio = ?, nationality = ?, photo_path = ?,
                   github_username = ?, updated_at = ?
               WHERE id = ?""",
            (
                str(profile["primary_surname"]).strip(),
                str(profile["primary_given_name"]).strip(),
                json.dumps(variants, ensure_ascii=False), email,
                str(profile["affiliation"]).strip(),
                profile.get("bio") or "", nationality, photo_path,
                username, _now(), profile_id,
            ),
        )
    else:
        cursor = conn.execute(
            """INSERT INTO profile (
                   primary_surname, primary_given_name, other_name_variants,
                   email, affiliation, bio, nationality, photo_path,
                   github_username
               ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                str(profile["primary_surname"]).strip(),
                str(profile["primary_given_name"]).strip(),
                json.dumps(variants, ensure_ascii=False), email,
                str(profile["affiliation"]).strip(),
                profile.get("bio") or "", nationality, photo_relpath,
                username,
            ),
        )
        profile_id = cursor.lastrowid

    # One entry per (conference, profile): a newer confirmed submission
    # supersedes the older one in place (US4, SC-008). Automatic acceptance:
    # accepted_by is the issue author (FR-013, SC-012).
    conn.execute(
        """INSERT INTO participant_entry (
               conference_id, profile_id, answers, submission_issue,
               acceptance_status, accepted_at, accepted_by, updated_at
           ) VALUES (?, ?, ?, ?, 'accepted', ?, ?, ?)
           ON CONFLICT(conference_id, profile_id) DO UPDATE SET
               answers = excluded.answers,
               submission_issue = excluded.submission_issue,
               acceptance_status = 'accepted',
               accepted_at = excluded.accepted_at,
               accepted_by = excluded.accepted_by,
               updated_at = excluded.updated_at""",
        (
            conf_id, profile_id,
            json.dumps(payload.get("answers") or {}, ensure_ascii=False),
            f"#{issue_number}", _now(), author, _now(),
        ),
    )


def _write_conference(conn, payload, *, issue_number):
    conference = payload["conference"]
    definitions = json.dumps(conference["field_definitions"],
                             ensure_ascii=False)
    existing = conn.execute(
        "SELECT id FROM conference WHERE title = ? AND edition_label = ?",
        (conference["title"], conference.get("edition_label")),
    ).fetchone()
    if existing is not None:
        conference_id = existing["id"]
        conn.execute(
            """UPDATE conference SET
                   start_date = ?, end_date = ?, venue = ?, organizers = ?,
                   foreword_text = ?, intro_text = ?, design_slug = ?,
                   field_definitions = ?, updated_at = ?
               WHERE id = ?""",
            (
                conference.get("start_date"), conference.get("end_date"),
                conference.get("venue"), conference.get("organizers"),
                conference.get("foreword_text"), conference.get("intro_text"),
                conference.get("design_slug"), definitions, _now(),
                conference_id,
            ),
        )
    else:
        cursor = conn.execute(
            """INSERT INTO conference (
                   title, edition_label, start_date, end_date, venue,
                   organizers, foreword_text, intro_text, design_slug,
                   field_definitions, is_active
               ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
            (
                conference["title"], conference.get("edition_label"),
                conference.get("start_date"), conference.get("end_date"),
                conference.get("venue"), conference.get("organizers"),
                conference.get("foreword_text"), conference.get("intro_text"),
                conference.get("design_slug"), definitions,
            ),
        )
        conference_id = cursor.lastrowid

    if conference.get("activate"):
        # FR-025: exactly one active conference — retire the previous one in
        # the same transaction (ux_conference_one_active).
        conn.execute(
            "UPDATE conference SET is_active = 0 "
            "WHERE is_active = 1 AND id != ?",
            (conference_id,),
        )
        conn.execute(
            "UPDATE conference SET is_active = 1, updated_at = ? WHERE id = ?",
            (_now(), conference_id),
        )
    return conference_id


# --- Kind handlers -------------------------------------------------------------


def _handle_participant(conn, issue_number, author, payload, payload_hash,
                        photos_dir, countries_path, no_fetch):
    conference = connection.get_active_conference(conn)
    if conference is None:
        return _reject(
            conn, issue_number, "participant", author, payload,
            payload_hash,
            ["there is no active conference to submit to — ask an "
             "administrator to set one up first"],
        )
    raw_definitions = conference["field_definitions"]
    field_definitions = json.loads(raw_definitions) if raw_definitions else []
    countries = export.load_countries(countries_path or _default_countries())

    errors = validate.validate_participant(
        payload, author_login=author or "",
        field_definitions=field_definitions, countries=countries,
    )

    username = ""
    raw_username = payload.get("github_username")
    if isinstance(raw_username, str):
        username = raw_username.strip().lower()

    photo_info = None
    photo_relpath = None
    if not errors:
        photo_url = (payload.get("profile") or {}).get("photo_url")
        if not _is_blank(photo_url):
            if no_fetch:
                errors.append(
                    "photo fetching is disabled in this run (--no-fetch); "
                    "resubmit without a photo_url, or retry on GitHub where "
                    "the photo can be fetched"
                )
            else:
                try:
                    stored = photo.fetch_and_store(
                        str(photo_url),
                        Path(photos_dir) if photos_dir else _default_photos_dir(),
                        username,
                    )
                    photo_info = {"url": str(photo_url),
                                  "stored": _stored_relpath(stored)}
                    photo_relpath = photo_info["stored"]
                except photo.PhotoError as exc:
                    errors.append(str(exc))

    if errors:
        return _reject(conn, issue_number, "participant", author, payload,
                       payload_hash, errors)

    _write_participant(conn, payload, issue_number=issue_number, author=author,
                       conf_id=conference["id"], photo_relpath=photo_relpath)
    label = str(conference["title"])
    if conference["edition_label"]:
        label += f" ({conference['edition_label']})"
    consent = payload.get("consent") or {}
    comment = _accepted_comment("participant", issue_number, payload,
                                label)
    _upsert_submission(
        conn, issue_number=issue_number, kind="participant",
        author_login=author, entered_username=username or None,
        status="accepted",
        payload_text=payload_lib.canonical_payload(payload),
        payload_hash=payload_hash,
        consent_text=consent.get("text"), consent_at=consent.get("accepted_at"),
        errors=[], result_comment=comment,
    )
    return "accepted", [], photo_info


def _handle_conference(conn, issue, issue_number, author, payload,
                       payload_hash):
    design_slugs = {row["slug"]
                    for row in conn.execute("SELECT slug FROM design")}
    errors = validate.validate_conference(
        payload, author_association=issue.get("author_association"),
        design_slugs=design_slugs,
    )
    if errors:
        return _reject(conn, issue_number, "conference", author, payload,
                       payload_hash, errors)

    _write_conference(conn, payload, issue_number=issue_number)
    comment = _accepted_comment("conference", issue_number, payload, "")
    _upsert_submission(
        conn, issue_number=issue_number, kind="conference",
        author_login=author, entered_username=None, status="accepted",
        payload_text=payload_lib.canonical_payload(payload),
        payload_hash=payload_hash, errors=[], result_comment=comment,
    )
    return "accepted", [], None


# --- Entry point ----------------------------------------------------------------


def process_issue(issue: dict, *, db_path, photos_dir=None, countries_path=None,
                  snapshot_path=None, no_fetch=False) -> dict:
    """Process one submission issue end to end; return the result record.

    Raises on internal errors (the caller turns those into exit code 2 —
    idempotency makes the retry safe).
    """
    issue_number = issue.get("number")
    labels = _labels(issue)
    if not (labels & {LABEL_PARTICIPANT, LABEL_CONFERENCE}):
        return _result(
            issue_number, None, "noop",
            ["the issue does not carry a ConfBook submission label "
             "('submission' or 'conference-setup')"],
        )
    kind = "conference" if LABEL_CONFERENCE in labels else "participant"

    # Confirmation (research.md R2): the issue must be closed, and the close
    # must be the author's own. A non-author close never confirms (SC-011).
    event = issue.get("_event") or {}
    action = event.get("action")
    actor = event.get("actor_login")
    author = (issue.get("user") or {}).get("login")

    if issue.get("state") != "closed":
        return _result(
            issue_number, kind, "not_confirmed",
            ["the issue is still open — closing it is what confirms the "
             "submission"],
            comment=(
                "## ConfBook submission not confirmed\n\n"
                "This issue is still open. A submission is confirmed by its "
                "author **closing the issue**; until then nothing has been "
                "stored.\n"
            ),
        )
    if action not in ("closed", "manual"):
        return _result(
            issue_number, kind, "not_confirmed",
            [f"unknown event action {action!r}"],
            comment=_not_confirmed_comment(actor, author),
        )
    if (actor or "") != (author or ""):
        return _result(
            issue_number, kind, "not_confirmed",
            [f"the issue was closed by {actor!r}, not by its author "
             f"{author!r}"],
            comment=_not_confirmed_comment(actor, author),
        )

    # Confirmed from here on — database access begins.
    conn = connection.connect(db_path)
    try:
        try:
            payload = payload_lib.parse_submission(issue.get("body"))
        except payload_lib.PayloadError as exc:
            comment = _rejected_comment([str(exc)])
            _upsert_submission(
                conn, issue_number=issue_number, kind=kind, author_login=author,
                entered_username=None, status="rejected", payload_text="{}",
                payload_hash="", errors=[str(exc)], result_comment=comment,
            )
            conn.commit()
            return _result(issue_number, kind, "rejected", [str(exc)],
                           db_changed=True, comment=comment)

        payload_hash = payload_lib.payload_hash(payload)
        existing = conn.execute(
            "SELECT status, payload_hash FROM submissions WHERE issue_number = ?",
            (issue_number,),
        ).fetchone()
        if (existing is not None
                and existing["status"] in ("accepted", "rejected")
                and existing["payload_hash"] == payload_hash):
            # FR-013: processing the same issue twice produces the same
            # result — and the second pass changes nothing and replies
            # nothing (the first pass already replied).
            return _result(issue_number, kind, "noop", [])

        if kind == "participant":
            status, errors, photo_info = _handle_participant(
                conn, issue_number, author, payload, payload_hash,
                photos_dir, countries_path, no_fetch,
            )
        else:
            status, errors, photo_info = _handle_conference(
                conn, issue, issue_number, author, payload, payload_hash,
            )
        conn.commit()

        if status == "accepted" and snapshot_path is not None:
            export.export(db_path, snapshot_path,
                          countries_path or _default_countries())

        comment = ""
        row = conn.execute(
            "SELECT result_comment FROM submissions WHERE issue_number = ?",
            (issue_number,),
        ).fetchone()
        if row is not None:
            comment = row["result_comment"] or ""
        return _result(
            issue_number, kind, status, errors,
            db_changed=(status in ("accepted", "rejected")),
            photo_info=photo_info, comment=comment,
        )
    finally:
        conn.close()