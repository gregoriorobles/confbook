# ConfBook — Conference Book Generation

ConfBook generates the book of a conference — a self-contained package with
editable LaTeX sources, images, the exact compile command, the compiled PDF, and
an issues report — from the conference's **accepted** participant data. An
administrator triggers generation at any time (before or after the submission
deadline); the system reads only accepted data from the project's committed
SQLite database and never fails on missing or unusable data: every problem is
reported by participant name instead of blocking the book.

Participants enter their own data through a web form that opens a pre-filled
GitHub issue; the data lands in the database only after the participant
confirms, and only a GitHub Actions workflow ever writes to it.

Everything runs on GitHub — static pages on GitHub Pages, processing and
generation in GitHub Actions workflows, and the single source of truth as a
committed SQLite database — per the project constitution. All logic is also
runnable and testable locally without GitHub.

> **Status.** Spec-kit features `001-book-generation` and
> `002-participant-web-form` are implemented and verified locally (the
> end-to-end test performs a real XeLaTeX compile; the submission pipeline is
> covered by contract, unit and integration tests). See
> `specs/001-book-generation/tasks.md` and
> `specs/002-participant-web-form/tasks.md` for the task boards.

## Manual

The full **user (participant) and admin manual** — registration, corrections
and removals, instance setup, conference configuration, submission processing
and retries, book generation, maintenance and troubleshooting — lives in
[`docs/manual.md`](docs/manual.md).

## Copy and run

Anyone can set up their own instance by copying this repository and following
these instructions (constitution I).

**Requirements**

- Python 3.11 or newer
- A full TeX Live installation (XeLaTeX with `fontspec`) to compile the book
- For the hosted flow: a GitHub repository with Pages and Actions enabled

**Setup**

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[dev]"

# Create/upgrade the database schema (versioned, idempotent)
python -m confbook.cli migrate
```

The same instructions set up the whole system, submissions included
(constitution I): copy the repository, enable GitHub Pages and Actions, and the
`process-submission` workflow works out of the box using only the repository's
built-in `GITHUB_TOKEN` — there are no secrets to configure anywhere, and the
pages load no third-party resources and contain no tokens (constitution I/VI).

## Participant registration and conference setup

Two static pages are served from `site/` by GitHub Pages:

- **`site/register.html`** — the participant registration form. A participant
  fills in their data (name variants, email, affiliation, bio, nationality,
  optional photo URL) and the page opens a **pre-filled GitHub issue** carrying
  the submission as a fenced `confbook-submission` JSON block. Nothing is
  stored until the participant confirms by **closing the issue**; the
  `process-submission` workflow then re-validates everything server-side,
  writes to `data/confbook.db`, commits, and replies in the issue. Client-side
  validation is convenience only — the workflow is the gate (FR-019). The
  submitting GitHub username must match the issue author, or the submission is
  rejected. Before any field is editable, a prominent notice explains that the
  data will be **public and permanent**, and a consent checkbox (unticked by
  default) must be confirmed.
- **`site/configure.html`** — the conference setup form for organizers. It
  renders its fields from the conference's field definitions (shipped in
  `site/data/confbook.json`) and follows the same issue-confirmation flow with
  the `conference-setup` label. Write access is enforced by the platform: only
  users who can trigger/confirm in the repository can get their setup issue
  processed.

Both pages keep every user-facing string in `site/assets/strings.js` (FR-021)
and meet WCAG 2.2 AA: visible labels, keyboard-only operation end to end,
`aria-live` error summaries, focus moved to the first invalid field, and
checked color contrast (FR-020).

### Processing and the retry path

The `Process submission` workflow (`.github/workflows/
process-submission.yml`) runs whenever an issue carrying the `submission` or
`conference-setup` label is **closed**. Writes are serialized by the
`confbook-submissions` concurrency group, so exactly one submission is
processed at a time and every run starts from the latest `main`
(constitution III). Processing is **idempotent**: each payload is hashed, and
reprocessing an already-processed issue is a no-op.

If a run failed or data changed, an administrator can retry from the repository's
**Actions** tab: *Process submission → Run workflow*, entering the issue number
(the `workflow_dispatch` path, research.md R12). The retry re-resolves who
actually closed the issue from its timeline, so the author-only confirmation
rule holds for retries exactly as it does for live events; an issue that was
never confirmed by its author is answered with "not confirmed" and nothing is
stored.

Correcting or removing recorded data is covered under
[Corrections and removals](#corrections-and-removals) below.

## Generation usage

### Local CLI

```sh
# Load invented fixtures (conference + participants, incl. edge cases) into a
# local/dev database — invented data only, never the committed source of truth.
python -m confbook.cli seed-fixtures --db data/dev.db

