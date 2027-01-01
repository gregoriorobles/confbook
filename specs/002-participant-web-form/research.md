# Phase 0 Research: Participant Self-Registration Web Form

All "NEEDS CLARIFICATION" items from the Technical Context are resolved here.
Each decision records what was chosen, why, and what was considered.
Constitution references: I (Everything Lives on GitHub), II (Data Always
Comes In Through Forms), III (SQLite Is the Single Source of Truth),
IV (GitHub Identity), VI (Public Means Public), VII (All Input Is Hostile).

## R1. How a static page opens a pre-filled GitHub issue

**Decision**: the form builds a GitHub "new issue" URL of the shape
`https://github.com/<owner>/<repo>/issues/new?title=<t>&body=<b>&labels=<label>`
and opens it in a new tab; the participant signs in as themselves and clicks
GitHub's own *Submit new issue* button. The page then shows confirmation
instructions (close the issue to confirm).

**Rationale**: it is the only GitHub-native mechanism that works from a
purely static page with no token and no third-party code (constitution I).
Attribution and confirmation come for free: the issue is authored by the
participant's own account (constitution IV), it is publicly reviewable, and
GitHub's own UI is the confirmation step (constitution II). The repository
owner/name are derived from `location.hostname` (`<owner>.github.io`) and the
first path segment (`/<repo>/`), with a configured fallback for local
development.

**Alternatives considered**:
- *GitHub REST API from the page* — requires a token in the page; forbidden
  by constitution I ("MUST NOT contain a token or any other secret").
- *Third-party form service (e.g. formspring-style SaaS)* — external
  dependency and third-party resource; forbidden by constitution I.
- *GitHub Discussions instead of issues* — weaker label filtering and
  machine parsing; no clean "closed" confirmation event; rejected.
- *Ask participants to copy-paste a template manually* — error-prone, loses
  structure; only kept as the FR-012 fallback path.

## R2. Trigger and confirmation semantics

**Decision**: the processing workflow triggers on `issues: types: [closed]`
plus `workflow_dispatch` (input: issue number, for manual retries). A
submission is **confirmed** when the issue is closed AND the actor who closed
it (`github.event.sender.login`) equals the issue author
(`issue.user.login`). A close by anyone else never confirms (SC-011): the
workflow replies explaining that and leaves the submission pending, so the
author can reopen and close it themselves.

**Rationale**: `issues.closed` is the first GitHub-native signal that the
participant has seen and accepted the issue; the author-only rule makes
confirmation attributable and needs no extra infrastructure. `sender` vs
`issue.user.login` is exactly the information the event payload carries.

**Alternatives considered**:
- *A specific label applied by the participant* — participants without write
  access cannot apply labels; rejected.
- *Emoji reactions (e.g. +1) as confirmation* — reactions are not tied to a
  closing act, are easy to add by third parties, and give no clear "final"
  event; rejected.
- *Processing on `issues: [opened]` and skipping confirmation* — violates
  constitution II (the interface must make clear a submission is not
  complete until the issue is confirmed).

## R3. Payload transport format inside the issue body

**Decision**: the issue body contains (a) a human-readable markdown summary
of the submission and (b) exactly one fenced code block tagged
`confbook-submission` holding the canonical JSON payload (contract:
`contracts/submission-payload.md`). The parser locates the first fence with
that tag, parses it strictly, and ignores everything else; a missing,
duplicated, or malformed block is a rejection with a named explanation, not
a crash.

**Rationale**: the JSON block is machine-parseable by the workflow with the
stdlib only; the markdown summary keeps the issue reviewable by humans
(reviewer-facing by design). A tagged fence is robust against participants
editing the surrounding prose, and a strict parser implements "all input is
hostile" (constitution VII).

**Alternatives considered**:
- *HTML comment block* — invisible to reviewers and easily destroyed by
  markdown re-rendering; rejected.
- *Structured markdown tables* — ambiguous to parse (escaping, multi-line
  cells); rejected.
- *Issue title only* — far too little room for all data; rejected.

## R4. Write serialization and idempotency

**Decision**: the workflow uses an Actions `concurrency` group
(`confbook-submissions`, `cancel-in-progress: false`) so exactly one run
writes at a time (constitution III); because checkout happens after the run
leaves the queue, every run sees the latest committed database. Idempotency
is database-enforced: a new `submissions` table with
`UNIQUE(issue_number)`, a status of `pending|accepted|rejected`, and a
`payload_hash` — reprocessing an issue whose payload hash is unchanged and
whose status is terminal is a recorded no-op (same result, FR-013). The
database commit/push uses a rebase-retry loop for the rare race with
`main`.

**Rationale**: concurrency groups are the GitHub-native serialization
primitive and the pattern feature 001 already relies on for its single-writer
workflow; the submissions table makes "processed twice → same result" true
even if a run is manually re-fired.

**Alternatives considered**:
- *One long-running job that batches issues* — loses per-submission
  attribution and reply semantics; rejected.
