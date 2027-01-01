"""Command-line interface (T022; contracts/cli.md).

Subcommands:

* ``generate``    — steps 2–9 of the generation workflow (everything except
  the permission check and the artifact upload, which live in the Actions
  workflow — R14: the CLI works fully locally, without GitHub);
* ``migrate``     — apply pending schema migrations (idempotent);
* ``seed-fixtures`` — seed a local/dev database with invented fixtures
  (idempotent; warns when the committed source-of-truth DB is targeted).

Exit codes (contracts/cli.md): 0 on success — including runs that produced
issues; 1 on internal error (unreadable database, compiler crash, bad
arguments). The compiled PDF and the issues report are always produced
together; generation never fails on missing participant data (FR-016).
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from .book.generator import DEFAULT_OUT_DIR, generate
from .config import ConferenceNotFoundError
from .db import connection
from .seed import seed_fixtures
from .submissions import export as submissions_export
from .submissions import process as submissions_process


class _Parser(argparse.ArgumentParser):
    """Argument parser that exits 1 on bad arguments (contracts/cli.md)."""

    def error(self, message: str):  # pragma: no cover - exercised via main
        self.print_usage(sys.stderr)
        print(f"error: {message}", file=sys.stderr)
        raise SystemExit(1)


def _build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="confbook",
        description="Deterministic conference book generation (LaTeX + SQLite).",
    )
    sub = parser.add_subparsers(dest="command", required=True,
                               parser_class=_Parser)

    p_gen = sub.add_parser(
        "generate", help="generate the book package (steps 2–9 of the workflow)"
    )
    p_gen.add_argument(
        "--db", default=str(connection.DEFAULT_DB_PATH),
        help="database path (default: %(default)s)",
    )
    p_gen.add_argument(
        "--conference", type=int, default=None,
        help="conference id (default: the single active conference)",
    )
    p_gen.add_argument(
        "--design", default=None,
        help="Design slug override (default: the conference's design)",
    )
    p_gen.add_argument(
        "--out", default=str(DEFAULT_OUT_DIR),
        help="output directory (default: %(default)s)",
    )
    p_gen.add_argument(
        "--no-compile", action="store_true",
        help="skip compilation (sources + report only)",
    )
    p_gen.add_argument(
        "--report-only", action="store_true",
        help="produce only the issues report (no sources, no compile, no zip)",
    )

    p_mig = sub.add_parser("migrate", help="apply pending schema migrations")
    p_mig.add_argument(
        "--db", default=str(connection.DEFAULT_DB_PATH),
        help="database path (default: %(default)s)",
    )

    p_seed = sub.add_parser(
        "seed-fixtures",
        help="seed a local/dev database with invented fixtures (idempotent)",
    )
    p_seed.add_argument(
        "--db", default=str(connection.DEFAULT_DB_PATH),
        help="database path (default: %(default)s)",
    )

    p_proc = sub.add_parser(
        "process-submission",
        help="process one submission issue (confirm, parse, validate, write, reply)",
    )
    p_proc.add_argument(
        "--issue-file", required=True,
        help="JSON of the issue plus the injected _event (contracts/cli.md)",
    )
    p_proc.add_argument(
        "--db", required=True,
        help="database path (required — explicit target, no default)",
    )
    p_proc.add_argument(
        "--photos-dir", default=str(connection.REPO_ROOT / "data" / "photos"),
        help="where processed photos are committed (default: %(default)s)",
    )
    p_proc.add_argument(
        "--no-fetch", action="store_true",
        help="reject any photo_url without fetching (offline mode / tests)",
    )
    p_proc.add_argument(
        "--countries",
        default=str(connection.REPO_ROOT / "site" / "assets" / "countries.json"),
        help="recognised-nationalities list (default: %(default)s)",
    )
    p_proc.add_argument(
        "--snapshot",
        default=str(connection.REPO_ROOT / "site" / "data" / "confbook.json"),
        help="public snapshot regenerated after acceptance (default: %(default)s)",
    )
    p_proc.add_argument(
        "--no-snapshot", action="store_true",
        help="skip snapshot regeneration",
    )
    p_proc.add_argument(
        "--report", default=None,
        help="write the JSON result record here (default: stdout)",
    )

    p_exp = sub.add_parser(
        "export-site-data",
        help="regenerate the public JSON snapshot the forms read",
    )
    p_exp.add_argument(
        "--db", required=True,
        help="database path (required — explicit target, no default)",
    )
    p_exp.add_argument(
        "--out",
        default=str(connection.REPO_ROOT / "site" / "data" / "confbook.json"),
        help="snapshot output path (default: %(default)s)",
    )
    return parser


def _cmd_generate(args: argparse.Namespace) -> int:
    conn = connection.connect(args.db)
    try:
        result = generate(
            conn,
            conference_id=args.conference,
            design_slug=args.design,
            out_dir=Path(args.out),
            compile_pdf=not args.no_compile,
            report_only=args.report_only,
            triggered_by="cli",
        )
    finally:
        conn.close()

    if result.status == "completed":
        print(f"status: completed (run {result.run_id})")
        if result.sources_hash:
            print(f"sources_hash: {result.sources_hash}")
        if result.package_dir:
            print(f"package: {result.package_dir}")
        if result.zip_path:
            print(f"zip: {result.zip_path}")
        if result.pdf_path:
            print(f"pdf: {result.pdf_path}")
        if result.report_path:
            print(f"report: {result.report_path}")
        if result.issues:
            print(f"issues: {len(result.issues)} (see REPORT.md)")
        return 0

    print(f"status: failed (run {result.run_id})", file=sys.stderr)
    if result.error:
        print(f"error: {result.error}", file=sys.stderr)
    if result.report_path:
        print(f"report: {result.report_path}", file=sys.stderr)
    return 1


def _cmd_migrate(args: argparse.Namespace) -> int:
    applied = connection.apply_migrations(args.db)
    print(f"database: {args.db}")
    if applied:
        print(f"migrations applied: {', '.join(str(v) for v in applied)}")
    else:
        print("migrations: already up to date")
    return 0


def _cmd_seed(args: argparse.Namespace) -> int:
    db_path = Path(args.db)
    try:
        if db_path.resolve() == connection.DEFAULT_DB_PATH.resolve():
            print(
                "warning: --db targets the committed source-of-truth database "
                "(data/confbook.db). In the upstream repository only the "
                "Actions workflow writes it; seed-fixtures is for local/dev "
                "copies.",
                file=sys.stderr,
            )
    except OSError:
        pass
    connection.apply_migrations(db_path)
    conn = connection.connect(db_path)
    try:
        summary = seed_fixtures(conn)
    finally:
        conn.close()
    print(
        "seeded: conference {conference}, designs {designs}, "
        "profiles {profiles}, entries {entries} ({accepted} accepted)".format(
            **summary
        )
    )
    return 0


def _cmd_process_submission(args: argparse.Namespace) -> int:
    try:
        issue = json.loads(Path(args.issue_file).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"error: cannot read issue file: {exc}", file=sys.stderr)
        return 2
    try:
        result = submissions_process.process_issue(
            issue,
            db_path=args.db,
            photos_dir=Path(args.photos_dir),
            countries_path=Path(args.countries),
            snapshot_path=(None if args.no_snapshot
                           else Path(args.snapshot)),
            no_fetch=args.no_fetch,
        )
    except Exception as exc:
        # Internal error: fail loudly (contracts/cli.md exit code 2);
        # processing is idempotent, so the retry is always safe.
        print(
            f"error: internal error while processing the submission: {exc}",
            file=sys.stderr,
        )
        return 2

    comment = result.pop("comment", "")
    if result["status"] != "noop" and comment:
        comment_path = (
            Path(args.report).parent / "submission-comment.md"
            if args.report else Path("submission-comment.md")
        )
        comment_path.write_text(comment, encoding="utf-8")
        result["comment_file"] = str(comment_path)

    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.report:
        Path(args.report).write_text(text + "\n", encoding="utf-8")
        print(f"status: {result['status']} (issue {result['issue_number']})")
    else:
        print(text)
    return 0


def _cmd_export_site_data(args: argparse.Namespace) -> int:
    out = submissions_export.export(
        args.db,
        args.out,
        connection.REPO_ROOT / "site" / "assets" / "countries.json",
    )
    print(f"snapshot written: {out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "generate":
            return _cmd_generate(args)
        if args.command == "migrate":
            return _cmd_migrate(args)
        if args.command == "seed-fixtures":
            return _cmd_seed(args)
        if args.command == "process-submission":
            return _cmd_process_submission(args)
        if args.command == "export-site-data":
            return _cmd_export_site_data(args)
    except ConferenceNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except sqlite3.Error as exc:
        print(f"error: database problem: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 1  # pragma: no cover — unreachable (subcommand is required)


if __name__ == "__main__":
    raise SystemExit(main())