# Generate the book package from the committed database
python -m confbook.cli generate --db data/confbook.db --out dist
```

`generate` options:

| Option | Meaning |
|--------|---------|
| `--db PATH` | database to read (default `data/confbook.db`) |
| `--conference ID` | conference id (default: the single active conference) |
| `--design SLUG` | Design override (`classic` \| `modern`; default: the conference's design) |
| `--out DIR` | output directory (default `dist/`) |
| `--no-compile` | emit sources + report only, skip the PDF compile |
| `--report-only` | produce only the issues report (no sources, no compile, no zip) |

Exit code is `0` on success — **including runs that reported issues** — and `1`
on an internal error (unreadable database, compiler crash, bad arguments). The
run prints and records a `sources_hash` so two generations of unchanged data are
verifiably identical.

### GitHub trigger and download

1. An administrator opens the static admin page (`site/`, served by GitHub
   Pages) and triggers generation. The page holds no secrets and no generation
   logic; it only triggers and links to the run.
2. The `Generate conference book` Actions workflow (`.github/workflows/
   generate-book.yml`) runs. `workflow_dispatch` is only offered to users with
   write access, so the permission gate is enforced by the platform. Runs are
   serialized by a concurrency group so exactly one generation proceeds at a
   time.
3. On completion the workflow uploads two artifacts from the same run:
   **`confbook-package`** (the `confbook-<edition>.zip`) and **`confbook-report`**
   (`REPORT.md`). On an internal failure the reason is surfaced as run annotations
   in the workflow log.

## Package contents and compile command

`generate` writes `dist/confbook-<edition_label>/` and zips it to
`dist/confbook-<edition_label>.zip`:

```
sources/
  main.tex                 # root document; \inputs the design and content
  design.tex               # the selected design (content-free layout/preamble)
  content/
    cover.tex foreword.tex intro.tex entries.tex lists.tex
  images/                  # validated, resized, metadata-stripped photos + flags
