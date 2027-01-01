# Implementation Plan: Participant Self-Registration Web Form

**Branch**: `002-participant-web-form` | **Date**: 2027-01-01 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/002-participant-web-form/spec.md`

## Summary

Participants enter their own conference data through a public static web form
(`site/register.html`); a conference administrator configures a conference
through a second static form (`site/configure.html`). Both forms are plain
HTML + vanilla JS served by GitHub Pages — no server, no tokens, no
third-party resources (constitution I).

A filled-in form builds a **pre-filled GitHub issue** (the classic
`/issues/new?title=&body=&labels=` URL — no authentication needed from a
static page). The issue is the reviewable, attributable submission record
(constitution II): the participant **confirms by closing the issue they
authored**. A GitHub Actions workflow triggered by `issues: [closed]` then:
checks the closer is the author, parses the machine-readable payload block
embedded in the issue body, re-validates everything server-side (constitution
VII), fetches and processes an optional photo URL **inside Actions only**,
writes to the committed SQLite database through serialized, idempotent logic,
commits the database + processed photo + a public JSON snapshot, and replies
in the issue with acceptance or every rejection error explained (FR-010).

Schema change: migration `002` adds `profile.github_username` (the form's
identifier, FR-015) and a new `submissions` table tracking each issue's
state (pending/accepted/rejected), consent record, payload hash and result
reply — the audit trail constitution III and IV require.

## Technical Context

**Language/Version**: Python ≥ 3.11 (all processing logic, CLI, tests);
vanilla ES2020+ JavaScript, no build step, no framework (Pages)

**Primary Dependencies**: Pillow (already a dependency; image validation and
photo processing reuse `src/confbook/book/images.py` limits); sqlite3
(stdlib); GitHub Actions (`gh` CLI, `GITHUB_TOKEN`); GitHub Pages (existing
`pages.yml` publishes `site/`)

**Storage**: committed SQLite database `data/confbook.db` (single source of
truth, constitution III); processed photos committed under `data/photos/`;
generated public snapshot `site/data/confbook.json` (committed by the
workflow and the CLI, never hand-edited)

**Testing**: pytest (unit / contract / integration, existing layout); page
contracts verified by static-analysis tests in the existing
`tests/contract/` style; every business rule gets a test with an edge case
(Development Workflow)

**Target Platform**: GitHub Pages (current Firefox, Chrome, Safari; mobile;
keyboard-only) + GitHub-hosted ubuntu runners; all logic runnable locally
without GitHub (Development Workflow)

**Project Type**: static web pages + CLI/workflow library (single project,
extending the existing `src/confbook` package and `site/` folder)

**Performance Goals**: 50 simultaneous confirmed submissions processed
exactly once — none lost, duplicated, or left unprocessed (SC-005); book
generation with 100 accepted participants stays under 30 min (inherited from
feature 001)

**Constraints**: no secrets or third-party resources in pages (constitution
I); issue-body size limit enforced client-side with an explicit "does not
fit" path — never silent truncation (FR-012); photo fetch bounded to
http(s), ≤ 10 MiB, ≤ 30 s, private/reserved IPs blocked, content-validated
before storage (constitution VII, FR-027); writes serialized by an Actions
`concurrency` group and idempotent via the `submissions` table (FR-013)

**Scale/Scope**: dozens to a few hundred submissions per conference; two new
pages, one new workflow, one migration, one new `submissions` Python package,
two new CLI subcommands

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | Gate evaluation |
|---|-----------|-----------------|
| I | Everything Lives on GitHub | **PASS** — forms are static pages in `site/` published by the existing Pages workflow; no server, no third-party resources, no token or secret in any page; the only network fetch (photo URL) happens inside GitHub Actions and its result is committed; instance portability preserved (copy repo + README). |
| II | Data Always Comes In Through Forms | **PASS** — both participant data and conference configuration enter through web forms; every filled form opens a pre-filled issue the participant confirms; every submission gets a reply (accepted or rejected with errors); oversized submissions are announced with an alternative, never truncated; no hand-editing of data files anywhere in the flow. |
| III | SQLite Is the Single Source of Truth | **PASS** — only the `process-submission` workflow (and the same code run locally) writes; writes are serialized by a `concurrency` group so one run proceeds at a time; idempotency via `submissions.UNIQUE(issue_number)` + terminal status + payload hash; schema stays versioned — migration `002_submissions.sql` ships with contract tests. |
| IV | GitHub Identity and Permissions | **PASS** — confirmation is the issue author's own close (closer == author checked at processing); submissions are recorded under the issue author's login; username/author mismatch is rejected (FR-017, SC-009); conference configuration requires `author_association` ∈ {OWNER, MEMBER, COLLABORATOR}; permission enforced in the workflow/Python, where a crafted page cannot bypass it. |
| V | Reusable Data | **PASS** — `profile` stays separate from per-conference answers; a newer submission upserts the profile but never rewrites past `participant_entry` answers; changing field definitions never touches accepted entries (FR-026 — answers are stored per entry and immutable). |
| VI | Public Means Public | **PASS** — prominent public-data warning + unticked-by-default consent checkbox; accepted submissions record the consent date and text; no prohibited categories requested (no private email, phone, documents, health data, allergies); nationality and photo always optional; all test fixtures remain invented data. |
| VII | All Input Is Hostile | **PASS** — all SQL parameterized (existing `connection.py` style); every submission re-validated server-side regardless of client checks; photo fetch: http(s) only, private/reserved IPs blocked, size/time bounded, Pillow-validated before storage; participant text handled as literal content by the existing escaping layer; payload parser is strict and rejects anything malformed. |
| VIII | LaTeX That Compiles First Time | **PASS** — the generation pipeline is untouched; photos are committed as validated JPEGs through the existing `images.py` path, so the book build keeps zero external dependency. |

**Result**: no violations, no NEEDS CLARIFICATION remain (all five
clarifications from the 2027-01-01 session are resolved in the spec and
carried into `research.md`). Complexity Tracking stays empty.

*Post-design re-check (after Phase 1):* the designed contracts
(`contracts/`) introduce no new dependency, no page-side secret, no
non-GitHub service, and keep every write inside a serialized workflow run —
all eight principles still pass. See `research.md` for the decisions that
shape the design.

## Project Structure

### Documentation (this feature)

```text
specs/002-participant-web-form/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md        # Phase 1 output (/speckit-plan command)
├── quickstart.md        # Phase 1 output (/speckit-plan command)
├── contracts/           # Phase 1 output (/speckit-plan command)
│   ├── submission-payload.md
│   ├── cli.md
│   ├── pages.md
│   └── workflow.md
└── tasks.md             # Phase 2 output (/speckit-tasks command - NOT created by /speckit-plan)
```

### Source Code (repository root)

```text
site/                                  # published by the existing pages.yml
├── index.html                         # UPDATED: overview + links to the three pages
├── register.html                      # NEW: participant registration form (US1–US4)
├── configure.html                     # NEW: conference setup form (US5, admin)
├── assets/
│   ├── style.css                      # UPDATED: form styles, warning banner, error states
│   ├── strings.js                     # NEW: every interface text string (FR-021)
│   ├── form-core.js                   # NEW: shared validation, payload builder,
│   │                                  #      issue-URL builder, size-limit check,
│   │                                  #      draft persistence, profile pre-load
│   └── countries.json                 # NEW: recognised nationalities (FR edge case)
└── data/
    └── confbook.json                  # GENERATED snapshot (committed; never hand-edited)

