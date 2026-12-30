"""SQLite access layer for ConfBook.

Constitution III: SQLite is the single source of truth; the schema is versioned
and every schema change ships with a tested migration. Constitution VII: all SQL
is parameterised — no value is ever interpolated into a statement here.

Generation opens the committed database read-only; migrations and run records
use a read-write connection.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Optional

# Repository root (…/confbook), resolved from this file so the default database
# location does not depend on the current working directory.
REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DB_PATH = REPO_ROOT / "data" / "confbook.db"
MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
SCHEMA_VERSION_TABLE = "schema_version"


def connect(
    db_path: str | Path = DEFAULT_DB_PATH, *, read_only: bool = False
) -> sqlite3.Connection:
    """Open the ConfBook SQLite database with foreign keys enabled.

    ``read_only=True`` opens the committed database through a read-only URI
    (used for generation, constitution III). Otherwise a read-write connection
    is returned (migrations, run records), creating parent directories as needed.
    """
    db_path = Path(db_path)
    if read_only:
        conn = sqlite3.connect(f"file:{db_path.resolve()}?mode=ro", uri=True)
    else:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# --- Migration framework (constitution III) ---------------------------------


def _ensure_version_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        f"""CREATE TABLE IF NOT EXISTS {SCHEMA_VERSION_TABLE} (
                version    INTEGER PRIMARY KEY,
                applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )"""
    )


def available_migrations(migrations_dir: Path = MIGRATIONS_DIR) -> list[tuple[int, Path]]:
    """Return ``(version, path)`` for each ``NNN_name.sql`` migration, ordered."""
    found: list[tuple[int, Path]] = []
    for path in Path(migrations_dir).glob("[0-9][0-9][0-9]_*.sql"):
        stem = path.name.split("_", 1)[0]
        if stem.isdigit():
            found.append((int(stem), path))
    found.sort(key=lambda item: item[0])
    return found


def applied_versions(conn: sqlite3.Connection) -> set[int]:
    """Versions already recorded in ``schema_version``."""
    _ensure_version_table(conn)
    rows = conn.execute(f"SELECT version FROM {SCHEMA_VERSION_TABLE}").fetchall()
    return {int(row["version"]) for row in rows}


def apply_migrations(
    db_path: str | Path = DEFAULT_DB_PATH,
    *,
    migrations_dir: Path = MIGRATIONS_DIR,
) -> list[int]:
    """Apply pending migrations in version order; return the versions applied.

    Idempotent: migrations already recorded in ``schema_version`` are skipped,
    so re-applying is a no-op (constitution III: "Processing the same issue
    twice MUST produce the same result").
    """
    conn = connect(db_path)
    try:
        _ensure_version_table(conn)
        conn.commit()
        done = applied_versions(conn)
        applied: list[int] = []
        for version, path in available_migrations(migrations_dir):
            if version in done:
                continue
            sql = path.read_text(encoding="utf-8")
            conn.executescript(sql)  # applies the DDL
            conn.execute(
                f"INSERT INTO {SCHEMA_VERSION_TABLE} (version) VALUES (?)",
                (version,),
            )
            conn.commit()
            applied.append(version)
        return applied
    finally:
        conn.close()


# --- Generation queries (T008) — all parameterised (constitution VII) -------


def get_active_conference(conn: sqlite3.Connection) -> Optional[sqlite3.Row]:
    """The single active Conference (``is_active = 1``), or None."""
    return conn.execute("SELECT * FROM conference WHERE is_active = 1").fetchone()


def get_design(conn: sqlite3.Connection, slug: str) -> Optional[sqlite3.Row]:
    """The built-in Design with this slug, or None."""
    return conn.execute("SELECT * FROM design WHERE slug = ?", (slug,)).fetchone()


def get_accepted_entries(
    conn: sqlite3.Connection, conference_id: int
) -> list[sqlite3.Row]:
    """Accepted participant entries for one conference, joined with their Profile.

    FR-018: only ``acceptance_status = 'accepted'`` rows are read; unconfirmed
    submissions and hand-edited files never contribute. Ordering is applied later
    by ``book.sorting`` (deterministic surname ordering).
    """
    return conn.execute(
        """
        SELECT pe.id          AS entry_id,
               pe.answers     AS answers,
               pe.accepted_at AS accepted_at,
               pe.accepted_by AS accepted_by,
               p.id           AS profile_id,
               p.primary_surname,
               p.primary_given_name,
               p.other_name_variants,
               p.email,
               p.affiliation,
               p.bio,
               p.photo_path,
               p.nationality
        FROM participant_entry AS pe
        JOIN profile AS p ON p.id = pe.profile_id
        WHERE pe.conference_id = ?
          AND pe.acceptance_status = 'accepted'
        """,
        (conference_id,),
    ).fetchall()


#: Generation run state machine (T008): queued -> running -> completed | failed.
#: A run that hits an internal error before it starts fails directly from
#: ``queued`` — an error must never orphan a queued row. ``completed`` and
#: ``failed`` are terminal.
_RUN_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "queued": ("running", "failed"),
    "running": ("completed", "failed"),
    "completed": (),
    "failed": (),
}


def _get_run(conn: sqlite3.Connection, run_id: int) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM generation_run WHERE id = ?", (run_id,)
    ).fetchone()
    if row is None:
        raise ValueError(f"no generation_run with id {run_id!r}")
    return row


def _check_run_transition(current: str, target: str) -> None:
    allowed = _RUN_TRANSITIONS.get(current)
    if allowed is None:  # the schema CHECK constraint makes this impossible
        raise ValueError(f"unknown generation_run status {current!r}")
    if target not in allowed:
        raise ValueError(
            f"invalid generation_run transition {current!r} -> {target!r}"
        )


def get_generation_run(
    conn: sqlite3.Connection, run_id: int
) -> Optional[sqlite3.Row]:
    """Read one generation_run row, or None (T008d: read side)."""
    return conn.execute(
        "SELECT * FROM generation_run WHERE id = ?", (run_id,)
    ).fetchone()


def create_generation_run(
    conn: sqlite3.Connection,
    *,
    conference_id: int,
    design_slug: str,
    triggered_by: str,
) -> int:
    """Record a new run at state ``queued``; returns the new run id.

    State machine (T008): queued -> running -> completed | failed. Callers
    (local workflow, Actions) move the run explicitly via
    :func:`start_generation_run` once generation actually begins.
    """
    cur = conn.execute(
        """
        INSERT INTO generation_run
            (conference_id, design_slug_snapshot, triggered_by, status)
        VALUES (?, ?, ?, 'queued')
        """,
        (conference_id, design_slug, triggered_by),
    )
    conn.commit()
    return int(cur.lastrowid)


def start_generation_run(conn: sqlite3.Connection, run_id: int) -> None:
    """Transition queued -> running and stamp ``started_at``."""
    row = _get_run(conn, run_id)
    _check_run_transition(row["status"], "running")
    conn.execute(
        """
        UPDATE generation_run
        SET status = 'running',
            started_at = strftime('%Y-%m-%dT%H:%M:%fZ','now')
        WHERE id = ?
        """,
        (run_id,),
    )
    conn.commit()


def finish_generation_run(
    conn: sqlite3.Connection,
    run_id: int,
    *,
    status: str,
    artifact_url: Optional[str] = None,
    report_path: Optional[str] = None,
    sources_hash: Optional[str] = None,
) -> None:
    """Close a run as ``completed`` or ``failed`` (internal error only).

    Enforces the state machine: only a ``running`` run completes; a run may
    fail from ``running`` (compiler crash, unreadable DB mid-run) or from
    ``queued`` (error before start). Terminal runs reject further
    transitions.
    """
    if status not in ("completed", "failed"):
        raise ValueError(f"cannot finish a run with status {status!r}")
    row = _get_run(conn, run_id)
    _check_run_transition(row["status"], status)
    conn.execute(
        """
        UPDATE generation_run
        SET status = ?, artifact_url = ?, report_path = ?, sources_hash = ?,
            finished_at = strftime('%Y-%m-%dT%H:%M:%fZ','now')
        WHERE id = ?
        """,
        (status, artifact_url, report_path, sources_hash, run_id),
    )
    conn.commit()


def record_issue(
    conn: sqlite3.Connection,
    *,
    generation_id: int,
    category: str,
    detail: str,
    participant_name: Optional[str] = None,
    profile_id: Optional[int] = None,
) -> int:
    """Append one issue row (FR-017: exactly one row per unusable item)."""
    cur = conn.execute(
        """
        INSERT INTO issues (generation_id, participant_name, profile_id, category, detail)
        VALUES (?, ?, ?, ?, ?)
        """,
        (generation_id, participant_name, profile_id, category, detail),
    )
    conn.commit()
    return int(cur.lastrowid)