"""The single generation engine shared by the CLI and the Actions workflow
(T021; contracts/cli.md: "the CLI and the workflow are two entry points over
the same logic").

Orchestrates steps 2–9 of contracts/generation-workflow.md:

2. read the conference setup (config.py) and the selected Design;
3. read accepted entries only (FR-018) and sort deterministically (T011);
4. assemble the content files (content.py — design-invariant, escaped);
5. process photos and cover images (images.py — validated, resized,
   metadata-stripped, R9);
6. resolve flags (flags.py — fixed built-in list);
7. emit deterministic sources + COMPILE.txt (research R11: no timestamps,
   no randomness, stable orders);
8. compile (compile.py — the recorded single command, run twice);
9. write REPORT.md (report.py) and zip the package.

Step 1 (permission check) and step 10 (artifact upload) live in
``confbook.workflow.generate`` — the CLI deliberately omits them (R14:
everything is runnable and testable locally, without GitHub).

Failure policy (FR-016, constitution VIII): missing or unusable participant
data never fails a run — it becomes an issue row + a REPORT.md line. Only
internal errors (unreadable database, invalid/missing Design, compiler
crash) fail the run, and a package that does not compile is never delivered.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import re
import shutil
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Optional, Sequence

from ..config import ConferenceNotFoundError, load_conference_setup  # noqa: F401
from ..db import connection
from ..db.connection import REPO_ROOT
from . import content as content_mod
from . import images as images_mod
from . import validation as validation_mod
from .compile import COMPILE_COMMAND, compile_package
from .flags import FLAG_ASSETS_DIR, resolve_flag
from .report import ReportItem, ReportMeta, build_report
from .sorting import sort_entries

#: Built-in designs ship inside the package (works for editable and wheel
#: installs alike); the design catalog's ``template_path`` selects one.
DESIGNS_DIR = Path(__file__).resolve().parents[1] / "designs"

DEFAULT_OUT_DIR = REPO_ROOT / "dist"

#: COMPILE.txt — records the single command verbatim (T013/T020).
_COMPILE_TXT = f"""\
ConfBook compile instructions
=============================

The package is self-contained: editable LaTeX sources under sources/, the
images they reference, this file, the compiled PDF (confbook.pdf) and the
issues report (REPORT.md).

Requirements: a full TeX Live installation (XeLaTeX with fontspec). The
compile needs no network access and no fonts from outside TeX Live
(FR-005 / research R4).

Compile from the package's sources/ directory. Run this single command
TWICE so cross-references and the table of contents resolve:

{COMPILE_COMMAND}
{COMPILE_COMMAND}

The PDF is written to build/main.pdf; the delivered package also contains
it as confbook.pdf. The deterministic artifact is the sources tree
(FR-006: identical data and design produce byte-identical sources); the
PDF itself may carry a creation timestamp.
"""


@dataclass(frozen=True)
class GenerationResult:
    """Outcome of one generation run."""

    run_id: int
    status: str  #: "completed" | "failed"
    sources_hash: Optional[str]
    package_dir: Optional[Path]
    zip_path: Optional[Path]
    pdf_path: Optional[Path]
    report_path: Optional[Path]
    issues: tuple[ReportItem, ...]
    error: Optional[str]  #: internal-error message when status == "failed"


# --- helpers ---------------------------------------------------------------------
def _package_slug(setup: Mapping[str, Any]) -> str:
    """Filesystem-safe package name: edition_label, else the conference title
    (config.py reports the fallback), else ``book``."""
    label = str(setup.get("edition_label") or "").strip()
    if not label:
        label = str(setup.get("title") or "").strip()
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", label).strip("-")
    return slug or "book"


def _design_sizes(design: Mapping[str, Any]) -> tuple[tuple[int, int], tuple[int, int]]:
    """(photo_px, cover_px) from the design's design.json; defaults otherwise."""
    template = str(design.get("template_path") or "")
    params_file = DESIGNS_DIR / template / "design.json"
    try:
        params = json.loads(params_file.read_text(encoding="utf-8"))
        photo = tuple(int(v) for v in params["photo_px"])
        cover = tuple(int(v) for v in params["cover_px"])
        if len(photo) == 2 and len(cover) == 2 and min(*photo, *cover) > 0:
            return photo, cover
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return images_mod.DEFAULT_PHOTO_SIZE, images_mod.DEFAULT_COVER_SIZE