- *Optimistic locking on the DB file without a queue* — two runners can still
  both push; GitHub would reject one, but replies could be lost; rejected in
  favour of queue + retry.
- *Branch-per-submission pull requests* — heavyweight, and review would no
  longer be the issue itself; rejected.

## R5. Write-access gate for conference configuration

**Decision**: `configure.html` submissions are labelled `conference-setup`.
The workflow accepts one only when the issue author's
`author_association` (carried in the issue event payload) is `OWNER`,
`MEMBER`, or `COLLABORATOR` — i.e. write access to the repository at event
time. Everyone else gets the documented rejection reply.

**Rationale**: `author_association` is provided by GitHub itself in the issue
payload, needs no extra API scopes, and maps directly to "may write to this
repository". The check runs in the workflow/Python side, so it cannot be
bypassed by a crafted page (constitution IV).

**Alternatives considered**:
- *`GET /repos/{o}/{r}/collaborators/{u}`* — requires broader token
  permissions and an extra network call per run; unnecessary given the
  association field.
- *Hard-coded list of admin usernames* — hand-maintained configuration;
  violates the "configuration goes through forms/permissions" spirit and
  breaks instance portability; rejected.
- *Allow anyone to configure, humans review* — adds an approval queue the
  spec explicitly rejected (Q4 = automatic acceptance); rejected.

## R6. Profile pre-load without a backend (FR-015)

**Decision**: the workflow (and a `confbook export-site-data` CLI command)
regenerates a committed public snapshot `site/data/confbook.json` containing
the active conference, its field definitions, and profiles keyed by
`github_username` (name, affiliation, bio, email, nationality, photo path).
`register.html` fetches it same-origin and pre-fills the form when the
visitor types their own username. The snapshot is data, never hand-edited,
and contains only already-public information.

**Rationale**: GitHub Pages is static; a committed JSON snapshot is the
simplest same-origin, third-party-free way to expose lookup data (PRinciple
I). Re-exporting on every accepted submission keeps it fresh; a slightly
stale snapshot degrades gracefully (pre-fill is a convenience — the
participant reviews and confirms everything anyway).

**Alternatives considered**:
- *sqlite.js/WASM parsing `data/confbook.db` in the browser* — third-party
  library (forbidden by constitution I) and heavy; rejected.
- *Fetching the raw `.db` and parsing SQLite client-side* — exposes the whole
  database, fragile, still needs a WASM parser; rejected.
- *No pre-load, fresh form every time* — simpler but explicitly excluded by
  the spec (FR-015, US1).

## R7. Optional photo pipeline (FR-027, Q5 = B)

**Decision**: the form collects a public image URL and checks only its shape
(http/https scheme, plausible length). The workflow, when processing a
submission, fetches the URL with bounded policy: `http(s)` only; DNS
resolution performed before the request and private/loopback/link-local/
reserved IP ranges blocked; response streamed with a hard cap of 10 MiB and
a 30-second timeout. The bytes are then validated with Pillow using the
existing `book/images.py` limits (PNG or JPEG only, edge ≤ 8000 px, ≤ 25
megapixels), stripped of metadata, and re-saved as JPEG (quality 85) to
`data/photos/<github_username>.jpg`, which is committed. Any failure —
unreachable, wrong scheme, private target, not a real image, unsupported
format, over limits — is a rejection whose reply names the problem; because
the photo is optional, the participant can proceed without it and the same
submission without a photo is accepted (SC-013).

**Rationale**: fetching inside Actions keeps the zero-external-dependency
guarantee for the book (constitution VIII) and confines hostile-input risk
to the runner (constitution VII). Pillow is already a project dependency and
`images.py` already implements the validate/process/limits logic — reuse,
not duplication ("the simplest solution that meets the specification").

**Alternatives considered**:
- *Base64 image inside the issue body* — bloats the issue, collides with the
  body-size limit (R8), and still needs server-side validation; rejected.
- *Client-side compression before upload* — there is no upload channel
  (no token in a static page), and client claims are not trusted anyway;
  rejected.
- *Storing the URL in the DB and hot-linking at generation time* — makes the
  book depend on an external service (violates the Q5=B decision and
  constitution VIII); rejected.

## R8. Submission size limit (FR-012)

**Decision**: the client measures the percent-encoded length of the issue
body it would open; the enforced cap is 7,500 characters (comfortably below
browser and GitHub practical limits, leaving headroom for the title and
labels). When a submission would exceed it, the form blocks the issue URL,
explains that the data does not fit, names the largest offending fields, and
offers the alternative: shorten the oversized fields (bio, other names,
long answers) and retry, or open a minimal issue manually with the provided
template link. Data is never silently truncated.

**Rationale**: pre-filled issue URLs are query strings; long bodies risk
silent cutoff by browsers or GitHub. An explicit, measured limit with a
guided fallback satisfies FR-012 and the "no silent truncation" rule.

**Alternatives considered**:
- *Chunk a large submission across several issues* — breaks one-issue-one-
  submission semantics and confirmation; rejected.
