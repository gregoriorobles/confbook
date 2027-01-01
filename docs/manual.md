# ConfBook Manual

User (participant) and admin (organizer/maintainer) manual for ConfBook, the
conference book-of-abstracts generator. Everything ConfBook does runs on
GitHub: static pages on GitHub Pages, all processing and generation in GitHub
Actions, and the single source of truth as a committed SQLite database
(`data/confbook.db`). All of it is also runnable and testable locally without
GitHub.

- [Part I — Participant manual](#part-i--participant-manual)
- [Part II — Admin manual](#part-ii--admin-manual)

---

# Part I — Participant manual

This part is for people who want their data in a conference book. No
installation, no command line — a web browser and a GitHub account are enough.

## 1. What ConfBook does with your data

- You enter your own data through a web form. The form opens a **pre-filled
  GitHub issue** on the conference repository carrying your submission.
- **Nothing is stored until you confirm** by closing that issue. A GitHub
  Actions workflow then re-validates everything, writes to the project
  database, commits, and replies in your issue with the outcome.
- The workflow checks that the **GitHub username you submit matches the issue
  author**. A submission entered under someone else's username is rejected.
- **Public means public.** Everything you enter — and the confirmation issue
  itself — is publicly visible on the Internet. Data already accepted is meant
  to be permanent: the book is regenerated from it, and old commits remain in
  the repository's history. The registration form shows this warning **before
  any field is editable**, and a consent checkbox (unticked by default) must
  be confirmed.
- You remain in control: you can **correct** your entry at any time (see
  §5) and **request its removal** (see §6).

## 2. Registering (step by step)

1. Open the conference's ConfBook pages (the repository's GitHub Pages URL)
   and choose **Open the registration form** (`register.html`).
2. Read the public-data notice and tick the consent checkbox.
3. Fill in the form. Fields depend on the conference's setup, but the profile
   part always includes: name (given name, surname, other name variants),
   email, affiliation, short biography, nationality, GitHub username, and an
   **optional photo URL**. The conference may add its own questions.
4. Client-side validation runs as you type — but it is convenience only. The
   workflow re-validates every submission server-side and is the real gate.
5. Submit. The form always shows you **which repository the issue will be
   opened in** before you leave the page. Submitting opens a pre-filled GitHub
   issue containing your submission as a fenced `confbook-submission` JSON
   block.
6. **Confirm by closing the issue.** Until the issue author closes it, nothing
   is stored. If someone else closes it, the workflow answers "not confirmed"
   and stores nothing.
7. The workflow replies in your issue with the outcome:
   - **Accepted** — your data is in the database and will appear in the next
     generated book. Your profile is stored so the form pre-fills next time.
   - **Rejected** — the reply says exactly why (e.g. username mismatch, a
     field failing validation, an unreachable photo URL). Fix and submit again.

**Drafts:** the form keeps a local draft of what you typed. If you return with
a non-empty draft, the page offers to restore or discard it.

**Photo URLs:** must point at a publicly reachable image. The fetcher refuses
private, local and non-image addresses by design, so an unreachable or
disallowed URL means your submission is rejected with that reason.

**If the form says your entry does not fit:** large payloads that exceed the
issue/URL budget are **never silently truncated**. The form names the largest
fields and asks you to shorten them or use another way agreed with the
organizers.

## 3. Accessibility

Both forms are usable keyboard-only, end to end: visible labels, an
`aria-live` error summary, focus moved to the first invalid field, and checked
color contrast (WCAG 2.2 AA).

## 4. Requirements and limits

- A GitHub account (issues are the transport; confirmations are author-only).
- The conference repository must allow you to open issues. If it does not, the
  organizers must offer another route — data never enters the system by other
  means, and no route truncates data silently.

## 5. Correcting your entry (self-service)

Submit the registration form **again** with the corrected data. Confirming the
new issue **supersedes** your old entry in place: exactly one entry per person
per conference remains, updated with the new answers. Your earlier issue stays
as an audit trail. Note: a profile update submitted for a later conference
never changes a past conference's stored entry.

## 6. Requesting removal

Removal is possible and is handled by a maintainer:

1. Open an issue on the conference repository asking for removal (yourself or
   on your behalf — a representative may request it).
2. A maintainer with write access then removes your data from the database,
   deletes your committed photo, and deletes or sanitizes every issue carrying
   your submission (see the admin manual, Part II §9, for the exact procedure
   they follow).
3. The book is regenerated, so generated packages and the deployed site no
   longer contain you.

**Be aware:** commits that contained the old data remain in Git history.
Truly erasing them requires history rewriting, a force-push, and asking GitHub
Support to clear cached views — and forks or copies made before the removal
are outside the project's control. This is why the form warns about
permanence before you type anything. If erasure from history matters to you,
discuss it with the maintainers in your request issue.

---

# Part II — Admin manual

This part is for organizers running a conference and maintainers operating an
instance. It assumes you can work with a GitHub repository and, for local
runs, a terminal.

## 1. Architecture at a glance

| Piece | What it is |
|-------|-----------|
| `site/` | Static pages served by GitHub Pages: `index.html` (landing), `register.html` (participant form), `configure.html` (conference setup form), `generate.html` (generation trigger) |
| `data/confbook.db` | The committed SQLite database — the single source of truth. **Only Actions ever writes it** (plus deliberate maintainer actions, see §9) |
| `data/confbook.db` → `site/data/confbook.json` | Public JSON snapshot the forms read, regenerated by `export-site-data` / the Pages workflow |
| `process-submission.yml` | Workflow: processes one submission issue when it is **closed** |
| `generate-book.yml` | Workflow: builds the book package on demand (`workflow_dispatch`, write access only) |
| `pages.yml` | Workflow: publishes `site/` to GitHub Pages (enables Pages automatically on first run) |
| `src/confbook/` | The Python package: CLI (`python -m confbook`), validation, submission pipeline, LaTeX generation, designs |

Constitutional rules that shape all of this: no server of any kind; data
enters only through forms with participant confirmation; all input is hostile
(parameterized SQL everywhere); pages load no third-party resources and
contain no tokens or secrets; public data means invented fixtures only in
tests.

## 2. Setting up your own instance (copy and run)

1. **Copy the repository** (Use this template, or fork/mirror). Requirements:
   GitHub Pages and Actions enabled. Nothing else to configure — the
   `process-submission` workflow uses the repository's built-in `GITHUB_TOKEN`;
   there are **no secrets to set anywhere**.
2. `pages.yml` publishes `site/` on every push to `main` and **turns Pages on
   by itself** on the first run (build type "workflow"). If your organization
   restricts workflow-enabled Pages, flip it once by hand:
   *Settings → Pages → Build and deployment → Source: "GitHub Actions"*.
3. Your instance lives at `https://<owner>.github.io/<repo>/`. Participants
   use `register.html`; the forms open issues against the repository that
   serves the pages, so a copied instance is fully self-contained.
4. For local development or offline use: Python 3.11+, then

   ```sh
   python3 -m venv .venv && . .venv/bin/activate
   python -m pip install -e ".[dev]"
   python -m confbook migrate          # versioned, idempotent schema setup
   ```

   A full TeX Live (XeLaTeX with `fontspec`) is only needed to compile books
   locally; the generation workflow compiles in CI.

## 3. Configuring the conference

Use `configure.html` (linked from the landing page as **Open the conference
setup form**). The form renders its fields from the conference's field
definitions shipped in `site/data/confbook.json`, and follows the same
issue-confirmation flow as registration, with the `conference-setup` label:
fill in → pre-filled issue opens → **closing the issue applies the
configuration**. Only users who can trigger/confirm in the repository can have
a setup issue processed — the platform enforces write access, not the page.

Typical setup content: conference title, dates, venue, book design
(`classic` or `modern`), and the questions participants answer. Field
definitions must be internally consistent (an editor rejects end-before-start
date ranges, duplicate field ids, and choice fields without options — both in
the browser and, again, server-side).

To change what the setup form offers, update the field definitions and republish:

```sh
python -m confbook.cli export-site-data    # regenerate site/data/confbook.json
```

## 4. How submissions are processed

The **Process submission** workflow runs whenever an issue carrying the
`submission` or `conference-setup` label is **closed**:

1. It re-resolves who closed the issue and checks the **author-only
   confirmation rule** (a non-author closing does not confirm anything).
2. It parses the fenced `confbook-submission` block and **re-validates
   everything server-side** — client-side validation is UX only (FR-019).
3. It writes to `data/confbook.db` through parameterized SQL, commits, and
   **replies in the issue** with the outcome (accepted, superseded, or the
   exact rejection reason).
4. Writes are serialized by the `confbook-submissions` concurrency group, so
   exactly one submission is processed at a time and every run starts from the
   latest `main`.
5. Processing is **idempotent**: each payload is hashed; reprocessing an
   already-processed issue is a no-op.

A participant's GitHub username must match the issue author, or the submission
is rejected with that reason.

## 5. Retrying a failed or stale submission

If a workflow run failed, or the data changed after a rejection, retry from
the repository's **Actions** tab:

*Process submission → Run workflow → issue number* (the `workflow_dispatch`
path).

The retry is idempotent and re-resolves who actually closed the issue from its
timeline, so the author-only confirmation rule holds for retries exactly as it
does for live events. An issue that was never confirmed by its author is
answered "not confirmed" and nothing is stored.

## 6. Generating the book

**Via the site (recommended):**

1. Open `generate.html` (or the landing page's **Open the generation page**).
   The page holds no secrets and no generation logic — it triggers and links
   to the run.
2. Trigger **Generate conference book**. `workflow_dispatch` is only offered
   to users with write access, so the permission gate is enforced by the
   platform. Optionally pick a design (`classic` | `modern`; empty = the
   conference default).
3. When the run completes it uploads two artifacts from the same run:
   **`confbook-package`** (`confbook-<edition>.zip`) and **`confbook-report`**
   (`REPORT.md`). On an internal failure the reason appears as run annotations
   in the workflow log. Runs are serialized by a concurrency group.

**Locally (same engine, no GitHub):**

```sh
python -m confbook.cli generate --db data/confbook.db --out dist
```

| Option | Meaning |
|--------|---------|
| `--db PATH` | database to read (default `data/confbook.db`) |
| `--conference ID` | conference id (default: the single active conference) |
| `--design SLUG` | design override (`classic` \| `modern`) |
| `--out DIR` | output directory (default `dist/`) |
| `--no-compile` | emit sources + report only, skip the PDF compile |
| `--report-only` | produce only the issues report |

Exit code is `0` on success — **including runs that reported issues** — and `1`
only on an internal error (unreadable database, compiler crash, bad arguments).
Every run records a `sources_hash`: two generations of unchanged data are
verifiably byte-identical.

**Other CLI commands:**

| Command | Purpose |
|---------|---------|
| `migrate` | apply pending schema migrations (versioned, idempotent) |
| `seed-fixtures --db data/dev.db` | load invented test data into a local/dev database (never the committed source of truth) |
| `process-submission` | process one submission issue locally (same engine as the workflow) |
| `export-site-data` | regenerate the public JSON snapshot the forms read |

## 7. The generated package

`generate` writes `dist/confbook-<edition_label>/` and zips it:

```
sources/            main.tex, design.tex, content/ (cover, foreword, intro,
                    entries, lists), images/ (validated, resized,
                    metadata-stripped photos + flags)
COMPILE.txt         the single compile command, verbatim
confbook.pdf        the compiled book (unless --no-compile)
REPORT.md           the issues report for this run
```

To recompile by hand, from inside `sources/`, run the command recorded in
`COMPILE.txt` (twice, so cross-references and the TOC resolve):

```sh
xelatex -no-shell-escape -interaction=nonstopmode -output-directory=../build main.tex
```

It runs offline, without shell-escape, using only fonts from your TeX Live
installation. Switching a design changes **only** `sources/design.tex`; the
whole `content/` directory stays byte-identical, so a design switch never
alters a single character of text.

## 8. The issues report

`REPORT.md` belongs to the same run as the package, so both describe one
consistent snapshot. Every problem is exactly one row, attributed to a
participant (or to the setup data) — never silently dropped:

| Category | Meaning |
|----------|---------|
| `missing_photo` | photo missing, unreadable or unsupported |
| `malformed_answer` | an answer or link failed re-validation |
| `unrenderable_character` | a character the design's fonts cannot render |
| `missing_field` | a required setup/field value is absent |
| `other` | anything else worth attention (e.g. text that did not fit) |

Generation still **completes** with issues; a run reaches `failed` only on an
internal error, never on missing or unusable participant data.

## 9. Corrections and removals (maintainer procedures)

### Correcting a recorded entry

Self-service by the participant (Part I §5): a confirmed resubmission
supersedes the old entry in place. No maintainer action needed.

### Removing a person

Requested through an issue (by the person or a representative). A maintainer
with write access then works through every surface the data touches. The
database steps below are exactly the statements exercised by
`tests/integration/test_removal_procedure.py`; replace `<login>` with the
GitHub login (stored lowercased).

1. **Database** (`data/confbook.db`) in a local clone:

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

   Commit and push the changed database as one reviewed commit (a deliberate
   maintainer action, recorded in the request issue). For **anonymisation**
   instead of erasure, replace step 3's `DELETE` with an `UPDATE` clearing
   `primary_surname`, `primary_given_name`, `email`, `affiliation`, `bio`,
   `photo_path` and `github_username`, and replace the audit rows' `payload`
   with `{"removed": true}`.

2. **Photos**: delete the committed file named by `photo_path` (photos are
   committed, so this is a file deletion in the same commit).

3. **Issues**: for every issue the person authored, either delete it or edit
   its body to remove the fenced `confbook-submission` block and any personal
   text, leaving a stub comment that the content was removed on request.
   Editing preserves the thread as an audit trail; deleting removes it.

4. **Generated files**: re-run the generation workflow. Packages and site
   data are rebuilt from the database, so regenerated artifacts no longer
   contain the person; republish the site data so the deployed pages match.

5. **Git history**: the steps above remove the data from everything the system
   generates, but old commits remain in history. True erasure needs
   `git filter-repo`/BFG, a force-push, and GitHub Support to clear cached
   views; forks made beforehand are outside your control. This is exactly why
   the form warns about permanence before any field is editable.

## 10. Maintenance and troubleshooting

**Schema changes.** The database schema is versioned; every change ships as a
migration with a test. Apply pending migrations with `python -m confbook.cli
migrate` (idempotent — safe to re-run).

**Tests.** `python -m pytest` runs the full suite (contract, unit,
integration, including an end-to-end test that performs a real XeLaTeX
compile — that part needs a local TeX Live). Invented fixtures only, never
real data.

**Symptom → cause cheat sheet:**

| Symptom | Likely cause / fix |
|---------|--------------------|
| Submission rejected: username mismatch | The GitHub username in the form ≠ the issue author. Participant must resubmit from their own account |
| Issue reply says "not confirmed" | The issue was closed by someone other than its author (or a retry found no author-close in the timeline). Have the author close it, then retry per §5 |
| Submission rejected: validation / photo | Reply names the field or the unreachable/disallowed photo URL. Fix and resubmit |
| Form says "does not fit" | Payload exceeds the issue/URL budget. Data is never truncated — shorten the named fields or agree another route with organizers |
| Generation run failed | Internal error only (bad data still completes with issues). Read run annotations; reproduce locally with `generate` |
| Pages not updating | `pages.yml` runs on pushes to `main`; check the run. First run enables Pages automatically unless your org restricts it (§2) |
| Setup form missing a field | Field definitions in `site/data/confbook.json` — update them, `export-site-data`, republish (§3) |
| Want to reprocess an issue | *Actions → Process submission → Run workflow* with the issue number (§5) |

**Local vs committed data.** `data/dev.db` is your scratch database (gitignored;
use it with `seed-fixtures`). `data/confbook.db` is the committed source of
truth — the workflow writes it, and only deliberate maintainer actions (§9)
change it by hand.

---

*This manual describes behavior implemented and verified by the test suite
(221 tests at the time of writing). Where it and the code disagree, the code
and `specs/` are authoritative — please file an issue.*