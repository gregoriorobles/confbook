-- Migration 002: participant self-registration web form (feature 002).
--
-- Additive only: no v1 table loses a column or a meaning, so feature 001
-- generation is unaffected (data-model.md § Migration 002).
--
-- profile.github_username: nullable — legacy/fixture rows keep NULL and
-- SQLite permits multiple NULLs in a unique index. The workflow lowercases
-- the username on write and matches case-insensitively (FR-015, FR-017).

ALTER TABLE profile ADD COLUMN github_username TEXT;

CREATE UNIQUE INDEX ux_profile_github_username
    ON profile(github_username);

-- One row per submission issue: the idempotency key (FR-013), the consent
-- record (FR-005, constitution VI) and the audit trail of every outcome
-- (constitution III/IV).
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