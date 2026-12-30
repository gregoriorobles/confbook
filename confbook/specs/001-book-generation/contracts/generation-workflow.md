# Contract: Generation Workflow

**Feature**: Conference Book Generation | **Date**: 2026-12-28
**Interfaces**: admin ↔ system (UI + GitHub Actions)
**References**: [plan.md](../plan.md), [research.md](../research.md) R7/R8/R13, [data-model.md](../data-model.md)

This contract defines the administrator-facing generation interface and the
behavior of the GitHub Actions workflow that performs generation.

## Actors and permissions

| Actor | Permission | Action |
|-------|-----------|--------|
| Administrator (repo write access) | required | trigger generation, download the package |
| Contributor / read-only | denied | cannot trigger or download (FR-002) |

The permission check is enforced **in the Actions workflow**, not only in the
page (constitution IV). A non-admin who reaches the workflow directly is
rejected.

## Trigger

- **Primary**: the admin page `site/generate.html` triggers the workflow via
  `workflow_dispatch` (GitHub's API for manual runs). The page contains no
  secrets and no generation logic — it only triggers and links to the run.
- **Fallback**: `workflow_dispatch` can be run directly from the Actions tab.
- **Target**: the single active Conference (spec Assumptions: one active
  conference per instance). No conference-selection step.

## Serialization

Only one generation runs at a time, enforced by an Actions `concurrency` group
(constitution III; research R13). A second trigger queues behind the first or is
rejected while one is running.

## Workflow steps (happy path)

1. Verify the trigger has repo write access (constitution IV).
2. Open `data/confbook.db`; read the active Conference and its Design.
3. Read only **accepted** Participant entries (FR-018).
4. Sort deterministically (surname → given name → entry id; data-model
   "Determinism notes").
5. Assemble content (cover, foreword, intro, entries, charts/lists) into the
   selected Design, escaping all participant text as literal content (FR-014,
   research R10).
6. Process photos: validate, resize, strip metadata (research R9).
7. Emit the generated sources deterministically (FR-006); record `sources_hash`.
8. Compile on the runner (full TeX Live, single command, offline, no
   shell-escape — FR-005, research R8).
9. Package sources + images + compile command + PDF + issues report into one zip.
10. Upload the zip as an Actions artifact; record the Generation run
    (`completed`, `artifact_url`, `report_path`, `sources_hash`).

## Failure behavior

| Condition | Result |
|-----------|--------|
| Some entries have missing/unusable data | Run **completes**; those items appear in the issues report; generation never aborts (US2, FR-016) |
| Internal error (DB unreadable, compiler crash) | Run **fails**; `status = failed`; error surfaced in the run log |
| Non-admin trigger | Rejected; no run recorded |

## Outputs

- A Generation run record (data-model "Generation run").
- A package artifact conforming to [generated-package.md](./generated-package.md).
- An issues report grouped by participant name (FR-016/FR-017).

## Non-goals

- No editing of the book online (out of scope, spec).
- No printing/distribution handling (out of scope, spec).
- No new data collection; this feature consumes accepted data only (FR-018).