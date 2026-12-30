# Contract: Local CLI

**Feature**: Conference Book Generation | **Date**: 2026-12-28
**Interface**: user ↔ generator (command line)
**References**: [plan.md](../plan.md), [research.md](../research.md) R1/R14, [data-model.md](../data-model.md)

This contract defines the local command-line interface for generating the book
without GitHub, so the generator is runnable and testable on a contributor's
machine (constitution Development Workflow: local-only run). It shares all
generation code with the Actions workflow (`src/confbook/book/generator.py`);
the CLI and the workflow are two entry points over the same logic.

## Invocation

```text
python -m confbook.cli <subcommand> [options]
```

(Equivalently a `confbook` console script once packaged.)

Subcommands: `generate` (the book generator), `migrate` (apply pending DB
migrations), `seed-fixtures` (load invented demo/validation data).

## Options

| Option | Default | Meaning |
|--------|---------|---------|
| `--db PATH` | `data/confbook.db` | SQLite database to read |
| `--conference ID` | active conference | conference to generate (defaults to the single active one) |
| `--design SLUG` | conference's design | override the Design for this run |
| `--out DIR` | `dist/` | directory for the generated package |
| `--no-compile` | off | emit sources without invoking the compiler |
| `--report-only` | off | produce only the issues report |

## Inputs

- The SQLite database (committed `data/confbook.db`), read-only. Only **accepted**
  Participant entries are read (FR-018).

## Outputs

- A package directory (or zip) under `--out`, conforming to
  [generated-package.md](./generated-package.md): `sources/`, `COMPILE.txt`,
  `REPORT.md`, and `confbook.pdf` when compilation runs.
- The issues report (`REPORT.md`), grouped by participant name.

## Behavior

- Deterministic: identical input + design ⇒ byte-identical sources (FR-006);
  the run prints/records `sources_hash`.
- Never fails on missing/unusable participant data; such items are reported
  (US2, FR-016).
- With `--no-compile`, sources and report are emitted without requiring TeX
  Live (useful for testing escaping/sorting without a full install).

## Exit codes

| Code | Meaning |
|------|---------|
| `0` | success, including runs that produced issues |
| `1` | internal error (database unreadable, compiler crash, bad arguments) |

## Subcommands

### `migrate`

Applies pending schema migrations to the target database (constitution III:
versioned schema, tested migrations). Idempotent. Exit `0` success, `1` internal
error.

### `seed-fixtures`

Loads an invented conference, profiles and accepted entries (including deliberate
edge cases: a missing photo, a malformed answer, names in Latin/Cyrillic/Greek/
Arabic/CJK) into the target database for local validation and demos (quickstart
Setup). Uses invented data only (constitution VI). Per constitution III it
targets a local/dev database, never the committed source-of-truth
`data/confbook.db` (which only the Actions workflow writes).

## Relationship to the workflow

The CLI performs steps 2–9 of the generation workflow
([generation-workflow.md](./generation-workflow.md)) **without** steps 1, 10
(permission check, artifact upload). This is what makes the end-to-end
integration test runnable locally (research R14): configure a conference,
process invented submissions, generate, compile, verify.

## Non-goals

- No network access, no GitHub API calls, no artifact upload.
- No editing of generated sources in place (editing the book online is out of
  scope).