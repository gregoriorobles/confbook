# Constitution Compliance Review & Quickstart Validation — Feature 001-book-generation

**Constitution**: `.specify/memory/constitution.md` v1.0.0 (ratified 2026-12-28)
**Tasks**: T047 (compliance review), T048 (quickstart validation V1–V9)
**Date**: 2026-12-30
**Reviewer**: Hermes Agent (automated review)
**Scope**: the book-generation feature (SQLite → validation → `.tex` content/design → PDF → issues report → zip). The form/issue/permission layers (submission processing, GitHub workflow) are separate features; principles governing them are assessed for touchpoints only.

## Method

- Every touched requirement verified against all eight principles, the Additional Constraints, and the Development Workflow (constitution Governance: "reviewers MUST verify each touched requirement against the principles above").
- Evidence: automated suite (**117 passed in 5.66s**, fresh run 2026-12-30); quickstart scenarios V1–V8 executed end-to-end (all pass; V9 is a workflow control, N/A locally); contract/spec artefacts.
- Each finding below is **fixed or justified**, per Governance ("fix or justify any deviation").

---

## Part 1 — Principle-by-principle assessment (T047)

### I. Everything Lives on GitHub — COMPLIANT (touchpoint)
Book generation is a self-contained local action (runs without GitHub) and is triggered by a GitHub Actions workflow in production. The repo is copy-and-run self-hostable via README/quickstart. No server or secret dependency is introduced.
- *Minor blemish (N3, FIXED)*: the quickstart's `python -m pip install -e .` fails in a uv-managed venv (the project's actual tooling — `.venv` is uv-created, `pyvenv.cfg` records `uv = 0.14.0`). A `uv pip install -e .` note was added.

### II. Data Always Comes In Through Forms — N/A (not touched)
Book generation consumes already-accepted data from SQLite; it does not handle form/issue intake. Issue-confirmation, no-hand-edit, truncation-warning and reply rules belong to the submission-processing feature. No deviation.

### III. SQLite Is the Single Source of Truth — COMPLIANT
- Generation reads from a committed SQLite database (`data/confbook.db`); the schema is versioned with tested migrations (`test_schema`, `test_connection`).
- Idempotency/determinism: unchanged data → byte-identical source files (SC-004; `test_determinism`; V2). Processing the same input twice yields the same result.
- Serialized single-writer is a workflow-level guarantee (contracts/generation-workflow.md); generation itself is read-only and deterministic.

### IV. GitHub Identity and Permissions — COMPLIANT by design (touchpoint)
- The admin-only generation trigger is enforced in the workflow (write access), not in the page — per contracts/generation-workflow.md.
- Not locally enforceable (V9 = N/A locally, documented). The feature correctly defers permission enforcement to the workflow, where it cannot be bypassed by a crafted page.

### V. Reusable Data — COMPLIANT
- The schema separates durable profiles (`profile`) from per-conference answers (`participant_entry`).
- Generation joins accepted entries with their profiles; changing a profile does not alter past participations (data-model.md; `test_regeneration` confirms entries are per-conference).

### VI. Public Means Public — COMPLIANT (touchpoint)
- "Tests MUST use invented data only": every seed and test uses invented data (invented conference, `Perfson` participants, `ZQX` corrections). ✓
- Public warning, consent checkbox and removal procedure are form/workflow concerns (other features); book generation collects no personal data. No in-scope deviation.

### VII. All Input Is Hostile — COMPLIANT (strong)
Book generation treats all participant text as hostile:
- LaTeX-escaping of all participant text (`test_escaping`; V6 — LaTeX commands in names/bios render inert).
- Parameterised SQL throughout (`test_connection`; no string interpolation).
- Photos checked, resized and metadata-stripped (`test_images`; V3 — a corrupt/unidentified image raises `UnidentifiedImageError` that is handled, and the entry still renders).
- Everything re-validated at generation time; client-side validation is not relied on.
- No participant text can execute a LaTeX command (V6 hostile input inert; `malformed_answer` entries are reported, not fatal).

### VIII. LaTeX That Compiles First Time — COMPLIANT (one consideration, N2)
- Self-contained package: `.tex` sources (content/ + design/), images, `COMPILE.txt` with the compile command, and the PDF (V1; `test_package_layout`).
- Single-command offline compile, no shell-escape (V7; `test_compile`).
- Content separate from design: content/ is byte-identical across a design switch; design/ is hand-editable (V4; `test_design_separation`).
- Determinism: same data → same source (V2; SC-004).
- Names in any script render: Latin+diacritics, Cyrillic, Greek, Arabic, CJK (V5; SC-006).
- Missing/faulty data never prevents generation; it is listed in the issues report by name (V3; `test_never_fail`; SC-002/SC-003).
- *Consideration (N2)*: a font-substitution warning (EB Garamond → Latin Modern Roman) was observed on the local TeX Live install. Compile and name rendering succeed regardless (graceful fallback). The constitution targets a "full TeX Live installation"; whether EB Garamond resolves without substitution depends on the installed font package set. **Recommendation**: confirm the font is present on the documented target TeX Live or bundle it. Non-blocking — the graceful fallback is good defensive behaviour.