COMPILE.txt                # the single compile command, verbatim
confbook.pdf               # the compiled book (unless --no-compile)
REPORT.md                  # the issues report for this run
```

To recompile by hand, from inside `sources/`, run the single command recorded in
`COMPILE.txt` (twice, so cross-references and the table of contents resolve):

```sh
xelatex -no-shell-escape -interaction=nonstopmode -output-directory=../build main.tex
```

It runs offline, without shell-escape, using only fonts from your TeX Live
installation (FR-005/SC-005). Build byproducts land in `build/` and are excluded
from the zip.

## Designs

The fixed set ships two built-in designs, each a content-free `design.tex` +
`design.json` under `src/confbook/designs/<slug>/`:

- **`classic`** — serif, traditional layout.
- **`modern`** — sans-serif with colour accents.

Switching a design changes **only** `sources/design.tex`; `main.tex` and the
whole `content/` directory stay byte-identical, so the book's content is
design-invariant and a design switch never alters a single character of text
(FR-019/SC-008). Designs are discovered automatically: any directory under
`designs/` containing a `design.tex` is offered.

## Issues report

`REPORT.md` belongs to the same generation run as the package, so both describe
one consistent snapshot of the data (FR-017). Every problem is exactly one row,
attributed to a participant (or to the setup data), never silently dropped.
Categories:

| Category | Meaning |
|----------|---------|
| `missing_photo` | a participant's photo was missing, unreadable or unsupported |
| `malformed_answer` | an answer or link failed re-validation against the field definitions |
| `unrenderable_character` | a character the design's fonts cannot render |
| `missing_field` | a required setup/field value is absent |
| `other` | anything else worth an administrator's attention (e.g. text that did not fit) |

Generation still **completes** with issues; a run reaches `failed` only on an
internal error, never on missing or unusable participant data (FR-016).

## Corrections and removals

### Correcting a recorded entry (participant, self-service)

A participant corrects their recorded data by submitting the registration
form again. Confirming the new issue supersedes the old entry **in place**:
exactly one entry per person per conference remains, updated with the new
answers, and the earlier issue stays as an audit row in the `submissions`
table. Profile fields (affiliation, bio, …) update for everyone, but a
profile update submitted for a later conference never changes a past
conference's stored entry. This path is covered by
`tests/integration/test_supersede.py`.

### Removing a person (administrator)

A removal is requested through an issue (by the person themselves or their
representative). A maintainer with write access to the repository then works
through every surface the data touches. The database steps below are exactly
the statements exercised by `tests/integration/test_removal_procedure.py`;
replace `<login>` with the GitHub login (stored lowercased).

1. **Database** (`data/confbook.db`, the source of truth). In a local clone:

   ```sql
   -- entries for this person (all conferences)
   DELETE FROM participant_entry WHERE profile_id =
     (SELECT id FROM profile WHERE github_username = lower('<login>'));

   -- audit rows: their payload carries the person's data too
   DELETE FROM submissions
    WHERE lower(author_login) = lower('<login>')
       OR entered_username = lower('<login>');

   -- note the photo path before deleting the profile, then delete it
   SELECT photo_path FROM profile WHERE github_username = lower('<login>');
   DELETE FROM profile WHERE github_username = lower('<login>');
   ```

   Commit and push the changed database as one reviewed commit (the removal
   is a deliberate maintainer action, recorded in the request issue). If only
   anonymisation is wanted instead of erasure, replace step 3's `DELETE`
   with an `UPDATE` clearing `primary_surname`, `primary_given_name`,
   `email`, `affiliation`, `bio`, `photo_path` and `github_username`, and
   replace the audit rows' `payload` with `{"removed": true}`.

2. **Photos**: delete the committed file named by `photo_path` (photos are
   committed to the repository, so this is a file deletion in the same
   commit).

3. **Issues**: for every issue the person authored, a repository admin
   either deletes the issue or edits its body to remove the fenced
   `confbook-submission` block and any personal text, leaving a stub comment
   that the content was removed on request. Editing preserves the thread as
   an audit trail; deleting removes it entirely.

4. **Generated files**: re-run the book generation workflow. Packages and
   site data are rebuilt from the database, so regenerated artifacts no
   longer contain the person; republish the site data so the deployed pages
   match.

5. **Git history**: the steps above remove the data from everything the
   system generates, but commits that contained the old data remain in
   history. Truly erasing them requires rewriting history (`git filter-repo`
   or BFG), a force-push, and asking GitHub Support to clear cached views —
   and any fork or copy made before the removal is outside this repository's
   control. This is why the form warns about permanence **before** any field
   is editable (constitution II).

## Running the tests

```sh
python -m pytest
```

The suite uses invented data only (constitution VI). It covers the contract,
unit and integration layers, including an end-to-end test that seeds a
conference, generates the package and performs a real XeLaTeX compile, plus
never-fail, determinism and design-independence tests. Compilation-dependent
tests require a local TeX Live installation.

## License

GNU GPL v3 or later — see [LICENSE](LICENSE).