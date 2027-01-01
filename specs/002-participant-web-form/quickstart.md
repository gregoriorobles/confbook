# Quickstart: validating the participant web form feature

A run/validation guide — how to prove the feature works end-to-end, locally
and on GitHub. Implementation details live in `tasks.md` (implementation
phase); interfaces in `contracts/`, entities in `data-model.md`.

## Prerequisites

- Python ≥ 3.11 with the project installed: `pip install -e .` (Pillow comes
  with it — already a dependency).
- The repository on branch `002-participant-web-form` with migration `002`
  applied.
- For the GitHub-side checks only: a copy of the repository on GitHub with
  Pages enabled (constitution I: copying the repo + README must be enough).

## 1. Database and migration (constitution III)

```bash
python -m confbook migrate --db data/dev.db
python -m pytest tests/contract/test_schema_002.py -q
```

Expected: migration `002_submissions.sql` applies on top of `001`; the
contract test verifies `profile.github_username` exists (unique, nullable)
and the `submissions` table has its constraints (UNIQUE issue_number, status
CHECK, payload_hash). Re-running `migrate` is a no-op (version table).

## 2. Fixtures and snapshot

```bash
python -m confbook seed-fixtures --db data/dev.db
python -m confbook export-site-data --db data/dev.db --out site/data/confbook.json
python -m pytest tests/unit/test_export.py -q
```

Expected: fixture profiles carry invented `github_username` values (no real
people — constitution VI); the snapshot contains the active conference with
its field definitions and the fixture profiles; re-running produces a
byte-identical file (deterministic output).

## 3. Local end-to-end submission (no GitHub needed)

Development Workflow requires all logic runnable locally. Build a fixture
issue file (shape in `contracts/cli.md` § process-submission): author
`fixture-invent-01`, label `submission`, body containing a valid
`confbook-submission` fence with a payload whose `github_username` equals
the author, then:

```bash
python -m confbook process-submission \
    --issue-file tests/fixtures/issue-accepted.json \
    --db data/dev.db --no-fetch --report result.json
```

Expected: `status = "accepted"`, exit 0; a `participant_entry` row exists
with `acceptance_status = 'accepted'` and `accepted_by = 'fixture-invent-01'`
(automatic acceptance, no admin step — Q4/A); `submissions` holds the audit
row with consent text and timestamp; `submission-comment.md` contains the
acceptance reply.

**Idempotency (FR-013)**: run the same command again → `status = "noop"`,
exit 0, no second entry, no second comment.

```bash
python -m pytest tests/integration/test_idempotency.py \
    tests/integration/test_concurrent_submissions.py -q
```

Expected: the concurrency test simulates 50 serialized runs over distinct
issues → 50 accepted entries, none lost or duplicated (SC-005 offline
analogue; the real serialization is the workflow's concurrency group,
verified on GitHub in step 6).

## 4. Flawed submissions — one rejection per error category (SC-002, FR-010)

For each fixture below run `process-submission … --no-fetch` against a fresh
database and check the reply names the problem and nothing is stored:

| Fixture flaw | Expected rejection reason |
|--------------|---------------------------|
| payload `github_username` ≠ issue author | identity mismatch (FR-017, SC-009) |
| missing surname / affiliation | required field named |
| email present but malformed | field-level error |
| nationality not in `countries.json` | unrecognised nationality (R9) |
| answer missing for a required field definition | answer validation error |
| choice answer not in `choices` | answer validation error |
| consent block missing | consent not recorded (FR-005) |
| no `confbook-submission` fence / malformed JSON / duplicated fence | submission block missing or malformed (R3) |
| `photo_url` with `--no-fetch` | photo fetching disabled (named) — resubmission without photo succeeds (SC-013) |
| `kind: conference`, author association not OWNER/MEMBER/COLLABORATOR | not a repository writer (R5, SC-010) |

```bash
python -m pytest tests/integration/test_rejection_flows.py tests/unit/test_validate_submission.py -q
```

Expected: every row above has a test including its edge case (Development
Workflow: every business rule has a test with an edge case).

## 5. Photo pipeline (FR-027, SC-013) — bounded fetch

Unit tests mock the fetcher (no network in tests):

```bash
python -m pytest tests/unit/test_photo_fetch.py -q
```

Expected rejections, each named in the reply: non-http(s) scheme; URL
resolving to a private/loopback/reserved address (R7); response over 10 MiB;
timeout over 30 s; content that is not a real image; PNG/JPEG-only rule
(other formats rejected); oversized dimensions (> 8000 px edge / > 25 MP).
Expected success: a valid JPEG is stored under `data/photos/<username>.jpg`
with metadata stripped, and the same submission **without** a photo is
accepted (SC-013).

Manual spot-check with a real (invented, self-hosted) image URL:

```bash
python -m confbook process-submission --issue-file tests/fixtures/issue-photo.json --db data/dev.db
```

## 6. Pages behaviour (contracts/pages.md)

Serve the site locally and check with a browser (and keyboard only):

```bash
python -m http.server 8000 --directory site
# open http://localhost:8000/register.html and /configure.html
```

Checklist (each maps to an FR/SC):

1. Public-data warning visible **before** any field; consent checkbox
   unticked; Submit blocked until ticked (FR-004/005).
2. Typing a snapshot username pre-fills the profile fields; all remain
   editable (FR-015).
3. Conference fields render from the snapshot's field definitions;
   required/choice rules enforced (FR-002/003).
4. Unknown nationality blocked; empty allowed (R9).
5. Oversized bio → "does not fit" panel naming the large fields + fallback
   link; no issue URL opened; nothing truncated (FR-012).
6. Valid submit → pre-filled issue URL opens with correct title/label/body;
   confirmation panel explains that closing the issue confirms (FR-008,
   constitution II).
7. Reload mid-form → draft offered for restoration (edge case).
8. Keyboard-only pass + screen-reader check of error announcements (FR-020,
   WCAG 2.2 AA).
9. `configure.html`: field-definition editor enforces unique ids, valid
   types, non-empty choices; dates end ≥ start (FR-023/024).
10. All visible text comes from `strings.js` (contract test greps the page
    scripts for hard-coded user-facing strings — FR-021).

## 7. On GitHub (after implementation)

1. Push the branch; open a real submission issue from `register.html`,
   close it as the author → the `process-submission` workflow runs, comments
   acceptance, and commits DB + snapshot.
2. Close an issue as a **different** account → comment "not confirmed",
   submission stays pending (SC-011); author reopens, closes → accepted.
3. Submit as a non-writer with label `conference-setup` → rejection reply
   naming the permission problem (SC-010).
4. SC-005 live check: close 50 seeded test issues (invented data) in quick
   succession → all 50 runs serialize, each accepted exactly once; check
   `submissions` table and the Actions log.
5. Re-run any finished run manually → `noop`, no duplicate comment (FR-013).
6. Generate the book as in feature 001 (`generate-book.yml`) → participants
   submitted through the form appear; generation still compiles first time
   (constitution VIII).

## 8. Full local suite

```bash
python -m pytest -q
```

Expected: the whole suite (v1 + v2) passes; v1 generation behaviour is
unchanged (no regression in `tests/` for feature 001).