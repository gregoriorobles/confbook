-- =============================================================================
-- Migration 001 — initial ConfBook schema (v1), derived from ../schema.sql.
-- Establishes the six tables: design, conference, profile, participant_entry,
-- generation_run, issues. Constraints are enforced here (CHECK / FOREIGN KEY /
-- UNIQUE / partial unique index); the verbatim rule quotes live in schema.sql.
-- Constitution III: versioned schema, tested migration.
-- =============================================================================

CREATE TABLE design (
    slug           TEXT PRIMARY KEY,
    name           TEXT NOT NULL,
    template_path  TEXT NOT NULL
);

CREATE TABLE conference (
    id                INTEGER PRIMARY KEY,
    title             TEXT NOT NULL,
    edition_label     TEXT,
    start_date        TEXT,
    end_date          TEXT,
    venue             TEXT,
    organizers        TEXT,
    foreword_text     TEXT,
    intro_text        TEXT,
    cover_images      TEXT,
    design_slug       TEXT REFERENCES design(slug),
    chart_settings    TEXT,
    field_definitions TEXT,
    is_active         INTEGER NOT NULL DEFAULT 0
                      CHECK (is_active IN (0, 1)),
    created_at        TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at        TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- At most one Conference is active; activating one deactivates any other.
CREATE UNIQUE INDEX ux_conference_one_active
    ON conference(is_active) WHERE is_active = 1;

CREATE TABLE profile (
    id                   INTEGER PRIMARY KEY,
    primary_surname      TEXT NOT NULL,
    primary_given_name   TEXT NOT NULL,
    other_name_variants  TEXT,
    email                TEXT,
    affiliation          TEXT,
    bio                  TEXT,
    photo_path           TEXT,
    nationality          TEXT,
    created_at           TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at           TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE participant_entry (
    id                INTEGER PRIMARY KEY,
    conference_id     INTEGER NOT NULL REFERENCES conference(id),
    profile_id        INTEGER NOT NULL REFERENCES profile(id),
    answers           TEXT,
    submission_issue  TEXT,
    acceptance_status TEXT NOT NULL DEFAULT 'submitted'
                      CHECK (acceptance_status IN
                          ('submitted', 'validated', 'accepted', 'rejected')),
    accepted_at       TEXT,
    accepted_by       TEXT,
    created_at        TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at        TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (conference_id, profile_id)
);

CREATE TABLE generation_run (
    id                   INTEGER PRIMARY KEY,
    conference_id        INTEGER NOT NULL REFERENCES conference(id),
    design_slug_snapshot TEXT,
    triggered_by         TEXT,
    started_at           TEXT,
    finished_at          TEXT,
    status               TEXT NOT NULL DEFAULT 'queued'
                         CHECK (status IN ('queued', 'running', 'completed', 'failed')),
    artifact_url         TEXT,
    report_path          TEXT,
    sources_hash         TEXT
);

CREATE TABLE issues (
    id               INTEGER PRIMARY KEY,
    generation_id    INTEGER NOT NULL REFERENCES generation_run(id),
    participant_name TEXT,
    profile_id       INTEGER REFERENCES profile(id),
    category         TEXT NOT NULL
                     CHECK (category IN
                       ('missing_photo', 'malformed_answer', 'unrenderable_character',
                        'missing_field', 'other')),
    detail           TEXT
);

CREATE INDEX ix_participant_entry_conf_status
    ON participant_entry(conference_id, acceptance_status);
CREATE INDEX ix_issues_generation ON issues(generation_id);