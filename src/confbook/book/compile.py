"""Compilation of the generated package (T020, T031).

Runs the exact single command recorded in COMPILE.txt — twice, so
cross-references and the table of contents resolve (generated-package.md) —
from the package's ``sources/`` directory, with no shell-escape and no
network (FR-005; constitution VII: the compiler gets no escape hatch).

A compile failure is an internal run error (``status = failed``); missing or
unusable participant data must never cause it (FR-016) — content.py guarantees
that by escaping everything and omitting empty elements.

The compiler log is kept (``build/main.log`` plus the captured text) for the
issue detection of T031 (Overfull boxes, missing characters).
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

#: The single compile command, recorded verbatim in COMPILE.txt (T013).
#: Run from the package's ``sources/`` directory; output goes to ``../build``.
COMPILE_COMMAND = (
    "xelatex -no-shell-escape -interaction=nonstopmode "
    "-output-directory=../build main.tex"
)

#: Run twice so cross-references and the TOC resolve (generated-package.md).
COMPILE_PASSES = 2

#: Wall-clock limit per pass (research R11/performance goals: the whole
#: 100-participant generation+compile must stay far below 30 minutes).
COMPILE_TIMEOUT_S = 900


@dataclass(frozen=True)
class CompileResult:
    """Outcome of compiling one package."""

    ok: bool
    log_text: str  #: captured compiler output of the final pass ("" if none)
    log_path: Optional[Path]  #: build/main.log when it exists
    error: Optional[str]  #: internal-error message when ok is False


def _read_log(build_dir: Path) -> tuple[str, Optional[Path]]:
    log_path = build_dir / "main.log"
    if log_path.is_file():
        try:
            return log_path.read_text(encoding="utf-8", errors="replace"), log_path
        except OSError:
            return "", None
    return "", None


def compile_package(sources_dir: Path) -> CompileResult:
    """Compile ``sources_dir/main.tex`` twice; return the result + log.

    Never raises on TeX-level failures (they come back as ``ok=False``);
    only a missing compiler or a timeout is reported as an error message.
    """
    if shutil.which("xelatex") is None:
        return CompileResult(
            False,
            "",
            None,
            "xelatex not found on PATH; a full TeX Live installation is "
            "required (FR-005).",
        )

    build_dir = Path(sources_dir).parent / "build"
    build_dir.mkdir(parents=True, exist_ok=True)
    cmd = COMPILE_COMMAND.split()  # fixed, quoted-free argument list; no shell

    captured = ""
    for pass_no in range(1, COMPILE_PASSES + 1):
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(sources_dir),
                capture_output=True,
                text=True,
                timeout=COMPILE_TIMEOUT_S,
            )
        except subprocess.TimeoutExpired:
            return CompileResult(
                False, "", None,
                f"xelatex timed out after {COMPILE_TIMEOUT_S}s (pass {pass_no}).",
            )
        except OSError as exc:
            return CompileResult(
                False, "", None, f"could not run xelatex: {exc}"
            )
        captured = (proc.stdout or "") + (proc.stderr or "")
        if proc.returncode != 0:
            log_text, log_path = _read_log(build_dir)
            return CompileResult(
                False,
                log_text or captured,
                log_path,
                f"xelatex exited with code {proc.returncode} on pass {pass_no} "
                f"(see build/main.log).",
            )

    log_text, log_path = _read_log(build_dir)
    if not log_text:
        log_text = captured
    pdf_path = build_dir / "main.pdf"

    # nonstopmode can leave a partial PDF behind after TeX-level errors; the
    # log's error lines ("!" at column 0) are the authoritative signal.
    error_lines = [
        line for line in log_text.splitlines() if line.startswith("!")
    ]
    if error_lines:
        return CompileResult(
            False, log_text, log_path,
            f"TeX reported {len(error_lines)} error(s): {error_lines[0][:120]} "
            f"(see build/main.log).",
        )
    if not pdf_path.is_file():
        return CompileResult(
            False, log_text, log_path, "xelatex produced no PDF."
        )
    return CompileResult(True, log_text, log_path, None)