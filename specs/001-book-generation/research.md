# Phase 0 Research: Conference Book Generation

**Branch**: `001-book-generation` | **Date**: 2026-12-28 | **Plan**: [plan.md](./plan.md)

This document resolves the technical decisions recorded in the plan's Technical
Context. Each section states the Decision, the Rationale, and the Alternatives
considered. All decisions are consistent with `.specify/memory/constitution.md`
(v1.0.0) and the feature spec.

---

## R1. Implementation language for generation logic and the Actions workflow

**Decision**: Python 3.11+.

**Rationale**: The generator must parse issue-derived data, query SQLite, escape
hostile participant text, manipulate photos, assemble LaTeX sources, and invoke
the compiler. Python's standard library covers SQLite (`sqlite3`), and the
ecosystem covers the rest (Pillow for images). A single language for both the
local CLI and the GitHub Actions workflow keeps the code locally runnable and
testable without GitHub (constitution Development Workflow), and lets the same
unit/contract/integration tests run in CI. Python 3.11+ is available on GitHub
Actions runners (`actions/setup-python`) and is a current, supported release.

**Alternatives considered**:
- *Node.js/TypeScript*: viable for the Actions side, but the static frontend needs
  no build step (constitution I prefers simplicity), so adding a Node toolchain
  would only serve the backend; Python's data/text handling is a better fit for
  escaping, sorting and LaTeX assembly.
- *Bash only*: insufficient for image validation/resizing/metadata stripping and
  robust LaTeX escaping; error-prone under the "all input is hostile" principle.
- *A compiled language (Go/Rust)*: stronger binaries but a heavier build toolchain
  for a project whose whole point is copy-and-run simplicity.

## R2. Frontend approach for the admin UI

**Decision**: Static HTML/CSS/JS with no framework, served by GitHub Pages; the
generation page is a thin client that triggers the Actions workflow and links to
the run artifact.

**Rationale**: Constitution I requires GitHub Pages and forbids servers and
external services; the simplest solution that meets the spec is plain static
pages. No build step, no third-party resources, no secrets in the page. The page
does not implement generation — it only triggers and downloads (FR-002, FR-003).
Accessibility (WCAG 2.2 AA, mobile + keyboard-only) is met with semantic HTML and
progressive enhancement, not a JS framework.

**Alternatives considered**:
- *A static site generator (e.g. Hugo)*: adds a build step and toolchain for a
  handful of pages; rejected for simplicity.
- *A JS SPA framework*: unnecessary interactivity, larger attack surface, and
  conflicts with "no external resources" and keyboard-only reliability.

## R3. Storage and schema versioning

**Decision**: A committed, versioned SQLite database at `data/confbook.db`. The
schema is versioned with one tested migration per version; all access uses
parameterised SQL.

**Rationale**: Constitution III makes SQLite the single source of truth and
requires schema versioning with tested migrations and parameterised SQL
(constitution VII). Committing the database file keeps everything on GitHub and
makes generation reproducible. Only *accepted* participant data is read (FR-018).

**Alternatives considered**:
- *SQLite not committed (built at runtime)*: violates "everything lives on
  GitHub" and reproducibility; rejected.
- *One table per conference with dynamic columns*: the conference setup defines
  variable form fields, so answers are better stored flexibly (see R6) than as
  fixed columns; rejected.
- *External DB (Postgres/MySQL)*: requires a server, forbidden by constitution I.

## R4. LaTeX engine and multi-script (Unicode) support

**Decision**: XeLaTeX or LuaLaTeX (prefer XeLaTeX for runner availability) with
the `fontspec` package, using only fonts shipped with a standard full TeX Live
installation. The generated document sets a Unicode-capable main font and
language/script handling for Latin, Cyrillic, Greek, Arabic and CJK names.

