-- =============================================================================
-- ConfBook schema — cumulative v1 (feature 001-book-generation)
-- =============================================================================
-- Constitution III: SQLite is the single source of truth. The schema is
-- versioned and every schema change ships with a tested migration (see
-- ./migrations/). This file documents the cumulative schema after all
-- migrations; migrations/001_initial.sql establishes v1.
--
-- Constitution VII: all access uses parameterised SQL (enforced in
-- src/confbook/db/connection.py). FR-018: only accepted participant data is
-- read at generation time.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- design — built-in, content-free LaTeX template sets.
-- Designs ship as files (data), not uploads (constitution I, VII). This catalog
-- exists so Conference.design_slug can be validated against a known set.
-- -----------------------------------------------------------------------------
CREATE TABLE design (
    slug           TEXT PRIMARY KEY,              -- e.g. 'classic', 'modern'
    name           TEXT NOT NULL,                 -- display name
    template_path  TEXT NOT NULL                  -- directory under src/confbook/designs/
    -- "A Design's templates MUST be content-free (no participant data)
    --  so content and design stay separate" (FR-007).
);

-- -----------------------------------------------------------------------------
-- conference — setup data for one conference. One Conference is active per
-- instance (spec Assumptions, clarify Q2 = A); historical editions remain for
-- reference and profiles carry over.
-- -----------------------------------------------------------------------------
CREATE TABLE conference (
    id                INTEGER PRIMARY KEY,
    title             TEXT NOT NULL,              -- required
    edition_label     TEXT,                       -- e.g. "2027"; distinguishes editions
    start_date        TEXT,                       -- ISO date; "required for the cover"
    end_date          TEXT,                       -- ISO date; "required for the cover"
    venue             TEXT,                       -- "required for the cover"
    organizers        TEXT,                       -- "required for the cover/intro"
    foreword_text     TEXT,                       -- optional; rendered verbatim (escaped)
    intro_text        TEXT,                       -- optional; rendered verbatim (escaped)
    cover_images      TEXT,                       -- JSON list; cover images (FR-008), optional
    design_slug       TEXT REFERENCES design(slug),
    -- "Conference.design_slug MUST reference a built-in Design that exists."
    chart_settings    TEXT,                       -- JSON: which charts/lists + their order
    field_definitions TEXT,                       -- JSON: form fields collected; validates answers
    is_active         INTEGER NOT NULL DEFAULT 0
                      CHECK (is_active IN (0, 1)),
    created_at        TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at        TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    -- "start_date <= end_date; both required when the conference is active."
    -- "field_definitions MUST be a non-empty, well-formed field list before
    --  entries can be accepted against it."
);

-- "At most one Conference is active; activating one deactivates any other."
-- Enforced with a partial unique index: only one row may carry is_active = 1.
CREATE UNIQUE INDEX ux_conference_one_active
    ON conference(is_active) WHERE is_active = 1;

-- -----------------------------------------------------------------------------
-- profile — reusable person record, shared across conferences (constitution V).
-- -----------------------------------------------------------------------------
CREATE TABLE profile (
    id                   INTEGER PRIMARY KEY,
    primary_surname      TEXT NOT NULL,           -- required; primary sort key
    primary_given_name   TEXT NOT NULL,           -- required; secondary sort key
    other_name_variants  TEXT,                    -- JSON list; alternate spellings/scripts
    email                TEXT,                    -- optional; "if present, MUST match a basic email pattern"
    affiliation          TEXT,                    -- optional; rendered (escaped)
    bio                  TEXT,                    -- optional; rendered (escaped)
    photo_path           TEXT,                    -- optional; "if present, MUST point to a validated
                                                   --  image (R9): real image, supported format,
                                                   --  resized, metadata stripped"
    nationality          TEXT,                    -- optional; rendered (escaped)
    github_username      TEXT,                    -- feature 002 (migration 002): unique when set; lowercased on write
    created_at           TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at           TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    -- "primary_surname and primary_given_name are required (they drive sorting)."
    -- "Editing a Profile updates future participations only; it never rewrites
    --  past accepted entries' stored answers" (constitution V).
);

