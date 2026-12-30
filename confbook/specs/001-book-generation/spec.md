# Feature Specification: Conference Book Generation

**Feature Branch**: `001-book-generation`

**Created**: 2026-12-28

**Status**: Draft

**Input**: User description: "Conference book generation. An administrator generates the book of a conference at any time, including before the deadline to check progress, and downloads the editable sources and the PDF. The book has a cover with the conference's name, place, dates and images; the introductory text; and one entry per participant, sorted by surname, with their photo, name, affiliation, position, biography, links and, if given, the flag of their nationality. After the entries come the summary charts and lists of people that the administrator chose during setup. Each generation comes with a report of anything that needs attention, such as missing photos, unusable images, unrecognised countries or text that did not fit, naming the participant concerned. None of these problems stops the book from being generated. The administrator can change the look of the book without touching its content, and can regenerate it after late corrections. Out of scope: editing the book online, printing and distribution."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Generate and download the conference book (Priority: P1)

An administrator of a configured conference triggers generation of the book at any time — before or after the submission deadline, for example to check progress while submissions are still arriving. The system assembles the book from all currently accepted participant data: a cover with the conference's name, place, dates and images; the introductory text; one entry per participant, sorted by surname, with photo, name, affiliation, position, biography, links and, when given and recognised, the flag of their nationality; and, after the entries, the summary charts and lists of people the administrator chose during setup. The administrator downloads a self-contained package — the editable sources, the images and the compile command — together with the compiled PDF.

**Why this priority**: This is the core value of the feature: without it there is no book. Every other story builds on it, and it alone delivers a usable result.

**Independent Test**: Configure a conference and have a few invented participants' submissions accepted through the normal submission flow, then trigger generation and verify the downloaded package contains the sources, images, compile command and PDF, and that the PDF shows the cover, the introductory text, all entries in surname order, and the chosen charts and lists.

**Acceptance Scenarios**:

1. **Given** a conference with complete setup data and three accepted participants with complete data, **When** the administrator triggers generation, **Then** a package is produced containing the sources, the images, the compile command and a PDF whose cover shows the conference's name, place, dates and images, followed by the introductory text, the three entries sorted by surname, and the charts and lists chosen during setup.
2. **Given** a generated package, **When** a reviewer runs the included compile command as documented in `COMPILE.txt` on a full TeX Live installation without network access, **Then** the result is the same book as the included PDF, with no errors, without shell-escape and without fonts from outside TeX Live.
3. **Given** a participant who gave a nationality that the system recognises, **When** the book is generated, **Then** that participant's flag appears with their entry; **and given** a participant who left nationality empty, **then** no flag appears and nothing is reported about it.
4. **Given** a conference whose deadline has not passed and only some participants have been accepted, **When** the administrator generates to check progress, **Then** the book reflects exactly the currently accepted data, and generation succeeds.

---

### User Story 2 - Generation with imperfect data never fails (Priority: P2)

An administrator generates the book while some participants have missing photos, unusable image files, nationalities the system does not recognise, or text that does not fit the layout. The book is still generated in full, and a report accompanies it, naming the participant concerned for every problem found.

**Why this priority**: The administrator must be able to check progress at any time, when data is by nature incomplete; a single missing photo must never block the book. The constitution makes this non-negotiable (principle VIII).

**Independent Test**: Set up a conference with four invented participants — one without a photo, one with a corrupt or unsupported image, one with an unrecognised country, one with a biography too long for the layout — generate, and verify the book is produced and the report names exactly those four problems with the participants' names.

**Acceptance Scenarios**:

1. **Given** a participant with no photo, **When** the book is generated, **Then** their entry appears without a photo and the report lists the missing photo, naming the participant.
2. **Given** a participant whose photo file cannot be used (corrupt or unsupported), **When** the book is generated, **Then** the entry appears without that image and the report names the participant and the unusable image.
3. **Given** a participant whose nationality is not recognised, **When** the book is generated, **Then** no flag is shown for them and the report names the participant and the unrecognised country.
4. **Given** a participant whose biography or other text does not fit the layout, **When** the book is generated, **Then** the book is still produced and compiles, and the report names the participant and the text that did not fit.
5. **Given** all four problems present at once, **When** the administrator generates, **Then** the generation completes and the administrator receives the full book, the package and the report together.

---

### User Story 3 - Regenerate after late corrections (Priority: P2)

After a first generation, participants make late corrections through the normal submission flow, and the administrator regenerates. The new book reflects the corrections. Regenerating when nothing has changed produces identical sources, so the administrator can tell at a glance whether anything moved.

**Why this priority**: The deadline and late corrections mean the first book is rarely the final one; deterministic regeneration makes repeated generation safe and differences easy to spot.

**Independent Test**: Generate a book and keep the sources; trigger generation again with no data change and compare — the sources are identical. Then have one invented participant's affiliation corrected through the submission flow, regenerate, and verify the new book shows the correction and nothing else changed.