**Rationale**: SC-006 requires correct rendering of names in at least five
writing systems (including CJK and Arabic). pdfLaTeX cannot do this reliably;
XeLaTeX/LuaLaTeX with `fontspec` is the standard approach and works offline with
full TeX Live (FR-005). Restricting to TeX Live fonts satisfies the "no fonts
from outside TeX Live" constraint and keeps the package compilable on a reviewer's
offline machine.

**Alternatives considered**:
- *pdfLaTeX + encoding tricks*: cannot reliably handle CJK/Arabic; rejected.
- *Embedding custom fonts in the package*: violates FR-005 (no fonts outside TeX
  Live) and bloats the package; rejected.
- *LuaLaTeX as primary*: capable, but XeLaTeX is the more universally available
  engine on TeX Live installations and CI runners; LuaLaTeX kept as a fallback.

## R5. Design mechanism (built-in designs, content/design separation)

**Decision**: A fixed set of built-in designs shipped as LaTeX template
directories under `src/confbook/designs/<slug>/`, each containing a content-free
preamble/layout (`design.tex`). The conference records the chosen design slug;
generation renders accepted content into that design. Switching designs changes
only the template used, never the content.

**Rationale**: FR-019 (clarify Q1, answer A) requires a fixed set of built-in
designs that the admin picks and can switch later, independently of content.
Storing designs as data (template directories) makes content and design separate
by construction (FR-007, constitution VIII) and keeps regeneration deterministic
(FR-006). The number and appearance of designs is a planning detail; the set may
grow (spec Assumptions).

**Alternatives considered**:
- *A configurable settings surface (fonts, colors, spacing)*: invites
  unverifiable combinations and fonts outside TeX Live; rejected in clarify Q1.
- *A single hardcoded template*: fails FR-019 (admin must be able to switch).
- *Designs as user-uploaded files*: violates "everything lives on GitHub" and
  "data comes in through forms"; rejected.

## R6. Storage of variable participant answers

**Decision**: Store each accepted entry's form answers as a JSON document (or an
equivalent key/value table), validated against the conference's field definitions
at acceptance time and re-validated at generation time.

**Rationale**: The conference setup defines the form fields, so the set of
answers is variable per conference. JSON (or key/value) storage avoids schema
churn per edition while keeping the accepted data in SQLite (constitution III).
Validation happens on acceptance (existing flow) and is re-checked at generation
so hostile or malformed data cannot reach LaTeX (constitution VII, FR-018).

**Alternatives considered**:
- *Fixed columns per field*: requires migrations for every new conference's
  fields; rejected.
- *A separate answers table (entry_id, key, value)*: acceptable alternative to
  JSON if relational querying is needed; either satisfies the requirement. JSON
  is simpler for a per-entry blob that is rendered as a unit.

## R7. Package delivery channel

**Decision**: Each generation run produces a single zip package uploaded as a
GitHub Actions artifact; the admin downloads it from the run. The package is a
build output, not the committed source of truth.

**Rationale**: The spec explicitly defers the delivery channel to planning.
Constitution I allows only GitHub, and Actions artifacts are the natural
GitHub-native channel for a generated deliverable. Serialising runs (one
generation at a time) keeps the committed database consistent (constitution III).

**Alternatives considered**:
- *Committing the generated package/PDF to the repo*: pollutes the source of
  truth with build outputs and creates churn on every regeneration; rejected.
- *An external object store / download server*: forbidden by constitution I.

## R8. Compilation inside the run (PDF in the package)

**Decision**: The workflow compiles the generated sources on the Actions runner
(full TeX Live) and includes the resulting PDF in the package, alongside the
sources, images, the exact compile command, and the issues report.

**Rationale**: The package must contain the PDF as well as the sources (FR-001,
SC-001). Compiling in the run proves the "compiles first time" principle (VIII)
and gives the admin an immediate preview. The compile command recorded in the
package lets a reviewer reproduce it offline (FR-005, SC-005).

**Alternatives considered**:
- *Ship sources only, no PDF*: fails FR-001/SC-001 (package must include the PDF)
  and loses the first-time-compile guarantee; rejected.

## R9. Photo handling