def _sources_hash(sources_dir: Path) -> str:
    """SHA-256 over every file under sources/ (sorted relative paths).

    Deterministic (research R11): identical sources ⇒ identical hash, which
    the run record stores so regeneration noise is measurable (FR-006).
    """
    digest = hashlib.sha256()
    for path in sorted(sources_dir.rglob("*")):
        if path.is_file():
            rel = path.relative_to(sources_dir).as_posix()
            digest.update(rel.encode("utf-8"))
            digest.update(b"\0")
            digest.update(hashlib.sha256(path.read_bytes()).hexdigest().encode())
            digest.update(b"\n")
    return digest.hexdigest()


def _write_package_zip(zip_path: Path, package_dir: Path) -> None:
    """Zip the deliverables (never the build/ byproducts), deterministically:
    sorted names, fixed timestamps, DEFLATE."""
    names: list[Path] = []
    sources = package_dir / "sources"
    if sources.is_dir():
        names.extend(p for p in sorted(sources.rglob("*")) if p.is_file())
    for top in ("COMPILE.txt", "REPORT.md", "confbook.pdf"):
        candidate = package_dir / top
        if candidate.is_file():
            names.append(candidate)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in names:
            info = zipfile.ZipInfo(
                path.relative_to(package_dir).as_posix(),
                date_time=(1980, 1, 1, 0, 0, 0),
            )
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, path.read_bytes())


def _now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --- the engine --------------------------------------------------------------------
def generate(
    conn,
    *,
    conference_id: Optional[int] = None,
    design_slug: Optional[str] = None,
    out_dir: Path = DEFAULT_OUT_DIR,
    compile_pdf: bool = True,
    report_only: bool = False,
    triggered_by: str = "cli",
    artifact_url: Optional[str] = None,
) -> GenerationResult:
    """Generate the book package for one conference (steps 2–9).

    Raises :class:`confbook.config.ConferenceNotFoundError` when the
    conference cannot be resolved (bad argument — before any run is
    recorded). Any other internal error fails the run (status ``failed``)
    and re-raises; missing participant data never does (FR-016).
    """
    setup = load_conference_setup(conn, conference_id)
    snapshot = (design_slug or setup.data.get("design_slug") or "").strip() or None
    run_id = connection.create_generation_run(
        conn,
        conference_id=setup.conference_id,
        design_slug=snapshot,
        triggered_by=triggered_by,
    )
    connection.start_generation_run(conn, run_id)
    try:
        return _run(
            conn,
            setup=setup,
            run_id=run_id,
            design_slug=design_slug,
            out_dir=Path(out_dir),
            compile_pdf=compile_pdf,
            report_only=report_only,
            artifact_url=artifact_url,
        )
    except Exception as exc:
        # Internal error mid-run: close the run row so it is never orphaned
        # (T008), then re-raise for the entry point to report (exit 1).
        try:
            connection.finish_generation_run(
                conn, run_id, status="failed", artifact_url=artifact_url
            )
        except Exception:
            pass
        raise