---

## Part 2 — Additional Constraints & Development Workflow

- **License (GPL v3 or later)**: `LICENSE` is GNU GPL v3 ✓ — the project *is* GPL-3, satisfying "MUST be licensed under the GNU GPL version 3 or later." *Recommendation (N1)*: `pyproject.toml` declares no license metadata; adding `license = "GPL-3.0-or-later"` (+ classifier) would make packaging explicit. This is packaging hygiene, **not** a constitution deviation (the LICENSE file governs).
- **Browsers / WCAG 2.2 AA / mobile / keyboard / English UI**: govern the web interface (`site/`), addressed by T044 (accessibility pass). Book generation does not touch the interface. N/A here.
- **Spec-first**: `spec.md` exists and is the source of truth. ✓
- **Tested business rules incl. edge cases**: 117 tests, with edge cases (never-fail, hostile input, escaping, determinism, concurrency). ✓
- **End-to-end test**: `test_end_to_end.py` configures a conference, processes invented submissions, generates and compiles. ✓
- **Runnable/testable locally without GitHub**: yes — the whole suite and V1–V8 run locally. ✓
- **Simplest solution**: SQLite → generator → XeLaTeX is direct; no unnecessary layers observed. ✓

---

## Part 3 — T048: Quickstart validation results (V1–V9)

| Scenario | Proves | Result |
|----------|--------|--------|
| V1 | Happy path: one generation produces the complete package (sources, PDF, report) | **PASS** |
| V2 | Determinism: two generations byte-identical (SC-004) | **PASS** |
| V3 | Never fails: missing photo, unusable image, unrecognised country, text that did not fit, malformed answer → book + issues named by participant | **PASS** |
| V4 | Design switch: content/ byte-identical, design/ differs | **PASS** |
| V5 | Multi-script: Latin+diacritics, Cyrillic, Greek, Arabic, CJK render (SC-006) | **PASS** |
| V6 | Hostile input inert: LaTeX commands/escapes in participant text neutralised | **PASS** |
| V7 | Offline single-command recompile via `COMPILE.txt` (SC-005, FR-005) | **PASS** |
| V8 | Test suite locally runnable | **PASS** (117 passed in 5.66s) |
| V9 | Admin-only trigger (GitHub workflow) | **N/A locally** — enforced in workflow; contracts/generation-workflow.md |

Each manual V run is backed reproducibly by the automated suite: V1↔`test_end_to_end`, V2↔`test_determinism`, V3↔`test_never_fail`, V4↔`test_design_separation`, V6↔`test_escaping`, V7↔`test_compile`; V5 is exercised by the multi-script seed data; V8 is the full suite.

### Success-criteria coverage (SC-001 … SC-008)

| SC | Requirement | Demonstrated by |
|----|-------------|-----------------|
| SC-001 | All deliverables from the single generation action | V1 |
| SC-002 | No generation blocked by missing/unusable data | V3, `test_never_fail` |
| SC-003 | Every report item names the participant | V3, `test_never_fail` |
| SC-004 | Byte-identical deterministic regeneration | V2, `test_determinism` |
| SC-005 | Offline single-command recompile | V7, `test_compile` |
| SC-006 | Five writing systems render | V5 |
| SC-007 | Late correction reflected, differing in that correction alone | `test_regeneration` (T035) |
| SC-008 | Design switch leaves content unchanged | V4, `test_design_separation` |

All eight success criteria are demonstrated. Note SC-007 (late correction) is covered by `test_regeneration.py`, not by a V scenario — see finding N4.

### Findings (T048)

- **N3 — uv/pip (FIXED)**: the quickstart's `python -m pip install -e .` fails in a uv-managed venv (no `pip` module; the project `.venv` is uv-created). A note to use `uv pip install -e .` was added; the remaining commands are unchanged.
- **N4 — SC-mapping table inconsistency (RECORDED, justified)**: the quickstart's "Mapping to success criteria" table (lines 144–152) maps **V4 → SC-007** and **V9 → SC-008**, but per the spec SC-007 = late-correction and SC-008 = design-switch. Correct mapping: **V4 → SC-008** (design switch); **V9 → constitution IV** (admin-only; not an SC); **SC-007 → `test_regeneration`**. This is a labelling inaccuracy in a convenience cross-reference table; functionality and SC coverage are intact (see table above). **Recommendation**: correct the two table rows in a follow-up docs pass. Not fixed here to keep T048 scoped to "run + record".

---

## Verdict

The book-generation feature is **COMPLIANT** with constitution v1.0.0 across all eight principles, the Additional Constraints, and the Development Workflow. **No blocking deviations.** Recorded items: **N1** (license metadata — recommendation, not a deviation), **N2** (font substitution — environment/target consideration; graceful fallback works), **N3** (uv/pip — FIXED), **N4** (SC-mapping labels — recorded, justified, follow-up recommended).

**Test evidence**: 117 passed in 5.66s (fresh run 2026-12-30). **Quickstart**: V1–V8 pass; V9 N/A locally.