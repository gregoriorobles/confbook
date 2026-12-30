"""GitHub Actions entry point (T023; contracts/cli.md, R14).

The Actions workflow and the CLI are two entry points over the *same*
generation logic (:mod:`confbook.book.generator`). This module is the
workflow's entry point: it reads configuration from the environment (or CLI
arguments), runs generation with ``triggered_by="actions"``, and emits GitHub
Actions annotations so problems surface in the run summary.

The permission check and the artifact upload live in the workflow YAML, not
here — generation itself never talks to GitHub (Principle IV, R14: all logic
runs locally without GitHub). Exit codes match the CLI: 0 on success
(including runs that produced issues), 1 on internal error.
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from pathlib import Path

from ..book.generator import DEFAULT_OUT_DIR, generate
from ..config import ConferenceNotFoundError
from ..db import connection


def _env(name: str, default: str = "") -> str:
    """Read an environment variable, falling back to ``default``."""
    value = os.environ.get(name)
    return value if value not in (None, "") else default


def annotate(level: str, message: str) -> None:
    """Emit a GitHub Actions workflow command.

    ``::warning::`` / ``::error::`` are interpreted by the Actions runner and
    shown in the run summary; printed to a plain log elsewhere they are
    harmless, so this works both in CI and locally (R14).
    """
    print(f"::{level}::{message}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="confbook-workflow",
        description="Generate the conference book (GitHub Actions entry point).",
    )
    parser.add_argument(
        "--db",
        default=_env("CONFBOOK_DB", str(connection.DEFAULT_DB_PATH)),
        help="database path (env CONFBOOK_DB; default: %(default)s)",
    )
    parser.add_argument(
        "--conference", type=int, default=None,
        help="conference id (default: the single active conference)",
    )
    parser.add_argument(
        "--design", default=None,
        help="Design slug override (default: the conference's design)",
    )
    parser.add_argument(
        "--out",
        default=_env("CONFBOOK_OUT", str(DEFAULT_OUT_DIR)),
        help="output directory (env CONFBOOK_OUT; default: %(default)s)",
    )
    parser.add_argument(
        "--no-compile", action="store_true",
        help="skip compilation (sources + report only)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    conn = connection.connect(args.db)
    try:
        result = generate(
            conn,
            conference_id=args.conference,
            design_slug=args.design,
            out_dir=Path(args.out),
            compile_pdf=not args.no_compile,
            report_only=False,
            triggered_by="actions",
        )
    except ConferenceNotFoundError as exc:
        annotate("error", f"conference not found: {exc}")
        return 1
    except sqlite3.Error as exc:
        annotate("error", f"database problem: {exc}")
        return 1
    except OSError as exc:
        annotate("error", f"{exc}")
        return 1
    finally:
        conn.close()

    # Surface every issue as a warning so it appears in the run summary.
    for item in result.issues:
        who = f"{item.participant}: " if item.participant else ""
        annotate("warning", f"{who}{item.field} ({item.category}): {item.detail}")

    if result.status == "completed":
        print(f"status: completed (run {result.run_id})")
        if result.sources_hash:
            print(f"sources_hash: {result.sources_hash}")
        if result.zip_path:
            # The workflow uploads this file as the artifact (R6).
            print(f"artifact: {result.zip_path}")
        if result.report_path:
            print(f"report: {result.report_path}")
        return 0

    annotate(
        "error",
        f"generation failed (run {result.run_id}): {result.error or 'unknown'}",
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())