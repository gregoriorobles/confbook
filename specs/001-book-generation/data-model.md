# Phase 1 Data Model: Conference Book Generation

**Branch**: `001-book-generation` | **Date**: 2026-12-28 | **Plan**: [plan.md](./plan.md)

Logical model derived from the feature spec (Key Entities) and the technical
decisions in [research.md](./research.md). Physical storage is a committed,
versioned SQLite database (`data/confbook.db`, constitution III); all access uses
parameterised SQL. Only *accepted* participant data is read at generation time
(FR-018).

---

## Entity overview

```text
Conference (1) ──< Participant entry >── (1) Profile
     │                     │
     │ (design_slug)       │ (submission_issue, acceptance_status)
     ▼                     ▼
  Design (built-in)   Issues ──< (belongs to) ── Generation run ──> (1) Conference
```

- A **Conference** holds the setup data and the chosen **Design**.
- A **Profile** is a reusable person record, shared across conferences.
- A **Participant entry** joins one Profile to one Conference and carries that
  person's accepted answers for this conference.
- A **Generation run** snapshots one Conference + Design and produces a package
  and an **Issues** report.

---

## Conference

The setup data for one conference. One Conference is active per instance
(spec Assumptions, clarify Q2 = A); historical editions remain for reference and
profiles carry over.

| Field | Type | Notes |
|-------|------|-------|
| `id` | integer PK | |
| `title` | text | required |
| `edition_label` | text | e.g. "2027"; distinguishes editions |
| `start_date` | text (ISO date) | required for the cover |
| `end_date` | text (ISO date) | required for the cover |
| `venue` | text | required for the cover |
| `organizers` | text | required for the cover/intro |
| `foreword_text` | text | optional; rendered verbatim (escaped) |
| `intro_text` | text | optional; rendered verbatim (escaped) |
| `cover_images` | text (JSON list) | optional; paths/refs to the cover images provided during setup, shown on the cover (FR-008); processed like participant photos (validated, resized, metadata stripped — constitution VII); missing/unusable cover images are reported as setup-data issues, never blocking |
| `design_slug` | text FK→Design | the built-in design chosen for this conference |
| `chart_settings` | text (JSON) | which charts/lists to include and their order |
| `field_definitions` | text (JSON) | the form fields this conference collects; drives answer validation |
| `is_active` | integer (0/1) | at most one Conference has `is_active = 1` |
| `created_at` / `updated_at` | text (ISO timestamp) | |

**Validation rules**
- At most one Conference is active; activating one deactivates any other.
- `design_slug` MUST reference a built-in Design that exists.
- `start_date` ≤ `end_date`; both required when the conference is active.
- `field_definitions` MUST be a non-empty, well-formed field list before entries
  can be accepted against it.

**State transitions**
```text
(draft/setup) ──activate──> active ──reconfigure for next edition──> (new draft; profiles carry over)
```

---

## Profile

