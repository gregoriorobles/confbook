# Quickstart / Validation Guide: Conference Book Generation

**Branch**: `001-book-generation` | **Date**: 2026-12-28
**Plan**: [plan.md](./plan.md) | **Contracts**: [contracts/](./contracts/) | **Data model**: [data-model.md](./data-model.md)

This guide lists runnable validation scenarios that prove the feature works
end-to-end. It is a run/verification guide, not an implementation spec — the
concrete code, migrations and test bodies belong to `/speckit-tasks` and the
implementation phase. Details of the package layout, compile command and report
format live in [contracts/generated-package.md](./contracts/generated-package.md);
entity fields and state transitions live in [data-model.md](./data-model.md).

## Prerequisites

- Python 3.11+
- A standard **full TeX Live** installation (provides `xelatex`; needed for
  compile scenarios; `--no-compile` scenarios do not require it)
- Python packages: `Pillow` (photo processing) and `pytest` (tests)
- No GitHub account, no network access required for any scenario below
  (constitution Development Workflow: local-only run)

## Setup

```text
# from the repository root
python -m pip install -e .            # install the confbook package (CLI + libs)
python -m confbook.cli migrate        # apply DB migrations to data/confbook.db
python -m confbook.cli seed-fixtures  # load invented conference + profiles + entries
```

> **Note (uv-managed venv):** this repository's `.venv` is created with uv, which does not bundle `pip` — so `python -m pip install -e .` fails there with `No module named pip`. In a uv-managed venv, install with `uv pip install -e .` instead. Every other command is unchanged.

`seed-fixtures` creates, at minimum: one active Conference ("ConfBook 2027"),
two built-in Designs (`classic`, `modern`), and a set of invented Profiles with
accepted Participant entries — including deliberate edge cases (a missing photo,
a malformed answer, and names in Latin/Cyrillic/Greek/Arabic/CJK scripts).

## Validation scenarios

### V1. Happy path — generate and compile

```text
python -m confbook.cli generate --out dist/v1
```

**Expected**: exit code `0`; `dist/v1/` matches the layout in
[contracts/generated-package.md](./contracts/generated-package.md) (`sources/`,
`COMPILE.txt`, `confbook.pdf`, `REPORT.md`); `confbook.pdf` is non-empty and the
book contains the cover, entries and lists; `REPORT.md` lists only the seeded
edge-case issues (V3), nothing else.

### V2. Determinism — identical input, identical sources

```text
python -m confbook.cli generate --out dist/v2a
python -m confbook.cli generate --out dist/v2b
diff -r dist/v2a/sources dist/v2b/sources
```

**Expected**: `diff` reports no differences; the `sources_hash` recorded by both
runs is identical (FR-006, SC-004). Re-running never introduces timestamps or
ordering churn into `sources/`.

### V3. Never fails on bad data — issues are reported, not fatal

Seeded fixtures include an entry with no usable photo and one with a malformed
answer.

```text
python -m confbook.cli generate --out dist/v3
```

**Expected**: exit code `0` (the run completes); the affected participants appear
in `REPORT.md` grouped by name with the right categories (`missing_photo`,
`malformed_answer`); their entries are still rendered (photo omitted / field
flagged), and generation is **not** aborted (US2, FR-016/FR-017).

### V4. Design switch — content unchanged

```text
python -m confbook.cli generate --design classic --out dist/v4-classic
python -m confbook.cli generate --design modern  --out dist/v4-modern
```

**Expected**: `sources/content/` is byte-identical between the two runs; only
`sources/design.tex` / preamble differs (FR-019, FR-007). Switching design never
alters content.

### V5. Multi-script names render

Seeded fixtures include names in Latin, Cyrillic, Greek, Arabic and CJK.

```text
python -m confbook.cli generate --out dist/v5   # compiles by default
```

**Expected**: compilation succeeds; `confbook.pdf` renders all five scripts
correctly with TeX Live fonts only (FR-013, SC-006, research R4).

### V6. Hostile input is inert

Seeded fixtures include a participant bio containing LaTeX control sequences
(e.g. `\textbf{...}`, `\input{...}`).

```text
python -m confbook.cli generate --out dist/v6
```

**Expected**: the control sequences appear in the PDF as **literal text**, not
executed; no external file is pulled in; no shell command runs (FR-014,
constitution VII, research R10).

### V7. Offline recompilation by a reviewer

```text
# on a machine with full TeX Live and NO network access
unzip dist/v1/confbook-2027.zip -d review && cd review/sources
xelatex -no-shell-escape -interaction=nonstopmode -output-directory=../build main.tex
```

**Expected**: the single recorded command (from `COMPILE.txt`) compiles the book
to PDF offline, with no shell-escape and no fonts from outside TeX Live
(FR-005, SC-005, constitution VIII).

### V8. Automated test suite

```text
python -m pytest
```

**Expected**: unit tests (escaping, sorting, report, images), contract tests (DB
schema/migrations, package layout, compile command) and the end-to-end
integration test (configure → invented submissions → generate → compile → verify)
all pass locally (research R14; constitution Development Workflow).

### V9. Permission boundary (workflow only)

In a GitHub context (not required for local validation): a read-only user
triggering the workflow is rejected; only repo-write-access admins can trigger
and download (FR-002, constitution IV, [contracts/generation-workflow.md](./contracts/generation-workflow.md)).

## Mapping to success criteria

| Scenario | Proves |
|----------|--------|
| V1 | SC-001 (package delivered, complete) |
| V2 | SC-004 (deterministic regeneration) |
| V3 | SC-002/SC-003 (never fails; issues reported by name) |
| V4 | SC-007 (design switch independent of content) |
| V5 | SC-006 (multi-script rendering) |
| V6 | constitution VII (hostile input inert) |
| V7 | SC-005 (offline single-command compile) |
| V8 | constitution workflow (tested, locally runnable) |
| V9 | SC-008 / constitution IV (admin-only trigger) |