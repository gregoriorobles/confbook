# Contract: Submission payload (issue body ⇄ processing code)

The wire format between the static forms and the processing workflow.
One contract, two kinds: `participant` and `conference`.

## Issue body layout

Every submission issue body contains:

1. A human-readable markdown summary (for reviewers — not parsed).
2. Exactly one fenced code block tagged `confbook-submission` containing the
   canonical JSON payload (below). The parser takes the **first** fence with
   that tag; a missing, duplicated, or malformed block ⇒ rejection "the
   submission block is missing or malformed".
3. Confirmation instructions (close the issue to confirm) — prose, ignored
   by the parser.

Title conventions (informational only):
- participant: `[submission] <github_username>`
- conference: `[conference-setup] <title> (<edition_label>)`

Labels: participant ⇒ `submission`; conference setup ⇒ `conference-setup`.

## Participant payload

```json
{
  "kind": "participant",
  "version": 1,
  "conference": { "title": "…", "edition_label": "…" },
  "github_username": "octocat",
  "profile": {
    "primary_surname": "Doe",
    "primary_given_name": "Jane",
    "other_name_variants": ["J. Doe"],
    "email": "jane@example.org",
    "affiliation": "Example University",
    "bio": "Short biography.",
    "nationality": "Germany",
    "photo_url": "https://example.org/jane.jpg"
  },
  "answers": { "<field_definition_id>": "…" },
  "consent": {
    "text": "<exact public-data warning text shown>",
    "accepted_at": "2027-01-01T12:00:00Z"
  }
}
```

Field rules (server re-validates all of these — constitution VII):

| Field | Required | Rules |
|-------|----------|-------|
| kind | yes | literal `"participant"` |
| version | yes | integer `1` (future versions rejected with a named error) |
| conference | yes | informational echo of the active conference at entry time |
| github_username | yes | `^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$`; must equal issue author login (case-insensitive) or reject (FR-017) |
| profile.primary_surname | yes | non-empty after trim |
| profile.primary_given_name | yes | non-empty after trim |
| profile.other_name_variants | no | list of non-empty strings |
| profile.email | no | basic email shape |
| profile.affiliation | yes | non-empty after trim |
| profile.bio | no | counted against the body budget (R8) |
| profile.nationality | no | must appear in `site/assets/countries.json` or reject (R9) |
| profile.photo_url | no | http(s) URL shape checked here; actual fetch/validation happens only in processing (FR-027, R7) |
| answers | yes* | one entry per field definition; `*` required only when the active conference defines fields |
| consent.text | yes | must be non-empty; recorded verbatim (FR-005) |
| consent.accepted_at | yes | ISO 8601 timestamp |

Unknown top-level keys ⇒ rejection (strict parser).

## Conference-setup payload

```json
{
  "kind": "conference",
  "version": 1,
  "conference": {
    "title": "Example Conference",
    "edition_label": "2027",
    "start_date": "2027-05-01",
    "end_date": "2027-05-04",
    "venue": "Example City",
    "organizers": "Example Society",
    "design_slug": "classic",
    "intro_text": "…",
    "foreword_text": "…",
    "field_definitions": [
      { "id": "talk_title", "label": "Talk title", "type": "text",
        "required": true, "choices": null }
    ],
    "activate": true
  }
}
```

Field rules:

| Field | Required | Rules |
|-------|----------|-------|
| kind | yes | literal `"conference"` |
| version | yes | integer `1` |
| conference.title, edition_label | yes | non-empty |
| conference.start_date, end_date | yes | ISO date; end ≥ start |
| conference.design_slug | yes | must exist in the `design` table |
| conference.field_definitions | yes | non-empty, well-formed JSON list; each item: unique string `id`, non-empty `label`, `type` ∈ {text, link, choice}, `required` boolean, `choices` list-or-null (non-empty when `type = choice`) |
| conference.intro_text, foreword_text, venue, organizers | no | free text (literal, size-budgeted) |
| conference.activate | yes | boolean; when true the workflow deactivates the previous active conference in the same transaction (`ux_conference_one_active`) |
| (implicit) author | — | issue author's `author_association` must be OWNER/MEMBER/COLLABORATOR or reject (R5, SC-010) |

## Canonicalization and hashing

`payload_hash` = SHA-256 of the payload re-serialized with sorted keys,
no insignificant whitespace, UTF-8. Used for idempotency (FR-013): an
unchanged hash on a terminal submission ⇒ no-op with the same result.

## Reply comment (posted to the issue in every case, FR-010)

- **Accepted**: one line of acceptance + what was recorded + how to correct
  (resubmit through the form → new issue).
- **Rejected**: "Not accepted" + numbered list of errors, each naming the
  problem and the fix; explicit note that the submission was NOT stored.
- **Not confirmed** (closed by non-author): explanation that closing does
  not confirm unless done by the issue author; nothing stored.

The exact reply text is stored in `submissions.result_comment`.