**Decision**: Use Pillow to validate every photo (real image, supported format,
size limits), resize to the design's required dimensions, and strip all metadata
(exif/toolinfo) before including it. Photos are stored under the package's
`images/` directory referenced by relative path.

**Rationale**: Constitution VII requires photos to be checked, resized and
stripped of metadata; a photo must not be able to carry payloads or break the
build. Resizing keeps the package size predictable and the layout deterministic.

**Alternatives considered**:
- *Including photos as uploaded*: risks metadata leakage, oversized files, and
  format-based breakage; rejected.
- *A separate image service*: external dependency, forbidden by constitution I.

## R10. Escaping hostile participant text

**Decision**: Escape all participant-supplied text (names, bios, affiliations,
answers, nationality) so it is rendered as literal content and cannot execute
LaTeX commands or break the document; SQL is parameterised; issue text is never
interpolated into a shell command. A unit-tested escaping module is the single
 choke point for all untrusted strings.

**Rationale**: Constitution VII ("all input is hostile") and FR-014 require that
participant text cannot execute typesetting commands. A single, tested escape
function applied at render time is the simplest reliable control.

**Alternatives considered**:
- *Relying on LaTeX's own escaping*: inconsistent across contexts (names, bios,
  verbatim, table cells); rejected in favour of an explicit, tested escape.
- *Sanitising by allowlisting characters only*: would corrupt legitimate names in
  CJK/Arabic/Cyrillic (SC-006); rejected — escape structurally, not by filtering.

## R11. Determinism guarantee

**Decision**: Generation is a pure function of the accepted data + the chosen
design: no timestamps, no random values, no iteration-order dependence; stable
sorting (surname, then given name, then a stable entry id); deterministic
serialization (sorted keys in any JSON/map output). Identical input yields
byte-identical sources.

**Rationale**: FR-006 and SC-004 require identical sources for identical input,
so re-running never produces surprising diffs. Determinism is a design property,
enforced by avoiding nondeterministic inputs and ordering.

**Alternatives considered**:
- *Including a generation timestamp in the sources*: breaks byte-identical
  regeneration; rejected (timestamp may live in the report, not the sources).

## R12. Issues report format

**Decision**: A plain-text/Markdown report generated per run, grouped by
participant name, listing every name/field the system could not use and why
(missing photo, malformed answer, unrenderable character, etc.). The report is
included in the package and summarized in the run.

**Rationale**: US2 and FR-016/FR-017 require that unusable data never blocks
generation and is reported by name. A grouped, human-readable report lets the
organizer fix specific entries. Format choice is deferred but must be stable and
diffable.

**Alternatives considered**:
- *Failing the run on the first bad record*: violates US2/FR-016; rejected.
- *A structured (JSON) report only*: less readable for organizers; a Markdown
  report is primary, with structure derivable if ever needed.

## R13. Concurrency / serialization

**Decision**: The generation workflow runs with a GitHub Actions concurrency
group so only one generation runs at a time; the database write path is
serialized accordingly.

**Rationale**: Constitution III requires serialized data-writing code; a single
SQLite file committed to the repo must not be written concurrently. One
generation at a time keeps the source of truth consistent.

**Alternatives considered**:
- *Allowing parallel generations*: risks SQLite write contention and inconsistent
  packages; rejected.

## R14. Testing strategy

**Decision**: `pytest` with three layers — unit (escaping, sorting, report,
images), contract (DB schema/migrations, package layout, compile command), and
integration (end-to-end: configure conference → process invented submissions →
generate → compile → verify the PDF and report). All run locally without GitHub.

**Rationale**: The constitution requires every business rule tested with an edge
case and an end-to-end test with invented participants and a compile. Local
runnability (Development Workflow) makes the suite runnable in CI and on a
contributor's machine.

**Alternatives considered**:
- *CI-only tests*: slows iteration and violates local-runnability; rejected.
- *Manual verification only*: insufficient for the "never fails" and
  "determinism" guarantees; rejected.