**Acceptance Scenarios**:

1. **Given** a completed generation and no subsequent data change, **When** the administrator regenerates, **Then** the sources of the new generation are identical to the previous ones.
2. **Given** an accepted correction to one participant's data after a generation, **When** the administrator regenerates, **Then** the new book reflects the correction and its content otherwise matches the previous book.
3. **Given** two generation requests issued in quick succession, **When** both are processed, **Then** each produces a consistent package and report, and neither run is lost or mixed with the other.

---

### User Story 4 - Change the look without touching the content (Priority: P3)

The administrator changes the look of the book — its design choices, kept separate from its content — and regenerates. Every participant entry, the introductory text, the cover information and the charts and lists carry the same content as before; only the appearance differs. The generated sources remain editable by hand, with content separate from design.

**Why this priority**: Conferences change their look from year to year, and the book must be restyled without re-collecting or re-entering any data. Valuable, but the book is already usable without it.

**Independent Test**: Generate a book with one design, switch to another built-in design, regenerate, and compare: all content is identical between the two books while the appearance reflects the new design; a reviewer can open the sources and edit content without breaking the compilation.

**Acceptance Scenarios**:

1. **Given** a generated book, **When** the administrator changes the design and regenerates, **Then** all entries, the introductory text, the cover information and the charts and lists contain the same information as before, and the book's appearance follows the new design.
2. **Given** the generated sources, **When** a reviewer opens them, **Then** content is separate from design and can be edited by hand without preventing the book from compiling.

---

### Edge Cases

- Generation triggered before any submission has been accepted: the book is still produced (cover, introductory text, chosen charts and lists, no entries) and the report states that no participants have been accepted yet.
- Generation triggered while the conference setup is incomplete (for example the introductory text or cover images are missing): the missing items are listed in the report and generation proceeds with what exists, per the constitution's rule that missing data never blocks generation.
- A participant with no photo: the entry appears without a photo and the problem is reported by name.
- A participant whose image file is corrupt or in an unsupported form: the image is left out, the problem is reported by name, and the entry remains.
- A participant whose country is not recognised: no flag is shown and the problem is reported by name.
- A participant whose biography or other text exceeds the available space: the book is still produced and compiles, and the overflow is reported by name.
- Participants sharing a surname: the order between them is deterministic (given name, then a stable internal identifier).
- A name or biography written in a script other than Latin (for example Arabic, Chinese, Cyrillic or Greek): it renders correctly in the PDF, with no missing glyphs or garbled text.
- A name or biography containing characters that could be read as typesetting commands: the text is treated as literal content; the book's structure and compilation are unaffected.
- A participant whose provided links are malformed: the links appear as given and the problem is listed in the report as needing attention.
- Two generation requests in quick succession: they are processed one at a time, each producing a consistent result; no run is lost.

## Requirements *(mandatory)*

### Functional Requirements

**Triggering and access**

- **FR-001**: The system MUST allow an administrator to trigger generation of the conference book at any time, including before the submission deadline and while submissions are still open.
- **FR-002**: The system MUST restrict triggering generation and downloading the generated package to administrators; participants MUST NOT be able to trigger generation or obtain the package.
- **FR-003**: The system MUST inform the administrator of the outcome of every generation request: where to obtain the package and the report when it completes, and the reason when it fails.

**Deliverables**

- **FR-004**: Every successful generation MUST produce a self-contained package containing all source files needed to rebuild the book, all images used, the exact compile command, and the compiled PDF.
- **FR-005**: The package MUST compile with a single command on a full TeX Live installation, offline, without shell-escape and without fonts from outside TeX Live, producing the same book as the included PDF.
- **FR-006**: Generation MUST be deterministic: the same setup data, the same design and the same accepted participant data MUST always produce identical source files.
- **FR-007**: The generated sources MUST be editable by hand, with the book's content kept separate from its design.

**Book content**

- **FR-008**: The book MUST begin with a cover showing the conference's name, place, dates and the cover images provided during setup.
- **FR-009**: The book MUST include the introductory text provided during setup, before the participant entries.
- **FR-010**: The book MUST contain exactly one entry per participant whose submission has been accepted for this conference, ordered by surname.
- **FR-011**: Each entry MUST show the participant's photo, name, affiliation, position, biography and links when available, and the flag of their nationality when nationality was given and is recognised.
- **FR-012**: After the participant entries, the book MUST include the summary charts and the lists of people that the administrator chose during setup.
- **FR-013**: Names, biographies and all other participant text MUST render correctly in the PDF regardless of the writing system used.
- **FR-014**: No participant-provided text MUST be able to execute typesetting commands or alter the book's structure; all participant text MUST be handled as literal content.

**Issues report**

