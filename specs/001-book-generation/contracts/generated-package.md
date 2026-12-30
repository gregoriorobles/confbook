# Contract: Generated Package

**Feature**: Conference Book Generation | **Date**: 2026-12-28
**Interface**: system ↔ reviewer/organizer (the downloadable artifact)
**References**: [plan.md](../plan.md), [research.md](../research.md) R4/R7/R8/R11/R12, [data-model.md](../data-model.md)

This contract defines the structure, compilation, and contents of the package
delivered for one generation run. The package is self-contained: a reviewer with
a standard full TeX Live installation and **no network access** can recompile it
with a single command (FR-005, SC-005).

## Package layout

```text
confbook-<edition_label>.zip
├── sources/
│   ├── main.tex              # root document; \input{}s content and design
│   ├── design.tex            # preamble + layout of the chosen Design (content-free)
│   ├── content/
│   │   ├── cover.tex         # title, dates, venue, organizers
│   │   ├── foreword.tex      # optional
│   │   ├── intro.tex         # optional
│   │   ├── entries.tex       # participant entries, deterministically sorted
│   │   └── lists.tex         # charts/lists per chart_settings
│   └── images/               # processed photos, referenced by relative path
│       └── <profile_id>.<ext>
├── COMPILE.txt               # the exact compile command (below)
├── confbook.pdf              # compiled by the workflow (research R8)
└── REPORT.md                 # issues report (format below)
```

All paths are relative; the package has no absolute-path or network dependencies.

## Compilation contract

- **Single command** (recorded verbatim in `COMPILE.txt`), run from `sources/`:

  ```text
  xelatex -no-shell-escape -interaction=nonstopmode -output-directory=../build main.tex
  ```

  (run twice so cross-references and the table of contents resolve; the exact
  invocation is fixed by the design and recorded in `COMPILE.txt`.)

- **Requirements**: a standard **full TeX Live** installation; **no network
  access**; **no shell-escape**; **no fonts from outside TeX Live** (FR-005).
- **Engine**: XeLaTeX (fallback LuaLaTeX) with `fontspec`, using TeX Live fonts
  only (research R4), so names in Latin, Cyrillic, Greek, Arabic and CJK render
  correctly (FR-013, SC-006).
- **First-time guarantee**: the workflow compiles the package as part of the run;
  a package that does not compile is a run failure, never a delivered artifact
  (constitution VIII).

## Content / design separation

- `design.tex` and everything under it is **content-free** (FR-007); all
  participant data lives under `content/`.
- Switching the Design changes `design.tex` and the preamble only; `content/` is
  unchanged (FR-019).
- Sources are plain, hand-editable `.tex` files (constitution VIII).

## Determinism contract

- Identical accepted input + identical Design ⇒ **byte-identical** sources
  (FR-006, SC-004).
- No timestamps, random values, or iteration-order dependence in `sources/`.
- Ordering: surname (case/accent-folded) → given name → entry id (stable
  tie-break).
- The run records `sources_hash`; two runs with identical input MUST produce the
  same hash.

## Issues report format (`REPORT.md`)

- Plain Markdown, grouped **by participant name** (FR-016/FR-017).
- One section per participant with at least one issue; a final section for
  setup-data issues (no participant).
- Each item lists: the field/item, the category
  (`missing_photo` | `malformed_answer` | `unrenderable_character` |
  `missing_field` | `other`), and a short explanation.
- The report never blocks generation; it only describes what could not be used.

Example:

```markdown
# Generation report — ConfBook 2027

## Ada Lovelace
- photo (missing_photo): no usable photo on file; entry rendered without a photo.

## 设置问题 (setup-data)
- foreword (missing_field): foreword text is empty; foreword page omitted.
```

## Hand-editability

- A reviewer may edit any file under `sources/` and recompile with the recorded
  command; nothing in the package requires the generator to re-run.
- Regeneration overwrites `sources/` from data; manual edits are not preserved
  across regeneration (editing the book online is out of scope).