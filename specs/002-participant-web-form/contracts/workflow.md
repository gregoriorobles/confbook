# Contract: process-submission workflow (.github/workflows/process-submission.yml)

The only writer to the database besides local CLI use (constitution III).
Thin shell around `confbook process-submission` — same split as the existing
`generate-book.yml` + `workflow/generate.py`.

## Triggers

```yaml
on:
  issues:
    types: [closed]
  workflow_dispatch:
    inputs:
      issue_number:
        description: "Issue number to (re)process — idempotent"
        required: true
```

- `issues: closed` covers confirmation (R2). Issues without the
  `submission` / `conference-setup` label are ignored immediately (exit 0,
  no comment) so unrelated issue closures cost nothing.
- `workflow_dispatch` is the documented retry path (R12): re-running a
  failed run or dispatching with an issue number re-processes safely
  because processing is idempotent (FR-013).

## Permissions and concurrency

```yaml
permissions:
  contents: write      # commit DB + photo + snapshot
  issues: write        # post the reply comment
concurrency:
  group: confbook-submissions
  cancel-in-progress: false
```

- `concurrency` serializes writes: exactly one run writes at a time
  (constitution III, FR-013). Checkout happens after the run leaves the
  queue, so every run starts from the latest `main`.
- No third-party actions beyond `actions/checkout` + `actions/setup-python`
  (same as the existing workflows); `gh` CLI is preinstalled on runners.
- `GITHUB_TOKEN` only — no secrets in the repository or pages (constitution
  I, VII).

## Steps

1. **Checkout** (full history not needed; default depth is fine — the push
   step rebases).
2. **Resolve issue number + actor**:
   - `issues` event: number = `github.event.issue.number`; actor =
     `github.event.sender.login` (who closed); author =
     `github.event.issue.user.login`.
   - `workflow_dispatch`: number = input; actor = `github.actor`.
   - Label filter: `github.event.issue.labels` must contain `submission` or
     `conference-setup` → else stop (exit 0).
3. **Fetch issue JSON**: `gh api repos/{repo}/issues/{number}` →
   `issue.json`; inject `{"_event": {"actor_login": …, "action": "closed"}}`
   (dispatch: `"action": "manual"`) → `input-issue.json` (the CLI's
   `--issue-file` shape, see `contracts/cli.md`).
4. **Setup Python** (same version as `pyproject.toml` requires) +
   `pip install -e .`.
5. **Process**: `confbook process-submission --issue-file input-issue.json
   --db data/confbook.db --report submission-result.json` with
   `--no-fetch` only in a documented dry-run mode (never in the normal
   path). Network photo fetches happen here, inside Actions (R7).
6. **Commit and push** (only when `db_changed` or a photo/snapshot file
   changed): `git add data/confbook.db data/photos site/data/confbook.json`
   → commit message
   `chore(data): process submission issue #<n> (<status>)` → push with a
   bounded rebase-retry loop (fetch + rebase + retry, max 3) for the rare
   race with `main`.
7. **Reply**: unless status is `noop`, post
   `submission-comment.md` via `gh issue comment {number} --body-file …`
   (FR-010: every submission receives a reply — accepted, rejected with
   errors explained, or "not confirmed").
8. **Summary**: append the result record to the job summary; a `rejected`
   or internal error exits the job **non-zero only on internal error** —
   `rejected`/`not_confirmed`/`accepted` are successful runs (the reply is
   the feedback channel), so re-running does not double-post.

## Idempotency and failure behaviour (FR-013, SC-005)

- The `submissions` table (UNIQUE issue_number, terminal status,
  payload_hash) is the idempotency record: re-processing an unchanged
  terminal submission is a `noop` — same result, no second write, no second
  comment.
- A failed run (internal error, runner death) leaves the submission
  `pending`; retry via re-run or `workflow_dispatch`. Because checkout
  follows the queue and the DB is the single source of truth, 50
  simultaneous closes are each processed exactly once (SC-005).
- The workflow never edits issue bodies or labels; comments only.

## What the workflow MUST NOT do

- No secrets/tokens beyond `GITHUB_TOKEN`; nothing in `site/`.
- No writes outside `data/confbook.db`, `data/photos/`,
  `site/data/confbook.json` (and the two workflow-local JSON/MD artifacts).
- No generation of the book (that stays `generate-book.yml`, read-only).
- No acceptance of conference-setup submissions from non-writers (R5).