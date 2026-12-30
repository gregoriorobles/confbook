---
description: "Task list for feature implementation: Conference Book Generation (001-book-generation)"
---

# Tasks: Conference Book Generation

**Input**: Design documents from `specs/001-book-generation/` (spec.md, plan.md, research.md, data-model.md, contracts/, quickstart.md)

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/

**Branch**: `001-book-generation` | **Date**: 2026-12-28

**Tests**: Included. The constitution's Development Workflow requires them ("Every business rule MUST have an automated test that includes an edge case"; "An end-to-end test MUST configure a conference, process submissions from invented participants, generate the zip and compile it"), and plan.md Technical Context / research R14 specify pytest with unit, contract and integration layers. All tests use invented data only (constitution VI).

**Organization**: Tasks are grouped by user story so each story can be implemented, tested and delivered as an independent increment: US1 Generate and download the conference book (P1, MVP), US2 Generation with imperfect data never fails (P2), US3 Regenerate after late corrections (P2), US4 Change the look without touching the content (P3).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (disjoint files from other concurrent [P] tasks in the same phase; same-phase test tasks are written and failing before implementation where noted)
- **[Story]**: US1–US4 map to the user stories in spec.md; Setup, Foundational and Polish tasks carry no story label
- Every description names exact file paths; constraints from data-model.md are quoted verbatim in the task that owns them so nothing is left to implementation-time discretion

## Path Conventions

Single-project layout per plan.md "Source Code": Python package under `src/confbook/`, static admin UI under `site/`, committed SQLite database under `data/`, tests under `tests/{unit,contract,integration}/`, GitHub Actions workflow under `.github/workflows/`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and basic structure

- [x] T001 Create the repository skeleton exactly per plan.md "Source Code": `site/`, `site/assets/`, `src/confbook/`, `src/confbook/db/`, `src/confbook/db/migrations/`, `src/confbook/book/`, `src/confbook/designs/`, `src/confbook/workflow/`, `data/`, `tests/unit/`, `tests/contract/`, `tests/integration/`, `.github/workflows/`; add `.gitignore` covering `dist/`, `build/`, `__pycache__/`, `*.pyc`
- [x] T002 [P] Create `pyproject.toml` at repository root: `requires-python = ">=3.11"` (research R1), runtime dependency Pillow (research R9), dev dependency pytest (research R14), `[project.scripts]` console script `confbook = "confbook.cli:main"`, pytest config with `testpaths = ["tests"]` and `pythonpath = ["src"]`
- [x] T003 [P] Create `LICENSE` with the full GNU GPL v3 text (constitution Additional Constraints: "The project MUST be licensed under the GNU GPL version 3 or later")
- [x] T004 [P] Create `README.md` skeleton: project summary, copy-and-run setup instructions (constitution I: "Anyone MUST be able to set up their own instance by copying the repository and following the README"), section stubs for generation usage, the design set and the issues report (filled by later phases)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before ANY user story can be implemented

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [x] T005 Create `src/confbook/db/schema.sql` — the versioned v1 schema with all six tables from data-model.md. Quote these constraints verbatim in the DDL comments and enforce them:
  - Conference: `title` text required; `start_date`/`end_date` text ISO date "required for the cover"; "At most one Conference is active; activating one deactivates any other"; `design_slug` "MUST reference a built-in Design that exists"; `chart_settings` and `field_definitions` text JSON (research R6); `is_active` integer 0/1
  - Profile: "`primary_surname` and `primary_given_name` are required (they drive sorting)"; "`email`, if present, MUST match a basic email pattern"; `photo_path` "if present, MUST point to a validated image (see R9): real image, supported format, resized, metadata stripped"; "Editing a Profile updates future participations only; it never rewrites past accepted entries' stored answers"
  - participant_entry: "MUST reference an existing Profile and the active Conference"; `answers` text JSON "validated against the conference `field_definitions`"; `acceptance_status` text enum `submitted` | `validated` | `accepted` | `rejected`; `id` is the "stable tie-break for deterministic sorting"; uniqueness "one entry per (conference, profile)"; `accepted_by` text "GitHub login of the accepting admin"; `submission_issue` text "issue number/URL this entry came from (audit trail, constitution IV)"
  - design: `slug` text PK (e.g. `classic`, `modern`), `name` text display name, `template_path` text "directory under `src/confbook/designs/`"; "A Design's templates MUST be content-free (no participant data)"
  - generation_run: `status` text enum `queued` | `running` | `completed` | `failed`; `triggered_by` text "GitHub login; MUST have repo write access (FR-002, constitution IV)"; `sources_hash` "hash of generated sources; supports the determinism check (FR-006)"; `design_slug_snapshot`, `artifact_url`, `report_path`, `started_at`/`finished_at`
  - issues: `generation_id` integer FK required; `participant_name` text; `profile_id` integer FK nullable "(e.g. a setup-data problem)"; `category` text enum `missing_photo` | `malformed_answer` | `unrenderable_character` | `missing_field` | `other`; "Every unusable name/field produces exactly one issue row; none is silently dropped (FR-017)"; "Issues never block generation (FR-016)"