def _run(
    conn,
    *,
    setup,
    run_id: int,
    design_slug: Optional[str],
    out_dir: Path,
    compile_pdf: bool,
    report_only: bool,
    artifact_url: Optional[str],
) -> GenerationResult:
    issues: list[tuple[ReportItem, Optional[int]]] = []

    def add_issue(
        field: str,
        category: str,
        detail: str,
        participant: Optional[str] = None,
        profile_id: Optional[int] = None,
    ) -> None:
        issues.append(
            (ReportItem(participant=participant, field=field, category=category,
                        detail=detail), profile_id)
        )

    # -- setup-data issues (config.py: missing fields, invalid JSON, invalid
    #    design slug, omitted optional pages — reported, never blocking).
    for issue in setup.issues:
        add_issue(issue["field"], issue["category"], issue["detail"])

    # -- Design resolution (T043: never crash, never silently fall back).
    design: Optional[Mapping[str, Any]] = None
    if design_slug:
        row = connection.get_design(conn, design_slug)
        if row is None:
            add_issue(
                "design",
                "other",
                f"design override '{design_slug}' does not reference an "
                "existing Design; no design was substituted",
            )
        else:
            design = dict(row)
    else:
        design = setup.design

    if design is None:
        # No usable Design: the package cannot be built. Record everything,
        # write the report, fail the run cleanly (T043).
        report_path = _write_report(out_dir, issues, setup, None, 0)
        _mirror_issues(conn, run_id, issues)
        connection.finish_generation_run(
            conn, run_id, status="failed", artifact_url=artifact_url,
            report_path="REPORT.md",
        )
        return GenerationResult(
            run_id=run_id, status="failed", sources_hash=None,
            package_dir=None, zip_path=None, pdf_path=None,
            report_path=report_path,
            issues=tuple(item for item, _ in issues),
            error="no usable Design; generation stopped before sources were "
                  "written (see REPORT.md)",
        )

    photo_size, cover_size = _design_sizes(design)
    write = not report_only

    # -- package layout ----------------------------------------------------------
    slug = _package_slug(setup.data)
    package_dir = out_dir / f"confbook-{slug}"
    zip_path = out_dir / f"confbook-{slug}.zip"
    sources_dir = package_dir / "sources"
    images_dir = sources_dir / "images"

    if write:
        # Regeneration overwrites: manual edits to sources/ are not preserved
        # (generated-package.md); the package is a pure function of the data.
        if package_dir.exists():
            shutil.rmtree(package_dir)
        zip_path.unlink(missing_ok=True)
        sources_dir.mkdir(parents=True, exist_ok=True)

    # -- entries (FR-018: accepted only; T011: deterministic sort) ---------------
    rows = connection.get_accepted_entries(conn, setup.conference_id)
    rows = sort_entries(rows)
    renders: list[content_mod.EntryRender] = []
    photo_relpaths: dict[int, Optional[str]] = {}
    flag_relpaths: dict[int, Optional[str]] = {}
    flag_codes: set[str] = set()

    for row in rows:
        display_name = " ".join(
            part for part in (
                str(row["primary_given_name"] or "").strip(),
                str(row["primary_surname"] or "").strip(),
            ) if part
        )
        # Accepted answers: parsed here so malformed JSON becomes exactly one
        # issue row (FR-017) and the entry still renders (FR-016).
        answers: Mapping[str, Any] = {}
        answers_parsed = False
        raw_answers = row["answers"]
        if raw_answers is not None and str(raw_answers).strip():
            try:
                parsed = json.loads(raw_answers)
                if isinstance(parsed, dict):
                    answers = parsed
                    answers_parsed = True
                else:
                    raise ValueError("answers JSON is not an object")
            except (TypeError, ValueError):
                add_issue(
                    "answers", "malformed_answer",
                    "the accepted answers are not valid JSON; the entry was "
                    "rendered without its answers",
                    participant=display_name,
                    profile_id=int(row["profile_id"]),
                )
        # Re-validate answers + links (T030): defence-in-depth over the
        # acceptance-time check. Problems are recorded, never raised; the
        # entry still renders (FR-016). Skipped when the JSON was malformed
        # (already reported) so a bad payload yields one issue, not many.
        if answers_parsed:
            for vissue in validation_mod.validate_answers(
                answers, setup.data.get("field_definitions")
            ):
                add_issue(
                    vissue.field, vissue.category, vissue.detail,
                    participant=display_name,
                    profile_id=int(row["profile_id"]),
                )
        variants: tuple[str, ...] = ()
        raw_variants = row["other_name_variants"]
        if raw_variants is not None and str(raw_variants).strip():
            try:
                parsed_variants = json.loads(raw_variants)
                if isinstance(parsed_variants, list):
                    variants = tuple(str(v) for v in parsed_variants if v)
                else:
                    raise ValueError("not a list")
            except (TypeError, ValueError):
                add_issue(
                    "other_name_variants", "other",
                    "other_name_variants is not valid JSON; it was ignored",
                    participant=display_name,
                    profile_id=int(row["profile_id"]),
                )

        # Photo (R9: validate, resize, strip metadata; problems never raise).
        photo = images_mod.process_photo(
            row["photo_path"],
            images_dir if write else None,
            profile_id=int(row["profile_id"]),
            size=photo_size,
            write=write,
        )
        if photo.problem is not None:
            add_issue(
                photo.problem.field, photo.problem.category, photo.problem.detail,
                participant=display_name,
                profile_id=int(row["profile_id"]),
            )
        else:
            photo_relpaths[int(row["profile_id"])] = photo.relpath

        # Flag (T016): recognised ⇒ asset; unrecognised/empty ⇒ none. US2's
        # issue row for unrecognised nationalities is added by T029 (Phase 4).
        flag = resolve_flag(row["nationality"])
        if flag.recognized and flag.relpath and flag.code:
            flag_relpaths[int(row["profile_id"])] = flag.relpath
            flag_codes.add(flag.code)

        renders.append(
            content_mod.EntryRender(
                entry_id=int(row["entry_id"]),
                profile_id=int(row["profile_id"]),
                display_name=display_name,
                nationality=str(row["nationality"] or ""),
                affiliation=str(row["affiliation"] or ""),
                bio=str(row["bio"] or ""),
                answers=answers,
                other_name_variants=variants,
            )
        )

    # -- cover images (FR-008: setup data; problems are setup-data issues) --------
    cover_relpaths: list[str] = []
    raw_covers = setup.data.get("cover_images")
    if raw_covers is None:
        cover_sources: Sequence[Any] = []
    elif isinstance(raw_covers, list):
        cover_sources = raw_covers
    else:
        cover_sources = []
        add_issue(
            "cover_images", "other",
            "cover_images is not a JSON list; it was ignored",
        )
    for index, source in enumerate(cover_sources, start=1):
        cover = images_mod.process_cover(
            source,
            images_dir if write else None,
            index=index,
            size=cover_size,
            write=write,
        )
        if cover.problem is not None:
            add_issue(
                cover.problem.field, cover.problem.category, cover.problem.detail
            )  # participant=None ⇒ REPORT.md setup-data section
        else:
            cover_relpaths.append(cover.relpath)  # type: ignore[arg-type]

    # -- report-only mode: detection done, no sources/compile/zip -----------------
    if report_only:
        report_path = _write_report(
            out_dir, issues, setup, None, len(renders),
            [r.display_name for r in renders],
        )
        _mirror_issues(conn, run_id, issues)
        connection.finish_generation_run(
            conn, run_id, status="completed", artifact_url=artifact_url,
            report_path="REPORT.md",
        )
        return GenerationResult(
            run_id=run_id, status="completed", sources_hash=None,
            package_dir=None, zip_path=None, pdf_path=None,
            report_path=report_path,
            issues=tuple(item for item, _ in issues),
            error=None,
        )

    # -- content files + design.tex + COMPILE.txt (steps 4, 7) --------------------
    book = content_mod.assemble(
        setup.data,
        renders,
        photo_relpaths=photo_relpaths,
        flag_relpaths=flag_relpaths,
        cover_relpaths=cover_relpaths,
    )
    for relpath, text in sorted(book.files.items()):
        target = sources_dir / relpath
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")

    template_dir = DESIGNS_DIR / str(design.get("template_path") or "")
    design_tex = template_dir / "design.tex"
    if not design_tex.is_file():
        raise FileNotFoundError(
            f"design '{design.get('slug')}' template missing: {design_tex}"
        )
    shutil.copyfile(design_tex, sources_dir / "design.tex")

    # Flags actually used (deterministic copy; only referenced assets ship).
    if flag_codes:
        flags_dir = images_dir / "flags"
        flags_dir.mkdir(parents=True, exist_ok=True)
        for code in sorted(flag_codes):
            shutil.copyfile(
                FLAG_ASSETS_DIR / f"{code}.png",
                flags_dir / f"{code}.png",
            )

    (package_dir / "COMPILE.txt").write_text(_COMPILE_TXT, encoding="utf-8",
                                             newline="\n")

    # -- hash (FR-006) + compile (step 8) ------------------------------------------
    sources_hash = _sources_hash(sources_dir)
    pdf_path: Optional[Path] = None
    compile_error: Optional[str] = None
    if compile_pdf:
        result = compile_package(sources_dir)
        if result.ok:
            produced = sources_dir.parent / "build" / "main.pdf"
            pdf_path = package_dir / "confbook.pdf"
            shutil.copyfile(produced, pdf_path)
        else:
            compile_error = result.error or "compilation failed"
            add_issue("compile", "other", compile_error)

    # -- REPORT.md (step 9) + zip ----------------------------------------------------
    report_path = _write_report(
        package_dir, issues, setup, sources_hash, len(renders),
        [r.display_name for r in renders],
    )
    _mirror_issues(conn, run_id, issues)

    if compile_error is not None:
        # A package that does not compile is a run failure and never a
        # delivered artifact (constitution VIII). Sources stay for debugging.
        connection.finish_generation_run(
            conn, run_id, status="failed", artifact_url=artifact_url,
            report_path="REPORT.md", sources_hash=sources_hash,
        )
        return GenerationResult(
            run_id=run_id, status="failed", sources_hash=sources_hash,
            package_dir=package_dir, zip_path=None, pdf_path=None,
            report_path=report_path,
            issues=tuple(item for item, _ in issues),
            error=compile_error,
        )

    _write_package_zip(zip_path, package_dir)
    connection.finish_generation_run(
        conn, run_id, status="completed", artifact_url=artifact_url,
        report_path="REPORT.md", sources_hash=sources_hash,
    )
    return GenerationResult(
        run_id=run_id, status="completed", sources_hash=sources_hash,
        package_dir=package_dir, zip_path=zip_path, pdf_path=pdf_path,
        report_path=report_path,
        issues=tuple(item for item, _ in issues),
        error=None,
    )


def _write_report(
    directory: Path,
    issues: Sequence[tuple[ReportItem, Optional[int]]],
    setup,
    sources_hash: Optional[str],
    accepted_count: int,
    participant_order: Optional[Sequence[str]] = None,
) -> Path:
    """Write REPORT.md (grouped by participant; setup-data section last).

    The report may carry the timestamp and hash (research R11/R12 — the
    sources stay pure); it belongs to this run (FR-017). ``participant_order``
    is the book's entry order, so the report is deterministic and diffable.
    """
    items = [item for item, _ in issues]
    meta = ReportMeta(
        edition_label=str(setup.data.get("edition_label") or ""),
        sources_hash=sources_hash,
        generated_at=_now_iso(),
        accepted_count=accepted_count,
    )
    text = build_report(items, meta, participant_order=participant_order)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "REPORT.md"
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def _mirror_issues(conn, run_id: int, issues: Sequence[tuple[ReportItem, Optional[int]]]) -> None:
    """Exactly one issues row per reported item, tied to this run (FR-017)."""
    for item, profile_id in issues:
        connection.record_issue(
            conn,
            generation_id=run_id,
            category=item.category,
            detail=f"{item.field}: {item.detail}",
            participant_name=item.participant,
            profile_id=profile_id,
        )