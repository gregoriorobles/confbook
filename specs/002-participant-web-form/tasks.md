# Tasks: Participant Self-Registration Web Form

**Input**: Design documents from `/specs/002-participant-web-form/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/, quickstart.md

**Tests**: Test tasks ARE included — the constitution's Development Workflow requires "Every business rule MUST have an automated test that includes an edge case", so tests are explicitly requested by the feature specification.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1–US5 from spec.md)
- Include exact file paths in descriptions

## Path Conventions

Single project (per plan.md): `src/confbook/`, `tests/`, `site/` at repository root; workflows in `.github/workflows/`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and basic structure

- [X] T001 Create the `src/confbook/submissions/` package skeleton with `__init__.py` (module docstring) per the Project Structure in plan.md
- [X] T002 [P] Create `tests/fixtures/` with `issue-accepted.json` — an invented-data issue fixture (constitution VI) in the shape of `contracts/cli.md` § process-submission: issue fields (`number`, `user.login`, `labels`, `body` containing one valid `confbook-submission` fence per `contracts/submission-payload.md`, `state`, `created_at`, `author_association`) plus injected `{"_event": {"actor_login": ..., "action": "closed"}}`; author `fixture-invent-01`
- [X] T003 [P] Create `site/assets/countries.json` — the recognised-nationalities list per research.md R9: ISO 3166-1 short names (~250 entries), sorted, plain JSON array; committed data file fetched same-origin by the pages and read by server-side validation

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before ANY user story can be implemented — the schema, the shared wire format, the processing pipeline, the CLI and the workflow

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T004 Write `src/confbook/db/migrations/002_submissions.sql` and update `src/confbook/db/schema.sql` to match, per data-model.md § Migration 002: (1) `ALTER TABLE profile ADD COLUMN github_username TEXT` + `CREATE UNIQUE INDEX ux_profile_github_username ON profile(github_username)` (nullable — legacy/fixture rows keep NULL, SQLite permits multiple NULLs); (2) `CREATE TABLE submissions (id INTEGER PRIMARY KEY, issue_number INTEGER NOT NULL UNIQUE, kind TEXT NOT NULL CHECK (kind IN ('participant','conference')), author_login TEXT NOT NULL, entered_username TEXT, status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','accepted','rejected')), payload TEXT NOT NULL, payload_hash TEXT NOT NULL, consent_text TEXT, consent_at TEXT, errors TEXT, result_comment TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, processed_at TEXT)`; (3) `CREATE INDEX ix_submissions_status ON submissions(status)`. No destructive changes — feature 001 tables and queries unaffected
- [X] T005 [P] Contract test `tests/contract/test_schema_002.py`: migration applies on top of `001_initial.sql`; re-running `confbook migrate` is a no-op via the `schema_migrations` version table; constraints hold (insert duplicate `issue_number` → IntegrityError; invalid `kind`/`status` → IntegrityError; duplicate non-null `github_username` → IntegrityError)
- [X] T006 Update `src/confbook/seed.py`: fixture profiles gain invented `github_username` values (e.g. `fixture-invent-01`, `fixture-invent-02`); no new flags; fixtures remain invented data (constitution VI); existing seed-dependent v1 tests stay green
- [X] T007 [P] Implement `src/confbook/submissions/payload.py` — strict parser per `contracts/submission-payload.md`: locate the FIRST fenced code block tagged `confbook-submission`; a missing, duplicated, or malformed block raises a named parse error ("the submission block is missing or malformed"); strict JSON parse; unknown top-level keys rejected; `version` must be integer `1`; validate both kinds against the contract's field-rules tables; canonicalization for hashing = re-serialize with sorted keys, compact separators, UTF-8; `payload_hash` = SHA-256 of that canonical form
- [X] T008 [P] Unit tests `tests/unit/test_payload.py`: missing fence; duplicated fence; malformed JSON; unknown top-level key; `version: 2` rejected; valid participant and conference payloads parse; hash deterministic across runs; hash changes when any payload field changes
- [X] T009 Implement the `src/confbook/submissions/process.py` orchestrator per `contracts/cli.md` and `contracts/workflow.md`: load the issue JSON incl. `_event`; label filter (`submission` / `conference-setup`, anything else → exit 0 without a comment); confirmation check — `_event.action == "closed"` AND `_event.actor_login == issue.user.login` AND `state == closed` → confirmed; close by a non-author → status `not_confirmed` + explanatory reply, submission stays `pending` (SC-011); open issue → `not_confirmed`; idempotency — existing `submissions` row with terminal status and identical `payload_hash` → `noop` (no write, no reply; FR-013); dispatch to participant/conference handlers; all DB access parameterized SQL in one transaction (constitution VII); emit the result record JSON and `submission-comment.md` (accepted / rejected with every error named / not-confirmed) per the contract
- [X] T010 Wire the CLI in `src/confbook/cli.py` and implement `src/confbook/submissions/export.py` per `contracts/cli.md`: `process-submission --issue-file PATH (required) --db PATH (required, no default) --photos-dir PATH (default data/photos) --no-fetch --countries PATH (default site/assets/countries.json) --snapshot PATH (default site/data/confbook.json, or --no-snapshot) --report PATH (default stdout)` with exit code `0` for any processed status (`accepted|rejected|not_confirmed|noop`) and `2` for internal error; `export-site-data --db PATH --out PATH (default site/data/confbook.json)`
- [X] T011 [P] Contract tests `tests/contract/test_submission_cli.py`: argparse signatures and required flags; exit codes (0 for all four statuses, 2 on internal error); result record shape `{issue_number, kind, status, errors, comment_file, db_changed, photo}`; `--no-fetch` turns any `photo_url` into the named rejection "photo fetching is disabled in this run" without a network call
- [X] T012 Create `.github/workflows/process-submission.yml` per `contracts/workflow.md`: triggers `issues: types: [closed]` + `workflow_dispatch` (required input `issue_number`); `permissions: contents: write, issues: write`; `concurrency: group: confbook-submissions, cancel-in-progress: false` (serialized writes, constitution III); steps — checkout; resolve issue number + actor (`github.event.issue.number` / `github.event.sender.login` for issues events; input + `github.actor` for dispatch); label filter else exit 0; `gh api repos/{repo}/issues/{number}` → inject `{"_event": {"actor_login": ..., "action": ...}}` → `input-issue.json`; setup-python (version per `pyproject.toml`) + `pip install -e .`; run `confbook process-submission --issue-file input-issue.json --db data/confbook.db --report submission-result.json`; commit `data/confbook.db data/photos site/data/confbook.json` only when changed, message `chore(data): process submission issue #<n> (<status>)`, push with fetch+rebase retry (max 3); `gh issue comment --body-file submission-comment.md` unless status is `noop`; append result to job summary; exit non-zero ONLY on internal error
- [X] T013 [P] Unit tests `tests/unit/test_export.py`: snapshot shape `{generated_at, active_conference: {title, edition_label, field_definitions, design_slug}, profiles: {"<github_username>": {public fields only}}, countries_version}`; no issue numbers, no rejection history, no consent data (constitution VI); two runs byte-identical (deterministic key order); missing active conference → `active_conference: null`

**Checkpoint**: Foundation ready — migration, wire format, pipeline, CLI and workflow exist; user story implementation can now begin in parallel

---

## Phase 3: User Story 1 - A participant registers their own data end to end (Priority: P1) 🎯 MVP

**Goal**: A participant fills the public registration form, gets a pre-filled issue opened, confirms it by closing it, and their data lands in the database as an accepted participation with an acceptance reply — the core journey of feature 002.

**Independent Test** (spec): An invented participant completes the form with complete, correct data, confirms the issue, and the data appears in the database as an accepted participant entry with an acceptance reply in the issue — no other capability needed.

### Tests for User Story 1 ⚠️ Write these FIRST, ensure they FAIL before implementation

- [X] T014 [P] [US1] Integration test `tests/integration/test_submission_flow.py`: `tests/fixtures/issue-accepted.json` → `process-submission --no-fetch` → a `participant_entry` exists with `acceptance_status='accepted'`, `accepted_by='fixture-invent-01'` (the issue author — automatic acceptance, no admin step, FR-013/SC-012), `submission_issue` set; the `submissions` audit row moves pending→accepted with `payload_hash`; running the identical command again → status `noop`, no second entry, no second comment (FR-013); an open issue or a close by a non-author writes nothing (SC-011)

### Implementation for User Story 1

- [X] T015 [US1] Implement `src/confbook/submissions/validate.py` (happy-path baseline; the full rejection suite is added by US2/T024): `github_username` must match `^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$` and equal the issue author login case-insensitively (FR-017); `profile.primary_surname`, `profile.primary_given_name`, `profile.affiliation` non-empty after trim (FR-008); `answers` validated via the existing `book/validation.py::validate_answers` against the active conference's `field_definitions`; returns a list of named errors (empty = valid)
- [X] T016 [US1] Participant write path in `src/confbook/submissions/process.py`: upsert `profile` by `github_username` (lowercase-normalized on write; created when absent — FR-015); upsert `participant_entry` on the UNIQUE `(conference_id, profile_id)` pair setting `answers` JSON, `acceptance_status='accepted'`, `accepted_at`, `accepted_by` = author login, `submission_issue` (existing v1 columns); profile stays stored separately from answers (FR-014); insert the `submissions` audit row (status `accepted`, `payload`, `payload_hash`, `consent_text`/`consent_at` from the payload)
- [X] T017 [P] [US1] Create `site/assets/strings.js` — EVERY user-visible string (FR-021, contracts/pages.md): confirmation instructions ("a submission is not complete until the issue is confirmed", FR-011), error-message registry, the "does not fit" explanation (FR-012), fallback `{owner, repo}` coordinates (research.md R13), form labels and help text; no display text may live in page scripts (enforced by T036)
- [X] T018 [US1] Create `site/assets/form-core.js` — shared logic (contracts/pages.md): client validation primitives; payload builder per `contracts/submission-payload.md`; issue-URL builder `https://github.com/<owner>/<repo>/issues/new?title=&body=&labels=submission` with owner/repo derived from `location` (hostname `<owner>.github.io`, first path segment) and the strings.js fallback (R13); body assembly = human-readable markdown summary + exactly one `confbook-submission` fenced JSON block; measure the percent-encoded body against the 7,500-character cap and on overflow show the "does not fit" panel naming the largest fields plus the manual-issue fallback link — never truncate (FR-012); localStorage draft persistence: save on change, offer restore after reload, clear after the issue is opened (slow-connection edge case)
- [X] T019 [US1] Create `site/register.html` (contracts/pages.md): semantic HTML matching `site/index.html` conventions (skip link, `aria-labelledby`, one `<h1>`); fetch `data/confbook.json` on load; username input looks the username up in the snapshot and pre-fills surname/given name/affiliation/bio/email/nationality/photo for review — all editable (FR-015); graceful degradation when the snapshot is missing (form still works, participant is told pre-fill is unavailable); dynamic conference fields from `active_conference.field_definitions` (type `text` → input/textarea with `maxlength`, `link` → url input, `choice` → select/radio from `choices`; required flags enforced client-side as UX only); optional nationality datalist fed by `assets/countries.json`; optional photo URL with http(s) shape check only (real validation happens in processing, FR-027); Submit → validate → build → open the pre-filled issue in a new tab → confirmation panel with the issue link, the "close the issue to confirm" instructions and a note that the outcome arrives as a comment on that issue
- [X] T020 [P] [US1] Update `site/index.html` (links to register/configure/generate with one-line descriptions and the public-data note) and extend `site/assets/style.css` (single-column mobile form layout, field/error styles, confirmation-panel styles, warning-banner block reserved for US3)

**Checkpoint**: User Story 1 fully functional and testable independently — quickstart.md §3 (local end-to-end) passes

---

## Phase 4: User Story 2 - Bad data never enters the database (Priority: P1)

**Goal**: Every malformed submission is caught on the field or rejected at processing with an explanation naming exactly the error; nothing invalid is ever written.

**Independent Test** (spec): Submit a set of deliberately flawed submissions — one per error category — and verify that each is either caught on the field or rejected with an explanation naming exactly that error, and that the database contains no malformed record afterwards (SC-002).

### Tests for User Story 2 ⚠️ Write these FIRST, ensure they FAIL before implementation

- [X] T021 [P] [US2] Unit tests `tests/unit/test_photo_fetch.py` (mocked fetcher, no network in tests): non-http(s) scheme rejected without being fetched; URL resolving to a private/loopback/link-local/reserved IP blocked; response over 10 MiB rejected; fetch over 30 s rejected; content that is not a real image rejected; format other than PNG/JPEG rejected; edge over 8000 px or over 25 megapixels rejected; valid image → stored as `data/photos/<github_username>.jpg`, metadata stripped, re-saved JPEG quality 85 (FR-019, FR-027, research.md R7)
- [X] T022 [P] [US2] Extend `tests/integration/test_rejection_flows.py` with one fixture per error category (`tests/fixtures/issue-*.json`, invented data): username/author mismatch (FR-017, SC-009); missing surname; missing affiliation; malformed email present; nationality not in `countries.json`; answer missing for a required field definition; choice answer not in `choices`; answer over its length limit; missing / duplicated / malformed `confbook-submission` fence; photo URL with `--no-fetch` → named rejection AND the same submission without `photo_url` accepted (SC-013). Assert per fixture: status `rejected`, `errors` name the problem, no `participant_entry`/`profile` write, the reply file lists every error (FR-009, FR-010, SC-002, SC-003)

### Implementation for User Story 2

- [X] T023 [US2] Implement `src/confbook/submissions/photo.py` per research.md R7: http(s) schemes only; DNS resolved BEFORE the request and private/loopback/link-local/reserved ranges blocked (stdlib `ipaddress`); response streamed with a hard 10 MiB cap; 30-second timeout; Pillow validation reusing the existing `book/images.py` limits (PNG or JPEG only, edge ≤ 8000 px, ≤ 25 megapixels); metadata stripped; re-saved as JPEG quality 85 to `data/photos/<github_username>.jpg`; every failure returns a named error string; `--no-fetch` yields the named rejection without any network call
- [X] T024 [US2] Extend `src/confbook/submissions/validate.py` and wire photo handling into `process.py`: email basic-shape check when present (FR-008); nationality must appear in `countries.json` when present, else a named field error (R9); `other_name_variants` entries non-empty after trim; answer length per field-definition limit → named rejection (SC-002 "over-length answer"); photo fetched ONLY at processing (FR-027) — failure → rejection naming the problem with nothing stored (FR-009, SC-013), photo absent → submission proceeds
- [X] T025 [US2] Client-side per-field validation in `site/assets/form-core.js` + `site/register.html` (FR-006, FR-020): immediate per-field errors linked via `aria-describedby`, an `aria-live="polite"` error summary, focus moved to the first invalid field on submit; `maxlength` enforced from field definitions; email shape check; nationality restricted to the list (empty allowed); photo URL shape check; submission blocked until all field errors are fixed
- [X] T026 [P] [US2] Hostile-content integration test `tests/integration/test_hostile_text.py`: participant text containing LaTeX/scripting payloads (e.g. `\input`, `<script>`, SQL fragments) is stored verbatim and later rendered as literal content (FR-018, US2 AS4); `sqlite_master` unchanged after processing (parameterized SQL cannot alter structure); non-Latin scripts (Arabic, Chinese, Cyrillic, Greek, with/without diacritics) accepted and stored as given (spec edge case)

**Checkpoint**: User Stories 1 AND 2 both work independently — quickstart.md §4 (rejection table) and §5 (photo pipeline) pass

---

## Phase 5: User Story 3 - Consent and privacy are respected (Priority: P2)

**Goal**: Prominent public-data warning before any field, consent checkbox unticked by default, consent date + accepted text recorded with every submission, no prohibited data category ever requested.

**Independent Test** (spec): Verify the warning is shown before submission, that submitting is impossible with the checkbox unticked, that accepted submissions carry the recorded consent date and text, and that no prohibited data category is ever requested (SC-004).

### Tests for User Story 3 ⚠️ Write these FIRST, ensure they FAIL before implementation

- [X] T027 [P] [US3] Contract test `tests/contract/test_consent_privacy.py`: SC-004 — every accepted `submissions` row carries non-empty `consent_text` and a parseable ISO 8601 `consent_at`; fixture with the consent block missing → rejected with a named error, nothing stored; field audit — `site/register.html` and `site/configure.html` request no prohibited category (private email, phone number, identity documents, health data, allergies — FR-003); nationality and photo inputs carry no `required` attribute and are labelled optional

### Implementation for User Story 3

- [X] T028 [US3] Warning + consent in `site/assets/strings.js` + `site/register.html` (FR-004, FR-005): prominent warning block BEFORE any field is editable — the data and the confirmation issue will be public on the Internet, will remain in the project's history, and may be copied in ways that cannot be undone; consent checkbox starts unticked by default; Submit is refused with an explanation until it is ticked; on submit the payload records `consent.text` (the exact warning text from strings.js) and `consent.accepted_at` (ISO 8601, at submission time)
- [X] T029 [US3] Consent validation in `src/confbook/submissions/validate.py` + write path in `process.py`: consent block present, `text` non-empty, `accepted_at` parseable ISO 8601 → else a named rejection (FR-005); on acceptance `consent_text` and `consent_at` are stored in the `submissions` row (constitution VI)

**Checkpoint**: All consent/privacy rules enforced on both sides of the page↔workflow boundary

---

## Phase 6: User Story 5 - An administrator configures a conference through a form (Priority: P2)

**Goal**: A repository writer configures a conference (details + field definitions) through `configure.html`; the issue-confirmation flow applies; non-writers are rejected; exactly one conference stays active.

**Independent Test** (spec): An administrator configures an invented conference through the setup form — details plus at least one custom question — confirms the issue, and the registration form for the now-active conference asks the configured question; the same attempt by someone without repository write access is rejected with an explanation (SC-010).

### Tests for User Story 5 ⚠️ Write these FIRST, ensure they FAIL before implementation

- [X] T030 [P] [US5] Integration tests `tests/integration/test_conference_setup.py`: conference-kind fixture with `author_association: "OWNER"` → conference upserted and activated, previously active conference deactivated in the same transaction (FR-025, `ux_conference_one_active`); `author_association: "CONTRIBUTOR"` / `"NONE"` → rejected with the named permission error and no conference data changes (FR-024, SC-010); invalid `field_definitions` (empty list, duplicate ids, invalid `type`, `type: choice` with empty `choices`) → named rejection; FR-026 — changing `field_definitions` of a conference with accepted entries leaves existing `participant_entry.answers` byte-identical

### Implementation for User Story 5

- [X] T031 [US5] Conference branch in `src/confbook/submissions/process.py` per research.md R5: `author_association` must be one of `OWNER`, `MEMBER`, `COLLABORATOR` (checked server-side from the issue payload where a crafted page cannot bypass — constitution IV), else the named rejection; `field_definitions` must be a non-empty well-formed JSON list where each item has a unique string `id`, non-empty `label`, `type` ∈ {`text`, `link`, `choice`}, boolean `required`, and a non-empty `choices` list when `type = choice`; conference upsert; `activate: true` flips `is_active` atomically in the same transaction
- [X] T032 [US5] Extend `src/confbook/submissions/export.py`: add the available designs list (from the `design` table) to the snapshot so `configure.html` can offer the design choice; update `tests/unit/test_export.py` accordingly; keep deterministic key order
- [X] T033 [US5] Create `site/configure.html` (contracts/pages.md): header states the page is for conference administrators and that write access is enforced server-side (R5); notice that changing field definitions does not affect already-accepted entries (FR-026); field-definition editor — add/remove/reorder, per field: unique `id` matching `^[a-z][a-z0-9_]*$`, non-empty `label`, type select (text/link/choice), required checkbox, choices list editor when type is `choice`; ISO date inputs with end ≥ start enforced; design select from the snapshot's designs list; activate toggle; Submit → payload `kind: "conference"`, label `conference-setup`, title `[conference-setup] <title> (<edition_label>)` → the same build/measure/open flow as register.html via form-core.js

**Checkpoint**: SC-010 verified locally — setup → snapshot → registration form asks the configured question

---

## Phase 7: User Story 4 - Corrections stay in the participant's own hands (Priority: P3)

**Goal**: A participant corrects an accepted entry by resubmitting through the same flow; exactly one entry per person per conference remains; profile updates never alter past participations.

**Independent Test** (spec): Have an invented participant correct an accepted entry through the form, verify the corrected data replaces the old one after processing, and verify that a person who is neither the submission's author nor an administrator cannot modify it (SC-008).

### Tests for User Story 4 ⚠️ Write these FIRST, ensure they FAIL before implementation

- [X] T034 [P] [US4] Integration tests `tests/integration/test_supersede.py`: author resubmits the same conference via a NEW issue → the `participant_entry` UNIQUE `(conference_id, profile_id)` row is updated in place (new `answers`, `accepted_at`, `accepted_by`, `submission_issue`) and still exactly one entry exists (SC-008); the earlier issue remains as an audit row in `submissions` (spec edge case: issues keep the audit trail); a profile update (new affiliation) submitted for conference B leaves conference A's `participant_entry.answers` unchanged (FR-016, SC-006); a non-author close of someone else's issue still never confirms (SC-011)

### Implementation for User Story 4

- [X] T035 [US4] Document the correction and removal procedures in `README.md`: correction = resubmit through the form → new issue supersedes (same validation/confirmation flow); removal of a person follows the documented, tested procedure the constitution requires (FR-022 — locate the existing procedure, extend it if needed to cover database, issues, generated files and git history); note that a confirmed junk submission is contained by the confirmation gate plus the documented removal procedure (spec Assumptions)

**Checkpoint**: All user stories independently functional

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: Improvements that affect multiple user stories

- [X] T036 [P] Contract test `tests/contract/test_strings_separation.py`: scan `site/assets/form-core.js`, `site/register.html` and `site/configure.html` scripts for hard-coded user-facing display text; every display string must come from `site/assets/strings.js` (FR-021)
- [X] T037 [P] Accessibility verification pass on `site/register.html` + `site/configure.html` (FR-020, SC-007): keyboard-only operation end to end (every field, error message, the consent checkbox and the submit action reachable and operable without a pointing device); mobile-sized viewport; WCAG 2.2 AA checks (visible labels, contrast, focus order, `aria-live` announcements) per quickstart.md §6; fix findings in `site/`
- [X] T038 [P] Update `README.md`: document the new pages (`site/register.html`, `site/configure.html`), the `process-submission` workflow, the `workflow_dispatch` retry path (research.md R12) and that setting up an instance still works by copying the repository and following the README (constitution I); no secrets anywhere
- [X] T039 Run the full suite `python -m pytest -q`: v1 + v2 green; no regression in feature 001's generation tests
- [X] T040 Run `quickstart.md` §1–§8 end to end against a scratch database (migration, fixtures, local end-to-end, rejection table, photo unit tests, pages checklist via `python -m http.server`, full suite) and record any deviation from the contracts
  - Deviations recorded 2027-01-01: (1) quickstart test filenames `test_idempotency.py`/`test_validate_submission.py` do not exist; the equivalent coverage lives in `tests/integration/test_submission_flow.py`, `tests/integration/test_concurrency.py` and `tests/unit/test_validation.py` (all green). (2) §5 manual photo spot-check against a self-hosted image was skipped: the fetcher rejects loopback/private addresses by design (research.md R7) and no external host may receive invented fixture data; the pipeline is covered by `tests/unit/test_photo_fetch.py` with a mocked fetcher (15 passed). (3) §7 GitHub-side checks (live issue close, workflow run, Pages deploy) were not executed — they require pushing to `origin` and acting with the user's GitHub account. (4) `python -m confbook` (as documented in the quickstart) did not work because `src/confbook/__main__.py` was missing; added. (5) The does-not-fit panel initially showed generic wording instead of naming the large fields (contracts/pages.md, FR-012); fixed via `ConfBookForm.largestPayloadFields` + strings.js field-name maps, verified in the browser.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — can start immediately (T002, T003 parallel with T001)
- **Foundational (Phase 2)**: Depends on Setup — BLOCKS all user stories. Within the phase: T004 (migration) → T009/T010 (pipeline/CLI need the schema); T007 (payload) → T009; T005/T008/T011/T013 are tests independent of each other once their targets exist
- **User Stories (Phases 3–7)**: All depend on Foundational completion. Priority order P1 → P2 → P3: US1 → US2 → US3 → US5 → US4 (US5 before US4 because both are independent but US5 is P2)
- **Polish (Phase 8)**: Depends on all user stories being complete

### User Story Dependencies

- **US1 (P1)**: After Foundational — no dependencies on other stories. Delivers the pipeline's participant happy path, register.html and the shared JS
- **US2 (P1)**: After US1 — extends `validate.py`, `process.py`, `form-core.js`, `register.html` (same files, sequential)
- **US3 (P2)**: After US2 — extends `strings.js`, `register.html`, `validate.py` (consent)
- **US5 (P2)**: After US1 — adds `configure.html` + the conference branch; consumes US1's `form-core.js`
- **US4 (P3)**: After US1 — supersede semantics live in US1's write path; this story verifies + documents
- US3/US5 and US4 touch mostly different files and can run in parallel once their prerequisites land

### Within Each User Story

- Tests written FIRST and confirmed to FAIL before implementation (constitution Development Workflow)
- Validation/models before write paths, write paths before pages, pages before polish
- Story complete before moving to the next priority

### Parallel Opportunities

- Setup: T002, T003 run in parallel with T001
- Foundational: T005 ∥ T008 ∥ T011 ∥ T013 (test files, different targets); T007 ∥ T006
- US1: T014 (test) ∥ T017 (strings.js) ∥ T020 (index/style)
- US2: T021 ∥ T022 ∥ T026 (three test files); T023 ∥ T025
- US3: T027 ∥ (T028, T029 sequential)
- US5: T030 ∥ T032
- US4: T034 ∥ T035
- Polish: T036 ∥ T037 ∥ T038

---

## Parallel Example: User Story 2

```bash
# Launch all US2 tests together (write first, confirm failure):
Task: "Unit tests tests/unit/test_photo_fetch.py"
Task: "Extend tests/integration/test_rejection_flows.py"
Task: "Hostile-content test tests/integration/test_hostile_text.py"

# Then implementation, in parallel where files differ:
Task: "Implement src/confbook/submissions/photo.py"
Task: "Client-side validation in site/assets/form-core.js + site/register.html"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (CRITICAL — blocks all stories)
3. Complete Phase 3: User Story 1
4. **STOP and VALIDATE**: quickstart.md §3 locally; optionally quickstart.md §7.1 on GitHub
5. Demo: a participant registers end to end and appears in the database

### Incremental Delivery

1. Setup + Foundational → foundation ready
2. US1 → test independently → MVP demo
3. US2 → rejection suite + photo pipeline → test independently
4. US3 → consent → US5 → conference setup → test independently
5. US4 → corrections + documentation
6. Polish → accessibility, docs, full-suite + quickstart validation

---

## Notes

- [P] tasks = different files, no dependencies on incomplete tasks
- [Story] label maps each task to its user story for traceability (FR/SC references in descriptions are from spec.md)
- Every business rule has a test including an edge case (constitution Development Workflow) — do not drop test tasks
- Verify tests fail before implementing (TDD note per template)
- Commit after each task or logical group
- Stop at any checkpoint to validate the story independently
- Avoid: vague tasks, same-file conflicts across parallel tasks, cross-story dependencies that break independence