A reusable person record. Stored separately from per-conference answers so it can
be shared across conferences (constitution V; spec Key Entity "Participant
entry … the profile is shared across conferences").

| Field | Type | Notes |
|-------|------|-------|
| `id` | integer PK | |
| `primary_surname` | text | required; primary sort key |
| `primary_given_name` | text | required; secondary sort key |
| `other_name_variants` | text (JSON list) | alternate spellings/scripts; optional |
| `email` | text | optional; format-validated when present |
| `affiliation` | text | optional; rendered (escaped) |
| `bio` | text | optional; rendered (escaped) |
| `photo_path` | text | optional; path to the stored, processed photo |
| `nationality` | text | optional; rendered (escaped) |
| `created_at` / `updated_at` | text (ISO timestamp) | |

**Validation rules**
- `primary_surname` and `primary_given_name` are required (they drive sorting).
- `email`, if present, MUST match a basic email pattern.
- `photo_path`, if present, MUST point to a validated image (see R9): real image,
  supported format, resized, metadata stripped.
- Editing a Profile updates future participations only; it never rewrites past
  accepted entries' stored answers (constitution V).

**Relationships**: one Profile → many Participant entries (one per conference).

---

## Participant entry

One accepted participation: a Profile combined with this conference's accepted
answers. This is the unit that generation renders.

| Field | Type | Notes |
|-------|------|-------|
| `id` | integer PK | stable tie-break for deterministic sorting |
| `conference_id` | integer FK→Conference | required |
| `profile_id` | integer FK→Profile | required |
| `answers` | text (JSON) | accepted form answers; validated against the conference `field_definitions` |
| `submission_issue` | text | issue number/URL this entry came from (audit trail, constitution IV) |
| `acceptance_status` | text enum | `submitted` \| `validated` \| `accepted` \| `rejected` |
| `accepted_at` | text (ISO timestamp) | set when accepted |
| `accepted_by` | text | GitHub login of the accepting admin |
| `created_at` / `updated_at` | text (ISO timestamp) | |

**Validation rules**
- MUST reference an existing Profile and the active Conference.
- `answers` MUST validate against the conference `field_definitions` at acceptance
  and be re-validated at generation (constitution VII, FR-018).
- Only entries with `acceptance_status = accepted` are generated (FR-018).
- All answer values and profile fields used in the book are escaped as literal
  content (FR-014, R10).

**State transitions**
```text
submitted ──validate──> validated ──admin accept──> accepted ──> (generated)
                   └──admin reject──> rejected ──> (never generated)
```

**Relationships**: many entries → one Profile; many entries → one Conference.
Uniqueness: one entry per (conference, profile) — a person participates once per
edition.

---

## Design

A built-in design shipped with the system. Designs are content-free LaTeX template
directories; the conference selects one by slug (FR-019, clarify Q1 = A).

| Field | Type | Notes |
|-------|------|-------|
| `slug` | text PK | e.g. `classic`, `modern` |
| `name` | text | display name |
| `template_path` | text | directory under `src/confbook/designs/` |

**Notes**: Designs are shipped as files (data), not uploaded (constitution I, VII).
The set may grow in later iterations (spec Assumptions). A Design catalog table is
optional; designs can also be discovered from the filesystem. This table exists so
`Conference.design_slug` can be validated against a known set.

**Validation rules**
- `Conference.design_slug` MUST reference an existing Design.
- A Design's templates MUST be content-free (no participant data) so content and
  design stay separate (FR-007).

---

## Generation run

One generation, triggered by an administrator. Snapshots one Conference + Design.

| Field | Type | Notes |
|-------|------|-------|
| `id` | integer PK | |
| `conference_id` | integer FK→Conference | the conference generated |
| `design_slug_snapshot` | text | the design used (recorded for reproducibility) |
| `triggered_by` | text | GitHub login; MUST have repo write access (FR-002, constitution IV) |
| `started_at` / `finished_at` | text (ISO timestamp) | |
| `status` | text enum | `queued` \| `running` \| `completed` \| `failed` |
| `artifact_url` | text | Actions artifact containing the package |
| `report_path` | text | issues report inside the package |
| `sources_hash` | text | hash of generated sources; supports the determinism check (FR-006) |

**Validation rules**
- Only a repository-write-access admin may trigger a run (FR-002); the check is
  enforced in the workflow, not only in the page (constitution IV).
- Only one run executes at a time (concurrency group, R13; constitution III).
- A run reaches `completed` even when some entries have issues; it reaches
  `failed` only on an internal error, never because of missing participant data
  (US2, FR-016).

**State transitions**
```text
queued ──> running ──> completed
                 └───> failed   (internal error only)
```

**Relationships**: many runs → one Conference; one run → one Issues report.

---

## Issues (per-run report rows)

One row per item the run could not use, grouped by participant name in the report
(US2, FR-016/FR-017). The report file is included in the package; rows may also be
stored for querying.

| Field | Type | Notes |
|-------|------|-------|
| `id` | integer PK | |
| `generation_id` | integer FK→Generation run | required |
| `participant_name` | text | rendered name the issue is attributed to |
| `profile_id` | integer FK→Profile | nullable (e.g. a setup-data problem) |
| `category` | text enum | `missing_photo` \| `malformed_answer` \| `unrenderable_character` \| `missing_field` \| `other` |
| `detail` | text | human-readable explanation |

**Validation rules**
- Every unusable name/field produces exactly one issue row; none is silently
  dropped (FR-017).
- Issues never block generation (FR-016).

---

## Determinism notes (FR-006, SC-004)

- Participant ordering: `primary_surname` (case/accent-folded), then
  `primary_given_name`, then `Participant entry.id` as a stable tie-break
  (resolves the spec's surname-tie edge case).
- No timestamps, random values, or iteration-order dependence enter the generated
  sources; `sources_hash` lets two runs with identical input be compared
  byte-for-byte.
- Any timestamps (e.g. `started_at`) live in the run record and the report, never
  in the book sources.