- **FR-015**: Every generation MUST produce an issues report in which each item names the participant concerned and describes the problem, covering at least: missing photos, unusable images, unrecognised nationalities, and text that did not fit.
- **FR-016**: Missing, incomplete or unusable data MUST NOT prevent generation; the book MUST still be produced, with affected entries shown without the missing or unusable parts.
- **FR-017**: The issues report MUST belong to the same generation run as the package it accompanies, so both describe one consistent snapshot of the data.

**Data source**

- **FR-018**: Generation MUST use only accepted data from the project's single source of truth; unconfirmed submissions and hand-edited files MUST NOT contribute to the book.

**Design and regeneration**

- **FR-019**: The system MUST offer a fixed set of built-in designs, and the administrator MUST be able to change the look of the book by switching among them, independently of its content; regenerating after such a change MUST leave all content unchanged.
- **FR-020**: The administrator MUST be able to regenerate at any time, and every generation MUST reflect all data accepted at the moment it runs.

### Key Entities

- **Conference**: the event the book describes — its name, place, dates, submission deadline, introductory text, cover images, the summary charts and lists of people chosen during setup, and its built-in design.
- **Participant entry**: everything the book prints for one person at one conference — the combination of the person's profile and their accepted answers for this conference (affiliation, position, biography, links, nationality, photo). The profile is shared across conferences; the entry reflects what was accepted for this one.
- **Issues report**: the per-generation list of items needing attention; each item names the participant concerned (or the conference setup) and the problem found.
- **Generated package**: the deliverables of one generation run — the source files, the images, the compile command, the compiled PDF and the issues report.
- **Design**: one of the built-in designs shipped with the system, chosen for the conference during setup and switchable later; kept separate from its content so that either can change without affecting the other.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In 100% of completed generations, the administrator obtains all deliverables — the sources package, the PDF and the issues report — from the single generation action, with no further steps.
- **SC-002**: No generation is blocked or failed because of missing or unusable participant data: in test runs covering all four problem categories (missing photo, unusable image, unrecognised country, text that did not fit), every run produces a book and a report naming every affected participant.
- **SC-003**: 100% of issues-report items name the participant concerned, and a reviewer can confirm each reported item by finding it in that participant's book entry.
- **SC-004**: Two consecutive generations with unchanged data produce byte-identical source files, so regeneration noise is zero.
- **SC-005**: A reviewer with a standard full LaTeX installation and no network access reproduces the book PDF by running the included compile command as documented in `COMPILE.txt`, with no errors.
- **SC-006**: A verification set of participants whose names and biographies span at least five writing systems (including Latin with diacritics, Cyrillic, Greek, Arabic and Chinese/Japanese characters) renders with no missing glyphs, garbled text or broken layout.
- **SC-007**: After an accepted late correction, the next generated book reflects the correction and differs from the previous book in that correction alone.
- **SC-008**: Changing only the design and regenerating leaves the content of all entries, the introductory text, the cover information and the charts and lists unchanged, while the book's appearance changes.

## Assumptions

- **Dependencies**: this feature builds on two earlier capabilities — conference setup (name, place, dates, introductory text, cover images, deadline, and the choice of summary charts and lists) and the participant submission flow (form, issue confirmation, acceptance). It consumes only accepted data.
- **Conference cardinality**: one active conference per instance at a time; the same instance is reconfigured for the next edition and participant profiles carry over, so generation targets the single active conference with no conference-selection step.
- **Actors**: "administrator" means a person with write access to the project repository, per the constitution; the check happens where it cannot be bypassed.
- **Platform**: all processing and delivery happen on GitHub only (constitution principle I); the exact delivery channel for the package (for example, artifacts of an automated run) is a planning decision, not a specification one.
- **Book language**: the book's fixed texts (section headings, chart labels) are in English; participant content appears as submitted.
- **Sorting**: entries are ordered alphabetically by surname; equal surnames are broken by given name and then by a stable internal identifier; a name without a distinct surname is sorted by its full recorded form.
- **Incomplete setup**: if setup data is missing when generation is triggered, the missing items are listed in the issues report and generation proceeds with what exists, consistent with the constitution's rule that missing data never blocks generation.
- **Text that did not fit**: means content exceeding the space the layout allows; the generator detects it, still produces a compiling book, and reports it by participant. The exact layout fallback is a design decision for planning.
- **Charts and lists**: the book renders exactly what the administrator chose during setup; the available catalogue and the selection mechanism belong to the setup capability.
- **Design set**: the system ships a fixed set of built-in designs; the number and exact appearance of the designs is a planning decision, and the set may grow in later iterations.
- **Performance target**: generation for a conference with 100 accepted participants completes within 30 minutes of triggering (a target adjustable during planning).
- **Late corrections**: corrections reach the book only through the existing submission/correction flow; this feature adds no new editing mechanism.
- **Out of scope**: editing the book online, printing, and distribution.
- **PDF consistency**: the PDF included in the package is the compiled result of the included sources, so a reviewer can always rebuild it offline (FR-005).