- [x] T006 Implement the migration framework and the v1 migration: numbered migration files in `src/confbook/db/migrations/` (e.g. `001_initial.sql` derived from schema.sql), plus an apply-pending-migrations function in `src/confbook/db/connection.py` (constitution III: "The schema MUST be versioned, and every schema change MUST ship with a tested migration"); apply the migrations to create the empty database at `data/confbook.db` and commit the file (constitution III: the source of truth "MUST be a SQLite database, a public file versioned in the repository")
- [x] T007 Contract test for schema and migrations in `tests/contract/test_schema.py`: migrations apply cleanly to an empty database; all six tables with the columns, enums, foreign keys and uniqueness from T005 exist; re-applying migrations is idempotent (constitution III: "Processing the same issue twice MUST produce the same result"); schema version is tracked and queryable
- [x] T008 [P] Implement `src/confbook/db/connection.py`: open `data/confbook.db` read-only for generation; parameterised SQL only (constitution VII: "SQL MUST be parameterised"; research R3); queries for (a) the active Conference (`is_active = 1`), (b) its Design via `design_slug`, (c) participant entries with `acceptance_status = 'accepted'` for the conference only — FR-018: "Generation MUST use only accepted data from the project's single source of truth; unconfirmed submissions and hand-edited files MUST NOT contribute to the book" — and (d) reading/writing generation_run rows through the state machine `queued → running → completed | failed`
- [x] T009 [P] Implement `src/confbook/config.py`: load the active conference setup (`title`, `edition_label`, `start_date`, `end_date`, `venue`, `organizers`, `foreword_text`, `intro_text`, `design_slug`, `chart_settings`) via connection.py; validate `design_slug` against the design catalog ("Conference.design_slug MUST reference an existing Design"); return the present setup data plus an explicit list of missing setup fields so incomplete setup is reported, never blocking (spec Assumptions: "if setup data is missing when generation is triggered, the missing items are listed in the issues report and generation proceeds with what exists")
- [x] T010 [P] Implement `src/confbook/book/escaping.py` and `tests/unit/test_escaping.py`: the single choke point escaping all participant-supplied text (names, bios, affiliations, answers, nationality) as literal LaTeX (research R10; FR-014: "No participant-provided text MUST be able to execute typesetting commands or alter the book's structure; all participant text MUST be handled as literal content"); must NOT filter or strip non-Latin scripts (research R10 rejects allowlist filtering because it "would corrupt legitimate names in CJK/Arabic/Cyrillic (SC-006)"); edge cases to test: every LaTeX special character (`\ { } $ & % # _ ^ ~ \`), attempted `\label`/`\include` injection, CJK/Cyrillic/Greek/Arabic/diacritics preserved byte-for-byte, empty and None inputs
- [x] T011 [P] Implement `src/confbook/book/sorting.py` and `tests/unit/test_sorting.py`: deterministic ordering per data-model.md "Determinism notes" — "primary_surname (case/accent-folded), then primary_given_name, then Participant entry.id as a stable tie-break"; a name without a distinct surname sorts by its full recorded form (spec Assumptions); test surname ties, mixed scripts, accent folding, empty fields
- [x] T012 [P] Implement `src/confbook/book/report.py` and `tests/unit/test_report.py`: the REPORT.md builder in the format of contracts/generated-package.md "Issues report format" — plain Markdown grouped by participant name, one section per participant with at least one issue, a final setup-data section for non-participant problems, each item listing field/item, category and a short explanation; unit tests including an empty report (no issues) and multiple participants

---

## Phase 3: User Story 1 - Generate and download the conference book (Priority: P1) 🎯 MVP

**Goal**: An administrator triggers generation at any time and downloads a self-contained package — editable LaTeX sources, images, the exact compile command, the compiled PDF — plus an issues report; the book shows the cover, introductory text, entries sorted by surname with photo/name/affiliation/position/bio/links/flag, and the chosen charts and lists.

**Independent Test** (spec): Configure a conference and have a few invented participants' submissions accepted through the normal submission flow, then trigger generation and verify the downloaded package contains the sources, images, compile command and PDF, and that the PDF shows the cover, the introductory text, all entries in surname order, and the chosen charts and lists.

### Tests for User Story 1 (written and failing before implementation)

- [X] T013 [P] [US1] Contract test for the package layout in `tests/contract/test_package_layout.py`, asserting contracts/generated-package.md: zip named `confbook-<edition_label>.zip` containing `sources/main.tex`, `sources/design.tex`, `sources/content/{cover,foreword,intro,entries,lists}.tex`, `sources/images/`, `COMPILE.txt` recording verbatim the single command `xelatex -no-shell-escape -interaction=nonstopmode -output-directory=../build main.tex` (run twice so cross-references and the table of contents resolve), `confbook.pdf` and `REPORT.md`; all paths relative, no absolute-path or network dependencies
- [X] T014 [P] [US1] Compile contract test in `tests/contract/test_compile.py`: a generated package compiles with the recorded single command on a full TeX Live installation, offline, without shell-escape and without fonts from outside TeX Live (FR-005; SC-005: "A reviewer with a standard full LaTeX installation and no network access reproduces the book PDF by running the included compile command as documented in COMPILE.txt, with no errors"); requires local TeX Live per quickstart prerequisites
- [X] T015 [P] [US1] End-to-end integration test in `tests/integration/test_end_to_end.py`: seed a temporary database with an invented conference setup and invented participants whose entries are `acceptance_status = accepted`, plus invented entries with `acceptance_status = submitted` and `rejected` (standing in for the existing submission/acceptance flow, which is a dependency outside this feature's scope); run generation via the CLI; assert SC-001 (package + PDF + report from the single generation action), cover with title/place/dates/images (FR-008), foreword and intro before the entries (FR-009), exactly one entry per accepted participant in surname order (FR-010), that `submitted`/`rejected` entries never appear in the book (FR-018, US1-AS4), charts and lists per `chart_settings` (FR-012), and correct rendering of invented participants spanning Latin with diacritics, Cyrillic, Greek, Arabic and CJK (SC-006, FR-013)

### Implementation for User Story 1

- [X] T016 [P] [US1] Implement `src/confbook/book/flags.py` and the bundled flag image assets under `src/confbook/book/flag_assets/`: nationality recognition against a fixed built-in country list and lookup of the matching flag image (PNG) by relative path for LaTeX inclusion; an unrecognised nationality yields no flag (US2 adds the report item); an empty/missing nationality yields no flag and nothing is reported (US1-AS3 — distinct from unrecognised, which US2 reports); unit tests in `tests/unit/test_flags.py` with invented country codes, including unrecognised and empty ones
- [X] T017 [P] [US1] Implement `src/confbook/book/images.py` and `tests/unit/test_images.py`: the Pillow pipeline per research R9 — validate every photo (real image, supported format, size limits), resize to the design's required dimensions, strip all metadata (exif/toolinfo) before inclusion (constitution VII: "Photos MUST be checked, resized and stripped of metadata"); processed photos written to `sources/images/<profile_id>.<ext>` referenced by relative path (generated-package.md); on missing/corrupt/unsupported input return a problem descriptor instead of raising, so generation never fails on bad data (FR-016)
- [X] T018 [P] [US1] Create the `classic` built-in design: `src/confbook/designs/classic/design.tex` — content-free preamble + layout (FR-007; data-model: "A Design's templates MUST be content-free (no participant data) so content and design stay separate"); XeLaTeX + `fontspec` with a Unicode-capable main font and script handling for Latin, Cyrillic, Greek, Arabic and CJK using TeX Live fonts only (research R4; FR-013); register the design in the design catalog table (slug `classic`, template_path `src/confbook/designs/classic/`); plus the root document skeleton `main.tex` that `\input`s the design and the content files (sources/main.tex per generated-package.md)
- [X] T019 [US1] Implement `src/confbook/book/content.py`: assemble the five content files into the selected design (generated-package.md layout): `cover.tex` (title, dates, venue, organizers, and the cover images provided during setup — FR-008; cover images go through the images.py validation/resizing/metadata-stripping pipeline, and missing/unusable cover images are reported as setup-data issues, never blocking), `foreword.tex` (optional), `intro.tex` (FR-009), `entries.tex` (exactly one entry per accepted participant ordered by sorting.py, showing photo, name, affiliation, position, biography and links when available and the flag when nationality was given and recognised — FR-010, FR-011), `lists.tex` (summary charts and lists per the conference `chart_settings` — FR-012); every participant string passes through escaping.py (FR-014); emit a stable per-entry marker/comment in entries.tex so compile-log problems can be attributed to a participant (supports US2 overflow detection)
- [X] T020 [P] [US1] Implement `src/confbook/book/compile.py`: run the exact single command recorded in COMPILE.txt (`xelatex -no-shell-escape -interaction=nonstopmode -output-directory=../build main.tex`, run twice per generated-package.md) from the package's `sources/` directory; capture the compiler log for later issue detection; a compile failure is an internal run error (`status = failed`) — missing participant data must never cause it (FR-016)
- [X] T021 [US1] Implement `src/confbook/book/generator.py` — the single generation engine shared by CLI and workflow (contracts/cli.md: "the CLI and the workflow are two entry points over the same logic"): orchestrate generation-workflow.md steps 2–9 — read active conference + design via config.py/connection.py, accepted entries only (FR-018), deterministic sort (T011), content assembly (T019), photo processing (T017), flags (T016), emit deterministic sources (research R11: "no timestamps, no random values, no iteration-order dependence"; sorted keys in any JSON/map output), compute `sources_hash`, compile (T020), package the zip per generated-package.md, build REPORT.md (T012), write the generation_run row (`status`, `artifact_url`, `report_path`, `sources_hash`); never fails on missing/unusable participant data — every problem becomes a report item (FR-016); the run reaches `completed` even with issues and `failed` only on internal error
- [X] T022 [US1] Implement `src/confbook/cli.py` per contracts/cli.md with subcommands `generate`, `migrate` and `seed-fixtures`: `generate` with options `--db PATH` (default `data/confbook.db`), `--conference ID` (default: the single active conference), `--design SLUG` (override), `--out DIR` (default `dist/`), `--no-compile`, `--report-only`; exit codes `0` (success, including runs that produced issues) and `1` (internal error: database unreadable, compiler crash, bad arguments); `generate` prints/records `sources_hash`; `migrate` applies pending DB migrations to the target `--db` (idempotent, constitution III); `seed-fixtures` loads invented conference/profiles/accepted entries (including deliberate edge cases) into the target `--db` for local validation (invented data only, constitution VI; per constitution III it targets a dev/test DB, not the committed source-of-truth)
- [X] T023 [US1] Implement `src/confbook/workflow/generate.py` — the Actions entry point performing generation-workflow.md step 1 (verify the trigger author has repo write access; "The permission check is enforced in the Actions workflow, not only in the page (constitution IV)" — a non-admin trigger is rejected and no run is recorded) and step 10 (upload the zip as an Actions artifact; record `artifact_url`); delegates steps 2–9 to generator.py; unit tests in `tests/unit/test_workflow_generate.py`: a non-admin (read-only) trigger is rejected and no generation_run row is recorded, an admin (repo-write-access) trigger proceeds, and an internal error sets `status = failed` with a reason recorded/surfaced (FR-002, FR-003 failure half, constitution IV edge cases)
- [X] T024 [US1] Create `.github/workflows/generate-book.yml`: `workflow_dispatch` trigger (generation-workflow.md "Trigger"); a `concurrency` group serialising runs — only one generation at a time (research R13; constitution III: "writes MUST be serialized so exactly one run proceeds at a time"); minimal `GITHUB_TOKEN` permissions (constitution VII: "Workflows MUST run with minimal permissions"); issue/trigger text never interpolated into shell commands or workflow expressions (constitution VII); install full TeX Live; run `src/confbook/workflow/generate.py`; upload the `confbook-<edition_label>.zip` artifact; on internal failure surface the reason in the run log (FR-003)
- [X] T025 [P] [US1] Create the static admin UI: `site/index.html` (entry point linking to generation) and `site/generate.html` — triggers the workflow via `workflow_dispatch`/GitHub API from the browser with no secrets and no generation logic ("The page contains no secrets and no generation logic — it only triggers and links to the run", generation-workflow.md) and links to the run and its artifact, informing the administrator of the outcome: where to obtain package + report when completed, the reason when failed (FR-003); a test asserts `generate.html` exposes the run link and the package/report download for a completed run (FR-003 completion half); `site/assets/` with CSS/JS — no third-party resources, no tokens (constitution I); semantic HTML meeting WCAG 2.2 AA including mobile and keyboard-only (constitution Additional Constraints); interface text in English, kept separate from code
- [X] T026 [US1] Update `README.md`: generation usage — local CLI invocation + options (contracts/cli.md), GitHub trigger + download flow (contracts/generation-workflow.md), package contents + compile command (contracts/generated-package.md), issues-report pointer; keep the copy-and-run instructions exact (constitution I)

**Checkpoint**: At this point, User Story 1 is fully functional and testable independently — the MVP.

---

## Phase 4: User Story 2 - Generation with imperfect data never fails (Priority: P2)

**Goal**: Generation completes in full even when participants have missing photos, unusable images, unrecognised nationalities or text that does not fit; a REPORT.md accompanies every book, naming the participant concerned for every problem found.

**Independent Test** (spec): Set up a conference with four invented participants — one without a photo, one with a corrupt or unsupported image, one with an unrecognised country, one with a biography too long for the layout — generate, and verify the book is produced and the report names exactly those four problems with the participants' names.

### Tests for User Story 2

- [X] T027 [P] [US2] Never-fail integration test in `tests/integration/test_never_fail.py` implementing the US2 independent test: seed four invented participants (no photo; corrupt/unsupported image; unrecognised country; biography too long for the layout), generate, and assert the book is produced and compiles and that REPORT.md names exactly those four problems with the participants' names (SC-002, SC-003; US2 acceptance scenarios 1–5, including all four problems present at once)

### Implementation for User Story 2

- [X] T028 [P] [US2] Photo problem paths in `src/confbook/book/images.py`: a missing photo file and a corrupt/unsupported format produce a problem descriptor (never an exception), the entry renders without the photo, and an issue row is recorded with category `missing_photo` naming the participant (data-model issues.category enum; US2 acceptance 1–2; FR-015); extend `tests/unit/test_images.py` with invented valid/corrupt/missing images
- [X] T029 [P] [US2] Unrecognised-nationality path in `src/confbook/book/flags.py`: a nationality the fixed built-in list does not recognise yields no flag and an issue row with category `other` and a detail naming the unrecognised country (US2 acceptance 3; FR-015); extend `tests/unit/test_flags.py`
- [X] T030 [P] [US2] Answer and link validation in a new module `src/confbook/book/validation.py` plus wiring: re-validate every accepted entry's answers against the conference `field_definitions` at generation time (research R6: "validated against the conference field_definitions at acceptance time and re-validated at generation time"; constitution VII: "The workflow MUST validate everything again; client-side validation MUST NOT be relied on"); malformed links appear as given and are additionally listed in REPORT.md as needing attention (spec edge case); issue rows use category `malformed_answer` (FR-015)
- [X] T031 [P] [US2] Compile-log issue detection in `src/confbook/book/compile.py`: parse the compiler log for Overfull \hbox/\vbox warnings and "Missing character" notices; attribute them to participants via the per-entry markers content.py emits in entries.tex; text that did not fit becomes an issue row (category `other`, detail "text did not fit"; spec Assumptions: "the generator detects it, still produces a compiling book, and reports it by participant"); missing glyphs become category `unrenderable_character` (FR-015; US2 acceptance 4; supports SC-006); detection never fails the run on data problems
- [X] T032 [P] [US2] Setup-data and empty-book issues in `src/confbook/config.py` + `src/confbook/book/report.py`: missing intro/foreword/cover images at generation time are listed in the report's setup-data section and generation proceeds with what exists (spec edge case: "Generation triggered while the conference setup is incomplete ... the missing items are listed in the report and generation proceeds with what exists"); zero accepted participants still produces the book (cover, foreword/intro, chosen charts/lists, no entries) and REPORT.md states that no participants have been accepted yet (spec edge case); absent setup fields use category `missing_field`
- [X] T033 [US2] Never-fail wiring and consistency in `src/confbook/book/generator.py`: every detected problem (photos, flags, validation, compile-log, setup) is recorded as exactly one issue row tied to the same generation run as the package (FR-017: "The issues report MUST belong to the same generation run as the package it accompanies, so both describe one consistent snapshot of the data"); every unusable name/field produces exactly one issue row and none is silently dropped (FR-017); extend `tests/integration/test_never_fail.py` with the all-four-problems-at-once run (US2 acceptance 5)

**Checkpoint**: User Stories 1 and 2 both work independently — the book never fails on imperfect data and every problem is reported by name.

---

## Phase 5: User Story 3 - Regenerate after late corrections (Priority: P2)

**Goal**: Regeneration after late corrections is safe and comparable: unchanged data yields byte-identical sources, a single correction yields a book differing in that correction alone, and rapid successive requests are processed one at a time with no run lost.

**Independent Test** (spec): Generate a book and keep the sources; trigger generation again with no data change and compare — the sources are identical. Then have one invented participant's affiliation corrected through the submission flow, regenerate, and verify the new book shows the correction and nothing else changed.

### Tests for User Story 3

- [X] T034 [P] [US3] Determinism integration test in `tests/integration/test_determinism.py`: generate twice against an unchanged temporary database, compare every file under `sources/` byte-for-byte, and assert identical `sources_hash` (SC-004: "Two consecutive generations with unchanged data produce byte-identical source files, so regeneration noise is zero"; FR-006; US3 acceptance 1)
- [X] T035 [P] [US3] Late-correction regeneration test in `tests/integration/test_regeneration.py`: after a first generation, apply one invented participant's affiliation correction through the acceptance path (update that entry's accepted answers + `accepted_at`, standing in for the existing correction flow), regenerate, and assert the new book reflects the correction and its content otherwise matches the previous book (SC-007; US3 acceptance 2; FR-020: "every generation MUST reflect all data accepted at the moment it runs")
- [X] T036 [P] [US3] Serialization test in `tests/integration/test_concurrency.py`: two generation requests issued in quick succession are processed one at a time — each produces a consistent package and report and neither run is lost or mixed with the other (US3 acceptance 3; spec edge case: "Two generation requests in quick succession: they are processed one at a time ... no run is lost"); assert `.github/workflows/generate-book.yml` declares a concurrency group and that generation_run state allows only one run in `running` at a time

### Implementation for User Story 3

- [X] T037 [P] [US3] Determinism audit and hardening in `src/confbook/book/generator.py` + `content.py`: verify and enforce research R11 — no timestamps, no random values, no iteration-order dependence enter any file under `sources/`; any timestamps live only in the generation_run record and REPORT.md (data-model: "Any timestamps (e.g. started_at) live in the run record and the report, never in the book sources"); sort keys in all JSON/map serialization; stable iteration orders throughout
- [X] T038 [P] [US3] Run visibility in `src/confbook/book/report.py`: include `sources_hash` and the run timestamp in the REPORT.md header (allowed there per research R11 — the report may carry timestamps; the sources must stay pure) so the administrator can tell at a glance whether a regeneration moved anything (US3 goal); keep REPORT.md stable and diffable (research R12)

**Checkpoint**: All four user stories' engines are in place; regeneration is deterministic, comparable and serialized.

---

## Phase 6: User Story 4 - Change the look without touching the content (Priority: P3)

**Goal**: The administrator switches among the fixed set of built-in designs and regenerates; all content — entries, introductory text, cover information, charts and lists — is unchanged while the appearance follows the new design; the generated sources remain hand-editable with content separate from design.

**Independent Test** (spec): Generate a book with one design, switch to another built-in design, regenerate, and compare: all content is identical between the two books while the appearance reflects the new design; a reviewer can open the sources and edit content without breaking the compilation.

### Tests for User Story 4

- [X] T039 [P] [US4] Design-switch integration test in `tests/integration/test_design_switch.py`: generate with design `classic`; then switch the conference's `design_slug` to `modern` (updating the record as the conference setup form would — the switch UI belongs to the setup capability, outside this feature's scope) and regenerate; assert all content is identical between the two books — entries, intro, cover information, charts/lists (SC-008; FR-019; US4 acceptance 1) — while `sources/design.tex` differs (appearance follows the new design)
- [X] T040 [P] [US4] Design-separation contract test in `tests/contract/test_design_separation.py`: design templates are content-free — assert no participant data appears in `design.tex` or anywhere under the selected design's template directory (FR-007; data-model: "A Design's templates MUST be content-free (no participant data)"); all participant data lives under `sources/content/`; a reviewer can hand-edit any file under `sources/` and recompile with the recorded command (generated-package.md "Hand-editability"; US4 acceptance 2)

### Implementation for User Story 4

- [X] T041 [P] [US4] Add the second built-in design: `src/confbook/designs/modern/design.tex` — content-free, TeX Live fonts only, visually distinct appearance; register slug `modern` in the design catalog; the fixed set now ships two designs (FR-019: "The system MUST offer a fixed set of built-in designs"; spec Assumptions: "the set may grow in later iterations")
- [X] T042 [US4] Design-independence audit in `src/confbook/book/content.py`: verify content assembly emits byte-identical `content/` files regardless of the selected design (`sources/design.tex` may differ, but `content/` must be design-invariant); move any design-specific values (e.g. image dimensions) into design parameters/placeholders consumed by the design template, keeping content.py design-agnostic (FR-019; SC-008)
- [X] T043 [US4] Invalid-design handling in `src/confbook/config.py`: a conference whose `design_slug` does not reference an existing Design is a setup-data problem listed in REPORT.md's setup-data section (category `missing_field` or `other`), never a crash and never a silent fallback (data-model: "Conference.design_slug MUST reference an existing Design"); add tests in `tests/unit/test_config.py`

**Checkpoint**: All user stories independently functional — the book can be restyled without re-collecting or re-entering any data.

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Improvements that affect multiple user stories

- [X] T044 [P] Accessibility pass over `site/`: verify semantic HTML, keyboard-only operation, mobile layout and contrast against WCAG 2.2 AA (constitution Additional Constraints: "Forms MUST be usable on a mobile phone and with the keyboard alone, meeting WCAG 2.2 AA"); fix findings in `site/index.html`, `site/generate.html`, `site/assets/`
- [X] T045 [P] Performance check for the 100-participant target: seed a temporary database with 100 invented accepted participants (invented data only — constitution VI), measure generation + compile wall time, and assert ≤ 30 minutes (spec Assumptions: "generation for a conference with 100 accepted participants completes within 30 minutes of triggering"; plan Performance Goals); add as a marked slow test under `tests/integration/`
- [X] T046 [P] Documentation sync: `README.md` and `specs/001-book-generation/` artifacts — document the shipped design set (`classic`, `modern`), the REPORT.md categories and format, the compile command and offline recompilation steps, and the CLI options; keep the copy-and-run instructions exact (constitution I)
- [X] T047 Constitution compliance review: verify every touched requirement against all eight principles of `.specify/memory/constitution.md` v1.0.0 (constitution Governance: "Compliance review happens at every plan and review: reviewers MUST verify each touched requirement against the principles above"); record findings; fix or justify any deviation
- [X] T048 Run quickstart validation: execute all validation scenarios (V1–V9) in `specs/001-book-generation/quickstart.md` end-to-end, including the offline single-command recompilation (FR-005, SC-005) and the determinism check (SC-004); record results

---

## Dependencies & Execution Order

### Dependency graph

```text
Phase 1 (Setup: T001–T004)
   │
   ▼
Phase 2 (Foundational: T005–T012)   ← BLOCKS all user stories
   │
   ├──────────────┬──────────────┬──────────────┐
   ▼              ▼              ▼              ▼
Phase 3 (US1)   Phase 4 (US2)  Phase 5 (US3)  Phase 6 (US4)
   │  P1 MVP      │  P2           │  P2          │  P3
   └──────────────┴───────┬───────┴──────────────┘
                          ▼
Phase 7 (Polish: T044–T048)
```

US2, US3 and US4 extend the generation engine built in US1 (they wire detection, determinism and design switching into `generator.py`), so each depends on US1 completion; they are independent of each other and can proceed in parallel once US1 is done.

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies - can start immediately
- **Foundational (Phase 2)**: Depends on Setup completion - BLOCKS all user stories
- **User Stories (Phases 3–6)**: All depend on Foundational phase completion; US2/US3/US4 additionally depend on US1 (they extend its engine)
- **Polish (Phase 7)**: Depends on all desired user stories being complete

### User Story Dependencies

- **User Story 1 (P1)**: Can start after Foundational (Phase 2) - No dependencies on other stories
- **User Story 2 (P2)**: Can start after US1 - independently testable (the four-problem run)
- **User Story 3 (P2)**: Can start after US1 - independently testable (determinism + late-correction runs)
- **User Story 4 (P3)**: Can start after US1 - independently testable (design-switch comparison)

### Within Each User Story

- Tests MUST be written and FAIL before implementation (T013–T015, T027, T034–T036, T039–T040)
- Independent modules (flags, images, validation, escaping, sorting, report) before the engine (generator.py)
- Engine before entry points (cli.py, workflow/generate.py, generate-book.yml, site/)
- Core implementation before integration

### Parallel Opportunities

- Setup: T002–T004 can run in parallel after T001
- Foundational: T008/T009 in parallel after T007; T010–T012 are pure-function modules with no prerequisites and can run at any point in the phase
- US1: tests T013–T015 in parallel; modules T016–T018 and T020, T025 in parallel (disjoint files); T019, T021–T024, T026 sequential within their dependency chains
- US2: test T027 plus modules T028–T032 in parallel (disjoint files); T033 wiring last
- US3: tests T034–T036 in parallel; T037/T038 in parallel (disjoint files) after the tests exist
- US4: tests T039–T040 in parallel; T041–T043 in parallel (disjoint files) after the tests exist
- Polish: T044–T046 in parallel; T047–T048 last

---

## Parallel Execution Examples

### User Story 1

```bash
# Write the failing tests first (all disjoint files):
Task: "Contract test for the package layout in tests/contract/test_package_layout.py"   # T013
Task: "Compile contract test in tests/contract/test_compile.py"                          # T014
Task: "End-to-end integration test in tests/integration/test_end_to_end.py"              # T015

# Then the independent modules (disjoint files):
Task: "Implement flags.py + flag assets in src/confbook/book/"                           # T016
Task: "Implement images.py in src/confbook/book/"                                        # T017
Task: "Create designs/classic/design.tex in src/confbook/designs/classic/"               # T018
Task: "Implement compile.py in src/confbook/book/"                                       # T020
Task: "Create the static admin UI in site/"                                              # T025
```

### User Story 2

```bash
Task: "Never-fail integration test in tests/integration/test_never_fail.py"              # T027
Task: "Photo problem paths in src/confbook/book/images.py"                               # T028
Task: "Unrecognised-nationality path in src/confbook/book/flags.py"                      # T029
Task: "Answer/link validation in src/confbook/book/validation.py"                        # T030
Task: "Compile-log issue detection in src/confbook/book/compile.py"                      # T031
Task: "Setup-data/empty-book issues in config.py + report.py"                            # T032
```

### User Story 3

```bash
Task: "Determinism test in tests/integration/test_determinism.py"                        # T034
Task: "Late-correction test in tests/integration/test_regeneration.py"                   # T035
Task: "Serialization test in tests/integration/test_concurrency.py"                      # T036
```

### User Story 4

```bash
Task: "Design-switch test in tests/integration/test_design_switch.py"                    # T039
Task: "Design-separation contract test in tests/contract/test_design_separation.py"      # T040
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup (T001–T004)
2. Complete Phase 2: Foundational (T005–T012) — CRITICAL, blocks all stories
3. Complete Phase 3: User Story 1 (T013–T026)
4. **STOP and VALIDATE**: run the US1 independent test and T013–T015
5. Deploy/demo if ready — a usable book generator with the full package

### Incremental Delivery

1. Setup + Foundational → foundation ready
2. Add US1 → test independently → demo (MVP!)
3. Add US2 → test independently → demo (never-fail + report)
4. Add US3 → test independently → demo (deterministic regeneration)
5. Add US4 → test independently → demo (design switching)
6. Each story adds value without breaking previous stories

### Parallel Team Strategy

With multiple developers:

1. Team completes Setup + Foundational together
2. Once Foundational is done, Developer A builds US1 (the engine everything extends)
3. Once US1 is done: Developer B takes US2, Developer C takes US3, Developer D takes US4 (all parallel)
4. Stories complete and integrate independently; Polish closes out

---

## Notes

- [P] tasks = disjoint files from other concurrent [P] tasks in the same phase; same-phase test tasks are written and failing before implementation where noted
- [Story] label maps task to its user story for traceability (US1–US4 from spec.md)
- Each user story is independently completable and testable; stop at any checkpoint to validate
- Commit after each task or logical group
- Tests use invented data only (constitution VI); integration tests stand in for the out-of-scope submission/acceptance flow by seeding accepted entries directly
- The submission/acceptance flow and the conference-setup UI are dependencies outside this feature's scope (spec Assumptions); this feature consumes their accepted output

### Traceability (completeness check)

- US1: FR-001…FR-014, FR-015 (report produced every run), FR-016, FR-017, FR-018, FR-020; SC-001, SC-005, SC-006; edge cases: non-Latin scripts (T010/T015/T018), command-like text (T010), surname ties (T011)
- US2: FR-015, FR-016, FR-017; SC-002, SC-003; edge cases: no photo (T028), corrupt image (T028), unrecognised country (T029), text overflow (T031), malformed links (T030), incomplete setup (T032), zero accepted participants (T032)
- US3: FR-006, FR-020; SC-004, SC-007; edge case: two quick requests (T036)
- US4: FR-007, FR-019; SC-008; hand-editability (T040)
- All eleven spec edge cases are covered by at least one task; every functional requirement FR-001…FR-020 maps to a task in Phases 2–6

---

## Phase 8: Convergence

**Purpose**: Remaining work found by `/speckit-converge` — gaps between the specified intent (spec.md, plan.md, tasks.md, contracts/generation-workflow.md) and the current codebase. Complete via `/speckit-implement`; a follow-up converge run should find fewer or no items.

- [X] T049 Create `site/generate.html` — the admin `workflow_dispatch` trigger page linking to the run and its package + report artifacts and informing the administrator of the outcome — and add the FR-003 completion-half test asserting it exposes the run link + package/report download for a completed run; if the `site/index.html`-only fallback is instead the intended admin UI, record that rationale per T025 + contracts/generation-workflow.md (Trigger: Primary) (FR-003) (missing)
- [X] T050 Populate `site/assets/` with the admin-UI CSS/JS named in T025, or record that `site/index.html`'s self-contained inline-CSS approach (no third-party resources, constitution I) intentionally leaves it empty per T025 + T044 (partial)