src/confbook/
├── submissions/                       # NEW package — all v2 processing logic
│   ├── __init__.py
│   ├── payload.py                     # issue-body parse + payload validation (strict)
│   ├── validate.py                    # server-side re-validation (profile, answers, consent)
│   ├── photo.py                       # URL fetch + limits + Pillow processing
│   ├── process.py                     # orchestrator: confirm → parse → validate → write → reply
│   └── export.py                      # site/data/confbook.json snapshot builder
├── db/
│   ├── schema.sql                     # UPDATED: + profile.github_username, + submissions
│   └── migrations/
│       ├── 001_initial.sql            # unchanged
│       └── 002_submissions.sql        # NEW: tested migration (constitution III)
├── cli.py                             # UPDATED: + process-submission, + export-site-data
└── seed.py                            # UPDATED: fixtures gain invented github_username values

.github/workflows/
└── process-submission.yml             # NEW: issues[closed] trigger, serialized writes

tests/
├── unit/
│   ├── test_payload.py                # strict parsing, marker fence, malformed cases
│   ├── test_validate_submission.py    # every rejection rule + edge case
│   ├── test_photo_fetch.py            # scheme/IP/size/format rejections (mocked fetch)
│   └── test_export.py                 # snapshot shape
├── contract/
│   ├── test_schema_002.py             # migration applies, constraints hold
│   └── test_submission_cli.py         # CLI signatures, exit codes, reply file
└── integration/
    ├── test_submission_flow.py        # fixture issue → confirmed → accepted → DB + reply
    ├── test_rejection_flows.py        # one flawed submission per error category (SC-002)
    ├── test_idempotency.py            # same issue processed twice → same result (FR-013)
    └── test_concurrent_submissions.py # 50 submissions → exactly-once (SC-005)
```

**Structure Decision**: single-project layout (option 1), extending the
existing `src/confbook` package and `site/` tree — no new top-level
directories. All v2 business logic lives in the new `src/confbook/submissions/`
package so it is importable, CLI-exposed, and testable locally without GitHub
(Development Workflow); the workflow YAML stays a thin shell around
`confbook process-submission` (same pattern as the existing
`workflow/generate.py` + `generate-book.yml` split).

## Complexity Tracking

> No Constitution Check violations — this section is intentionally empty.