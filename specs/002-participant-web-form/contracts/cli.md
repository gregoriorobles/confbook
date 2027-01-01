# Contract: CLI (new subcommands)

All logic runs locally without GitHub (Development Workflow). Existing
subcommands (`migrate`, `seed-fixtures`, `generate`) are unchanged except
where noted.

## `confbook process-submission`

Processes one submission issue end-to-end: confirm-check → parse → validate
→ (photo fetch) → DB write → snapshot export → reply generation.

```
confbook process-submission
    --issue-file PATH        required. JSON of the issue as returned by
                             `gh api repos/{owner}/{repo}/issues/{number}`,
                             extended with the fields the workflow injects:
                             {"_event": {"actor_login": str,
                                         "action": "closed"}, ...}
                             (locally: hand-written fixture, see quickstart)
    --db PATH                required (no default — explicit target, like
                             the existing commands)
    --photos-dir PATH        default: data/photos (relative to repo root)
    --no-fetch               offline mode: a photo_url is a rejection
                             ("photo fetching is disabled in this run")
                             instead of a network call; tests use this
    --countries PATH         default: site/assets/countries.json
    --snapshot PATH          default: site/data/confbook.json; "--no-snapshot"
                             to skip regeneration
    --report PATH            default: stdout. Writes the JSON result record
                             (below); the workflow also writes
                             submission-comment.md for `gh issue comment`
```

Result record (JSON on stdout / `--report`):

```json
{
  "issue_number": 42,
  "kind": "participant",
  "status": "accepted | rejected | not_confirmed | noop",
  "errors": ["…named problems…"],
  "comment_file": "submission-comment.md",
  "db_changed": true,
  "photo": {"url": "…", "stored": "data/photos/octocat.jpg"} 
}
```

Exit codes: `0` = processed (any of the four statuses above, including
no-op); `2` = internal error (no result written — the workflow fails loudly
and the run is retryable; idempotency makes retry safe).

Statuses:
- `accepted` — confirmed + valid; entry/profile/conference written.
- `rejected` — confirmed but invalid; `errors` populated; nothing written
  except the `submissions` audit row.
- `not_confirmed` — closed by a non-author, or issue still open; reply
  explains; submission stays `pending`.
- `noop` — already terminal with the same payload hash (FR-013); no reply
  posted by the workflow (the first run already replied).

Write behaviour: a single serialized transaction per run (the workflow's
concurrency group guarantees serialization); profile upsert by
`github_username`; participant entry supersedes on
(conference_id, profile_id); conference activation flips `is_active`
atomically. All SQL parameterized (constitution VII).

## `confbook export-site-data`

Regenerates the public snapshot consumed by the forms.

```
confbook export-site-data
    --db PATH        required
    --out PATH       default: site/data/confbook.json
```

Output shape (see `data-model.md` § Public snapshot):

```json
{
  "generated_at": "…",
  "active_conference": {
    "title": "…", "edition_label": "…",
    "field_definitions": [ … ], "design_slug": "classic"
  },
  "profiles": { "<github_username>": { …public fields… } },
  "countries_version": "…"
}
```

Rules: only already-public data (constitution VI); no secrets, no issue
numbers, no rejection history; deterministic key order (stable diffs).

## `confbook migrate` (unchanged interface)

Now applies `002_submissions.sql` after `001_initial.sql`; idempotent via
the `schema_migrations` version table (existing mechanism).

## `confbook seed-fixtures` (minor change)

Fixture profiles gain invented `github_username` values; no new flags.
Fixtures remain invented data (constitution VI).