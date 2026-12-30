# Implementation Plan: Conference Book Generation

**Branch**: `001-book-generation` | **Date**: 2026-12-28 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-book-generation/spec.md`

## Summary

An administrator triggers generation of a conference book at any time (before or
after the submission deadline) and downloads a self-contained package — the
editable LaTeX sources, the images, the exact compile command, the compiled PDF,
and an issues report. Generation reads only accepted participant data from the
project's committed SQLite database, assembles the book deterministically
(same data → byte-identical sources), keeps content separate from a fixed set of
built-in designs, and never fails because of missing or unusable data — every
problem is reported by participant name instead. All processing and delivery run
on GitHub (GitHub Pages UI, GitHub Actions workflow, committed SQLite), per the
constitution.

## Technical Context

**Language/Version**: Python 3.11+ for all generation logic and the GitHub
Actions workflow; static HTML/CSS/JS (no framework) for the admin UI served by
GitHub Pages.

**Primary Dependencies**: GitHub Pages and GitHub Actions (constitution I);
SQLite via the Python standard library `sqlite3`; a full TeX Live installation
(XeLaTeX/LuaLaTeX with `fontspec`) for compilation; Pillow for photo validation,
resizing and metadata stripping (constitution VII).

**Storage**: A versioned SQLite database committed to the repository
(`data/confbook.db`) as the single source of truth (constitution III). Generated
deliverables (package + PDF + report) are produced per run and delivered as a
GitHub Actions artifact; they are build outputs, not the source of truth.

**Testing**: `pytest` for unit and contract tests, plus an end-to-end
integration test that configures a conference, processes invented submissions,
generates the package and compiles it (constitution Development Workflow). All
logic is runnable and testable locally without GitHub.

**Target Platform**: GitHub Pages (current Firefox, Chrome, Safari; mobile and
keyboard-only per WCAG 2.2 AA) for the UI; GitHub Actions Linux runners with a
full TeX Live installation for generation; a reviewer's machine with a standard
full TeX Live installation and no network access for offline recompilation
(FR-005, SC-005).

**Project Type**: Web application (static frontend + GitHub Actions backend) and
a deterministic LaTeX book generator.

**Performance Goals**: Generation for a conference with 100 accepted
participants completes within 30 minutes of triggering (spec Assumptions;
adjustable during tasks).

**Constraints**: The package MUST compile with a single command on a full TeX
Live installation, offline, without shell-escape and without fonts from outside
TeX Live (FR-005). Generation MUST be deterministic — identical sources for
identical input (FR-006, SC-004). Participant text MUST be escaped as literal
content and MUST NOT be able to execute typesetting commands (FR-014,
constitution VII). Names in any writing system MUST render correctly (FR-013,
SC-006). Content MUST be separate from design and hand-editable (FR-007).
Licensed GPL v3+; interface in English with text separated from code.

**Scale/Scope**: One active conference per instance (spec Assumptions); roughly
100 accepted participants; a small fixed set of built-in designs; one generation
run at a time (serialized, constitution III).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Evaluated against all eight principles of `.specify/memory/constitution.md`
(v1.0.0):

| # | Principle | How this plan complies | Status |
|---|-----------|------------------------|--------|
| I | Everything Lives on GitHub | UI is static pages on GitHub Pages; all generation runs in a GitHub Actions workflow; storage is a committed SQLite file; no server or external service; the package is delivered as an Actions artifact; the README lets anyone copy-and-run. | PASS |
| II | Data Always Comes In Through Forms | This feature adds no new data entry; it consumes only accepted data that entered through the existing form→issue→acceptance flow. No hand-edited data files contribute (FR-018). | PASS |
| III | SQLite Is the Single Source of Truth | Generation reads accepted participant data only from the committed, versioned SQLite database; the workflow that writes runs serialized (one generation at a time); schema is versioned with tested migrations. | PASS |
| IV | GitHub Identity and Permissions | Triggering generation and downloading the package are restricted to repository write-access administrators (FR-002); the check happens in the Actions workflow, not only in the page. | PASS |
| V | Reusable Data | A Participant entry combines the person's durable profile with their accepted answers for this conference; the profile is stored separately and shared across conferences; changing a profile does not alter past participations. | PASS |
| VI | Public Means Public | The book and its data are public; this feature introduces no new private data and adds no new collection. Nationality and photo remain optional. | PASS |
| VII | All Input Is Hostile | Participant text is escaped as literal content and cannot execute LaTeX commands (FR-014); SQL is parameterised; photos are checked, resized and stripped of metadata; the workflow re-validates everything and runs with minimal permissions; issue text is never inserted into a shell command. | PASS |
| VIII | LaTeX That Compiles First Time | The run produces a self-contained package (sources, images, compile command, PDF) plus an issues report; the book compiles with a single command on full TeX Live, offline, no shell-escape, no outside fonts; sources are deterministic and hand-editable with content separate from design; names in any script render; missing/faulty data never blocks generation and is listed in the report. | PASS |

**Gate result**: PASS — no violations. The Complexity Tracking table below is
therefore intentionally empty.

**Post-design re-check (after Phase 1)**: PASS — the design artifacts
(research.md, data-model.md, contracts/, quickstart.md) introduce no new
violations. All eight principles remain satisfied: generation stays GitHub-only
(Pages + Actions + committed SQLite), consumes accepted form data only, keeps
content and design separate, escapes all hostile input, and delivers a
self-contained, deterministic, first-time-compiling package with an issues report.

## Project Structure

### Documentation (this feature)

```text
specs/001-book-generation/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md        # Phase 1 output (/speckit-plan command)
├── quickstart.md        # Phase 1 output (/speckit-plan command)
├── contracts/           # Phase 1 output (/speckit-plan command)
└── tasks.md             # Phase 2 output (/speckit-tasks command - NOT created by /speckit-plan)
```

### Source Code (repository root)

```text
confbook/
├── site/                          # Static admin UI served by GitHub Pages
│   ├── index.html                 # Entry point; links to generation
│   ├── generate.html              # Admin: trigger generation, follow the run, download
│   └── assets/                    # CSS and minimal JS; no third-party resources, no secrets
├── src/
│   └── confbook/
│       ├── __init__.py
│       ├── cli.py                 # Local entry point: generate without GitHub (constitution workflow)
│       ├── config.py              # Load the active conference setup from the database
│       ├── db/
│       │   ├── connection.py      # SQLite access; parameterised SQL only
│       │   ├── schema.sql         # Versioned schema
│       │   └── migrations/        # One tested migration per schema version
│       ├── book/
│       │   ├── generator.py       # Orchestrate one generation run (the snapshot)
│       │   ├── content.py         # Assemble cover, intro, entries, charts and lists
│       │   ├── sorting.py         # Deterministic surname ordering with tie-breaks
│       │   ├── escaping.py        # Escape participant text as literal LaTeX
│       │   ├── images.py          # Photo validation, resizing, metadata stripping
│       │   ├── compile.py         # Invoke the single TeX Live compile command
│       │   └── report.py          # Build the per-run issues report
│       ├── designs/               # Fixed set of built-in designs (LaTeX templates)
│       │   ├── classic/           # design.tex preamble + layout, content-free
│       │   └── modern/
│       └── workflow/
│           └── generate.py        # Actions entry: read DB, generate, compile, upload artifact
├── data/
│   └── confbook.db                # SQLite single source of truth (committed, versioned)
├── tests/
│   ├── unit/                      # escaping, sorting, report, images
│   ├── contract/                  # DB schema, package layout, compile contract
│   └── integration/               # end-to-end: setup → submissions → generate → compile
├── .github/
│   └── workflows/
│       └── generate-book.yml      # Admin-triggered, serialized, uploads the package artifact
└── README.md                      # Copy-and-run setup instructions (constitution I)
```

**Structure Decision**: Single-project web application. One Python package under
`src/confbook/` holds all generation logic so it is runnable and testable locally
without GitHub (constitution Development Workflow); the static admin UI lives in
`site/`; the committed SQLite database lives in `data/`; the GitHub Actions
workflow lives in `.github/workflows/`. Built-in designs are stored as data
(LaTeX template directories under `src/confbook/designs/`) so content stays
separate from design and a design switch never touches content (FR-007, FR-019).
This satisfies the constitution's GitHub-only constraint while keeping the
generator a plain, locally testable program.

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

No constitution violations were found in the gate check above; this table is
intentionally empty.