-- -----------------------------------------------------------------------------
-- participant_entry — one accepted participation: a Profile combined with this
-- conference's accepted answers. The unit generation renders.
-- -----------------------------------------------------------------------------
CREATE TABLE participant_entry (
    id                INTEGER PRIMARY KEY,        -- "stable tie-break for deterministic sorting"
    conference_id     INTEGER NOT NULL REFERENCES conference(id),
    profile_id        INTEGER NOT NULL REFERENCES profile(id),
    -- "MUST reference an existing Profile and the active Conference."
    answers           TEXT,                       -- JSON; "validated against the conference field_definitions"
    submission_issue  TEXT,                       -- "issue number/URL this entry came from (audit trail, constitution IV)"
    acceptance_status TEXT NOT NULL DEFAULT 'submitted'
                      CHECK (acceptance_status IN
                          ('submitted', 'validated', 'accepted', 'rejected')),
    accepted_at       TEXT,                       -- set when accepted
    accepted_by       TEXT,                       -- "GitHub login of the accepting admin"
    created_at        TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at        TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    -- "one entry per (conference, profile)" — a person participates once per edition.
    UNIQUE (conference_id, profile_id)
    -- "Only entries with acceptance_status = 'accepted' are generated (FR-018)."
);

-- -----------------------------------------------------------------------------
-- generation_run — one administrator-triggered generation; snapshots one
-- Conference + Design and produces a package + issues report.
-- -----------------------------------------------------------------------------
CREATE TABLE generation_run (
    id                   INTEGER PRIMARY KEY,
    conference_id        INTEGER NOT NULL REFERENCES conference(id),
    design_slug_snapshot TEXT,                    -- "the design used (recorded for reproducibility)"
    triggered_by         TEXT,                    -- "GitHub login; MUST have repo write access (FR-002, constitution IV)"
    started_at           TEXT,
    finished_at          TEXT,
    status               TEXT NOT NULL DEFAULT 'queued'
                         CHECK (status IN ('queued', 'running', 'completed', 'failed')),
    artifact_url         TEXT,                    -- "Actions artifact containing the package"
    report_path          TEXT,                    -- "issues report inside the package"
    sources_hash         TEXT                     -- "hash of generated sources; supports the determinism check (FR-006)"
    -- "A run reaches 'completed' even when some entries have issues; it reaches
    --  'failed' only on an internal error, never because of missing participant
    --  data (US2, FR-016)."
);

-- -----------------------------------------------------------------------------
-- issues — per-run report rows; one row per item the run could not use, grouped
-- by participant name in the report (US2, FR-016/FR-017).
-- -----------------------------------------------------------------------------
CREATE TABLE issues (
    id               INTEGER PRIMARY KEY,
    generation_id    INTEGER NOT NULL REFERENCES generation_run(id),
    participant_name TEXT,                        -- "rendered name the issue is attributed to"
    profile_id       INTEGER REFERENCES profile(id),
    -- nullable "(e.g. a setup-data problem)"
    category         TEXT NOT NULL
                     CHECK (category IN
                       ('missing_photo', 'malformed_answer', 'unrenderable_character',
                        'missing_field', 'other')),
    detail           TEXT                         -- "human-readable explanation"
    -- "Every unusable name/field produces exactly one issue row; none is
    --  silently dropped (FR-017)."   "Issues never block generation (FR-016)."
);

-- Query-support indexes (keep generation fast; not required by the model).
CREATE INDEX ix_participant_entry_conf_status
    ON participant_entry(conference_id, acceptance_status);
CREATE INDEX ix_issues_generation ON issues(generation_id);

-- Feature 002 (migration 002): one submission audit record per issue —
-- the idempotency key (FR-013), the consent record (FR-005) and the reply
-- history (constitution III/IV). Kept in sync with 002_submissions.sql.
CREATE TABLE submissions (
    id               INTEGER PRIMARY KEY,
    issue_number     INTEGER NOT NULL UNIQUE,
    kind             TEXT NOT NULL CHECK (kind IN ('participant', 'conference')),
    author_login     TEXT NOT NULL,
    entered_username TEXT,
    status           TEXT NOT NULL DEFAULT 'pending'
                     CHECK (status IN ('pending', 'accepted', 'rejected')),
    payload          TEXT NOT NULL,
    payload_hash     TEXT NOT NULL,
    consent_text     TEXT,
    consent_at       TEXT,
    errors           TEXT,
    result_comment   TEXT,
    created_at       TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    processed_at     TEXT
);

CREATE INDEX ix_submissions_status ON submissions(status);