- *No limit, hope for the best* — risks silent truncation; rejected.
- *Server-side trimming with a warning* — still silent data loss at the DB
  level; rejected.

## R9. Recognised nationalities list

**Decision**: `site/assets/countries.json` carries a static list of
recognised nationality names (ISO 3166-1 short names, ~250 entries, plain
data — no third-party runtime resource). The form renders it as a datalist/
select and validates membership client-side; the server re-validates against
the same list at processing time. Unknown value → field-level rejection
naming the problem; empty value is always allowed (optional field).

**Rationale**: a committed static list keeps the page dependency-free and
makes "nationality is recognised" a testable rule on both sides of the
boundary (constitution VII: re-validate server-side).

**Alternatives considered**:
- *Free-text nationality* — fails the spec's explicit edge case that an
  unrecognised nationality must be caught; rejected.
- *Fetch a country list from an external API at page load* — third-party
  resource; forbidden by constitution I; rejected.

## R10. Schema migration 002 contents

**Decision**: `src/confbook/db/migrations/002_submissions.sql` does exactly
two things: (1) `ALTER TABLE profile ADD COLUMN github_username TEXT` with a
unique index (legacy/fixture rows keep NULL — SQLite permits multiple NULLs
in a unique index; `seed.py` gains invented usernames for fixtures);
(2) creates the `submissions` table (`issue_number UNIQUE`, `kind`,
`author_login`, `entered_username`, `status CHECK pending|accepted|rejected`,
`payload`, `payload_hash`, `consent_text`, `consent_at`, `errors`,
`result_comment`, timestamps) plus a status index. `participant_entry` is
reused unchanged: `accepted_by` records the issue author (automatic
acceptance, Q4 = A) and `submission_issue` remains the audit trail.

**Rationale**: the v1 schema has no place for submission state (the existing
`issues` table is generation-scoped: `generation_id NOT NULL`), and
`profile` had no username key (FR-015 needs one). This is the minimal
additive change; every v1 table keeps its meaning, so feature 001's
generation is untouched. Ships with contract tests (constitution III:
"every schema change MUST ship with a tested migration").

**Alternatives considered**:
- *A new `submitters` table replacing `profile`* — breaks feature 001's
  generation queries; rejected.
- *Storing submissions as rows in `issues`* — wrong granularity (that table
  is per book-generation problem, not per submission); rejected.
- *No migration; derive state from issues/labels* — no idempotency, no
  consent record, no rejection history; rejected (FR-013, FR-005).

## R11. Interface text separation (FR-021)

**Decision**: every user-visible string (labels, warnings, error messages,
confirmation instructions, rejection explanations templates) lives in
`site/assets/strings.js`; `form-core.js` and the page scripts contain no
hard-coded display text. English only for this release.

**Rationale**: trivially satisfies the spec's separation requirement and
makes future localisation a data change, not a logic change.

**Alternatives considered**:
- *Strings inline in HTML* — simplest but scatters dynamic error messages
  across JS; rejected as insufficient for FR-021's "interface text separated
  from logic".

## R12. Retry and "nothing left unprocessed"

**Decision**: each `issues.closed` event gets its own serialized run. If a
run fails (runner error, transient fetch failure), the submission stays
`pending` in the database and can be re-processed with the manual
`workflow_dispatch` retry (issue-number input) or by re-running the failed
run; because processing is idempotent, retries are always safe. No scheduled
cron sweep is added in this feature.

**Rationale**: the spec's unprocessed guarantee (SC-005, FR-013) is about
simultaneous submissions, which the concurrency queue plus per-issue runs
cover; adding a sweeper is extra machinery the spec does not require
("simplest solution"). The dispatch retry gives operators a documented,
idempotent recovery path, exercised in `quickstart.md`.

**Alternatives considered**:
- *Cron sweep of pending confirmed issues* — more robust to silent runner
  failures but adds scheduling complexity and issue-scanning API usage;
  deferred until evidence shows it is needed.
- *Auto-retry inside the workflow* — masks real failures; the failed run
  stays visible in the Actions UI; rejected.

## R13. Repository coordinates for issue URLs (pages side)

**Decision**: `register.html`/`configure.html` derive `<owner>` from
`location.hostname.split(".")[0]` and `<repo>` from the first pathname
segment (Pages serves at `https://<owner>.github.io/<repo>/`). When the page
is not served that way (local dev, custom domain), a fallback
`{owner, repo}` constant at the top of `strings.js` applies, and the form
shows the resulting issue URL before opening it so the participant can see
where it goes.

**Rationale**: zero configuration on GitHub Pages (portability, constitution
I) with a documented escape hatch; displaying the URL makes the destination
transparent rather than magical.

**Alternatives considered**:
- *Hard-coded repository in the page* — breaks "copy the repository and set
  up your own instance" (constitution I); rejected.
- *Ask the user to type the repo URL* — hostile UX for a public form;
  rejected.