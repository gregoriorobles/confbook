# Feature Specification: Participant Self-Registration Web Form

**Feature Branch**: `002-participant-web-form`

**Created**: 2027-01-01

**Status**: Draft

**Input**: User description: "En una segunda versión de confbook, lo que quiero es que sean los propios participantes los que mediante un formulario web incluyan su información personal (la que nutre la base de datos). ¿Podrías crear ese formulario de tal manera que recoja todos los datos y además compruebe que estén bien metidos?" (In a second version of ConfBook, the participants themselves should enter their personal information — the data that feeds the database — through a web form. The form must collect all the data and also check that it has been entered correctly.)

## Clarifications

### Session 2027-01-01

- Q: How does the registration form know that a visitor is a returning participant, so it can load their existing profile for review and confirmation instead of making them retype everything? → A: By GitHub username — the visitor types their username and the form loads the public profile stored under it.
- Q: Who creates the conference and defines the questions its form asks (the "field definitions") — and should building that setup capability be part of this feature? → A: Yes — a minimal administrator conference-setup form is in scope for this feature, alongside the participant registration form; configuration goes through forms and issues like all other data (constitution II).
- Q: What action counts as the participant confirming the pre-filled issue — since that confirmation is the gate between the form and the database? → A: Closing the issue themselves — the participant confirms by closing the pre-filled issue they authored; the author's close is the confirmation act, and a close by anyone else does not confirm.
- Q: Once a submission is confirmed and passes validation, does it become accepted automatically, or is there a final approval step by an administrator? → A: Automatic acceptance — confirmed + valid means accepted, with no separate administrator approval step; containment of confirmed junk relies on the confirmation gate and the documented removal procedure.
- Q: How is the optional photo delivered, given that a static page cannot upload files anywhere without a token? → A: Paste a public image URL — the form accepts an image URL, the workflow downloads it when processing the submission, validates it, and commits the processed photo to the repository; the book build itself keeps no external dependency because the photo is committed.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A participant registers their own data end to end (Priority: P1)

A prospective participant opens the conference's registration page and sees, before anything else, a prominent warning that whatever they submit will be public. They fill in the form with their personal information — name, affiliation, position, biography, links and, if they wish, nationality and photo — and answer the questions the conference asks. The form checks each field as it is filled. On submit, the system opens a pre-filled GitHub issue carrying exactly what they entered, and the page makes clear that the submission is not complete until that issue is confirmed. Once confirmed and validated, the participant's data is recorded in the database as an accepted participation and feeds the conference book. The participant receives a reply in the issue: accepted, or rejected with the errors explained.

**Why this priority**: Without this journey there is no way for participants to supply data, and everything downstream (the book) depends on manually entered data. This is the core of the second version.

**Independent Test**: An invented participant completes the form with complete, correct data, confirms the issue, and the data appears in the database as an accepted participant entry with an acceptance reply in the issue — no other capability needed.

**Acceptance Scenarios**:

1. **Given** a configured conference with submissions open, **When** a participant fills every required field correctly and submits, **Then** a pre-filled issue carrying exactly that data is opened, and the page states that the submission is incomplete until the issue is confirmed.
2. **Given** a submitted issue that the participant has confirmed and that passes all checks, **When** the system processes it, **Then** the participant's data is recorded as an accepted participation feeding the database, and the issue receives an acceptance reply.
3. **Given** a participant who has filled the form but has not yet confirmed the issue, **When** the administrator generates the book, **Then** that participant's data does not contribute to it.
4. **Given** a returning participant who already has a profile from a past conference, **When** they open the registration form and enter their GitHub username, **Then** the profile stored under that username is loaded for them to review and confirm, instead of being retyped from scratch.

---

### User Story 2 - Bad data never enters the database (Priority: P1)

A participant enters incomplete or malformed data — a missing surname, a malformed email, a nationality that is not recognised, a corrupt or unsupported photo, an answer longer than allowed. The form points out each problem immediately, on the field itself, before submission. Whatever gets through is checked again when the submission is processed: a submission that fails any check is not written to the database, and the participant receives a reply in the issue explaining every error and how to fix it, so they can correct and resubmit.

**Why this priority**: The stakeholder explicitly asked that the form check the data is entered correctly. The database feeds the book, so malformed data degrades the book; the constitution requires every input to be treated as hostile and re-validated at the point of processing.

**Independent Test**: Submit a set of deliberately flawed submissions — one per error category — and verify that each is either caught on the field or rejected with an explanation naming exactly that error, and that the database contains no malformed record afterwards.

**Acceptance Scenarios**:

1. **Given** a participant who leaves a required field empty or types a malformed email, **When** they attempt to submit, **Then** the form shows a clear error on that field and does not let the submission proceed until it is fixed.
2. **Given** a submission that passes the form's own checks but carries data the system rejects when processing it (for example an answer that fails the conference's field definitions), **When** it is processed, **Then** it is rejected with every error explained in the issue reply, and nothing is written to the database.
3. **Given** a rejected submission, **When** the participant corrects the explained errors and resubmits, **Then** the corrected submission goes through the same checks and is accepted when valid.
4. **Given** participant text containing characters that could be read as commands (typesetting or scripting), **When** it is processed and later rendered in the book, **Then** it is treated as literal content and cannot alter the record or the book's structure.

---

### User Story 3 - Consent and privacy are respected (Priority: P2)

Before submitting, every participant sees a prominent warning that their data and the issue will be public on the Internet, will remain in the project's history, and may be copied in ways that cannot be undone. Submitting requires ticking a consent checkbox that is unticked by default, and the system records the date and the accepted text. The form only asks for data a person would publish on their own website: it never asks for a private email, phone number, identity documents, health data or allergies, and nationality and photo are always optional.

**Why this priority**: The constitution makes informed consent non-negotiable, so the feature cannot ship without it; it is a distinct concern from the mechanics of collection and confirmation.

**Independent Test**: Verify the warning is shown before submission, that submitting is impossible with the checkbox unticked, that accepted submissions carry the recorded consent date and text, and that no prohibited data category is ever requested.

**Acceptance Scenarios**:

1. **Given** a participant who has not ticked the consent checkbox, **When** they attempt to submit, **Then** the system refuses; the checkbox starts unticked by default.
2. **Given** an accepted submission, **When** the record is inspected, **Then** the date and the accepted text of the consent are recorded with it.
3. **Given** the full list of form fields, **When** a reviewer checks it, **Then** no prohibited category (private email, phone number, identity documents, health data, allergies) is requested, and nationality and photo are marked optional.

---

### User Story 4 - Corrections stay in the participant's own hands (Priority: P3)

After a submission has been accepted, the participant corrects their own data by submitting the form again; the correction goes through the same validation and confirmation flow, and only one entry per person per conference exists. Only the author of a submission — or an administrator — can modify or delete the data it carries. Updating the reusable profile never alters past participations.

**Why this priority**: Valuable, especially near the deadline, but the initial registration already works without it.

**Independent Test**: Have an invented participant correct an accepted entry through the form, verify the corrected data replaces the old one after processing, and verify that a person who is neither the submission's author nor an administrator cannot modify it.

**Acceptance Scenarios**:

1. **Given** an accepted submission, **When** its author corrects a field and resubmits through the same flow, **Then** after processing the database holds the corrected data and still exactly one entry for that person at that conference.
2. **Given** a person who is neither the author of a submission nor an administrator, **When** they attempt to modify or delete the data it carries, **Then** the attempt is refused, with the permission enforced where the page cannot bypass it.
3. **Given** a participant updates their reusable profile (for example a new affiliation), **When** later conferences load it, **Then** past participations keep the data they were accepted with.

---

### User Story 5 - An administrator configures a conference through a form (Priority: P2)

An administrator — a person with write access to the project repository — configures a conference through a form rather than by editing data files: the conference's title, edition, dates, venue, organizers and front matter text, its design, and the questions the registration form should ask beyond the standard profile data (the field definitions). As with participant data, a filled-in setup form opens a pre-filled issue for confirmation, is validated again when processed, and is written to the database only when confirmed and valid. Anyone without repository write access who submits a configuration is rejected with an explanation. At most one conference is active at a time; activating one retires the previous.

**Why this priority**: Participant registration (P1) can be validated against a seeded conference, so this does not block the core journey; but without it a real conference could only exist as fixture data, and the constitution requires that configuration, like all data, goes through forms and issues.

**Independent Test**: An administrator configures an invented conference through the setup form — details plus at least one custom question — confirms the issue, and the registration form for the now-active conference asks the configured question; the same attempt by someone without repository write access is rejected with an explanation.

**Acceptance Scenarios**:

1. **Given** an administrator, **When** they complete the setup form with valid conference details and at least one custom question and confirm the resulting issue, **Then** the conference is configured and becomes the active one, and the registration form collects the configured questions.
2. **Given** a person without repository write access, **When** they submit a conference configuration, **Then** it is rejected with an explanation and no conference data changes.
3. **Given** an already-active conference, **When** an administrator activates another conference through the setup form, **Then** the previously active conference is retired, leaving exactly one active.
4. **Given** participants already accepted under the current field definitions, **When** an administrator changes the definitions, **Then** the accepted entries remain unchanged.

---

### Edge Cases

- A participant fills the form and submits but never confirms the issue: the data does not enter the database, and the interface keeps making the confirmation step visible so the state is never ambiguous.
- A submission too large to fit (issue or link limits): the participant is told and offered another way to deliver the data; nothing is silently truncated.
- Several participants submit at the same moment: submissions are processed one at a time, none is lost or left unprocessed, and processing the same issue twice produces the same result.
- The same person submits twice for the same conference: only one entry per person per conference exists; the newer submission supersedes the earlier one, with the issues keeping the audit trail.
- A visitor enters a GitHub username that is not their own (a typo, or someone else's): the confirmed issue's author must match the username the submission is keyed by, so the mismatch is rejected with an explanation instead of creating a duplicate profile or a record under another person's identity.
- A name or biography in a script other than Latin (Arabic, Chinese, Cyrillic, Greek, with or without diacritics): it is accepted, stored as given, and later renders correctly in the book.
- A photo that is corrupt, in an unsupported format, or larger than allowed: the participant is told exactly what is wrong; because the photo is optional, they can proceed without it.
- An email given but malformed: the submission is rejected with an explanation; an email absent is fine.
- A nationality that is not recognised: the form offers recognised nationalities; if the person's country is not among them they can leave it empty, and the book proceeds without a flag for them.
- A text answer exceeding its allowed length: the form enforces the limit on the field, so the overflow is caught before submission rather than after.
- A participant using a mobile phone or the keyboard alone: every field, error message, the consent checkbox and the submit action are reachable and operable without a pointing device.
- A participant on a slow or interrupted connection: what they have typed is not lost when the submission attempt fails, and they can retry.
- An administrator changes field definitions after participants have already submitted: entries already accepted under the previous definitions remain unchanged, and the change never corrupts or invalidates them.
- A participant closes their issue by accident: the close by the author is the confirmation, so the submission is processed; the participant corrects the recorded data by submitting the form again, and removal follows the documented procedure.
- A submission that is confirmed (issue closed) but fails validation: it stays rejected — the issue receives the explanation, nothing is written, and the participant corrects and resubmits through the form, which opens a new issue.
- A confirmed submission that is clearly junk: acceptance is automatic, so it is accepted like any valid submission; containment is the confirmation gate plus the documented removal procedure — the author corrects it, or an administrator removes it.
- A photo URL that is unreachable, points to a non-image, or exceeds the fetch limits: the submission is rejected with an explanation naming the problem, no photo is stored, and the participant can resubmit without the photo; a URL with any scheme other than http(s) is rejected without being fetched.

## Requirements *(mandatory)*

### Functional Requirements

**The registration form**

- **FR-001**: The system MUST provide a public web form through which any participant can enter their own personal information for the active conference, without needing an account or repository access.
- **FR-002**: The form MUST collect all data that feeds a participant record: the participant's GitHub username (their identifier, see FR-015), the person's name (primary surname, primary given name, other name variants), an optional email address, affiliation, biography, the conference-specific questions the conference defines (such as position and links), and — always optional — nationality and photo.
- **FR-003**: The form MUST NOT request a private email address, phone number, identity documents, health data or allergies; nationality and photo MUST always be optional.
- **FR-004**: Before submitting, the form MUST prominently warn that the data and the confirmation issue will be public on the Internet, will remain in the project's history, and may be copied in ways that cannot be undone.
- **FR-005**: Submitting MUST require ticking a consent checkbox that is unticked by default, and the system MUST record the date and the accepted text of the consent.

**Validation**

- **FR-006**: The form MUST check every field as it is filled and MUST present a clear, immediate error on the field for each problem: missing required value, malformed email, unrecognised nationality, unusable photo, or an answer exceeding its limit.
- **FR-007**: The system MUST validate all submitted data again when processing the submission; the form's own checks MUST NOT be the only validation, and client-side behaviour MUST NOT be relied on for correctness.
- **FR-008**: A submission MUST carry complete, well-formed data to be acceptable: at minimum the participant's surname and given name; an email, if given, MUST be well-formed; a photo, if given, MUST be a real image in a supported format.
- **FR-009**: A submission that fails validation MUST NOT be written to the database.
- **FR-010**: Every submission MUST receive a reply in its confirmation issue: either accepted, or rejected with every error explained and how to fix it.

**Submission and confirmation flow**

- **FR-011**: A filled-in form MUST open a pre-filled GitHub issue carrying the submission, and the interface MUST make clear that a submission is not complete until the issue is confirmed. Confirmation is the issue's author closing the issue; a close by anyone other than the author does not confirm.
- **FR-012**: If a submission does not fit within the available limits, the participant MUST be told and offered another way to deliver the data; data MUST NOT be silently truncated.
- **FR-013**: Only confirmed, validated submissions MUST be written to the single source of truth; acceptance is automatic — a confirmed submission that passes validation MUST be accepted without any separate administrator approval step. Writes MUST be serialized so that simultaneous submissions lose no data and leave no submission unprocessed, and processing the same issue twice MUST produce the same result.

**Reuse and ownership**

- **FR-014**: A person's profile MUST be stored separately from their answers for each conference.
- **FR-015**: The form MUST identify the participant by the GitHub username they enter: if a profile already exists under that username, the form MUST load it for the participant to review and confirm; if none exists, the submission starts a new profile under that username.
- **FR-016**: Changing a profile MUST NOT alter past participations.
- **FR-017**: A submission MUST be recorded under the profile of the GitHub account that authored its confirming issue; a mismatch between the entered username and the issue's author MUST be rejected with an explanation, so a typo cannot create a duplicate profile and nobody can submit under someone else's identity. Only the author of a submission, or an administrator, MUST be able to modify or delete the data it carries; permissions MUST be checked where a crafted page cannot bypass them.

**Safety and accessibility**

- **FR-018**: No participant-provided text MUST be able to execute commands or alter the structure of the stored record or of the generated book; all participant text MUST be handled as literal content.
- **FR-019**: Photos MUST be checked, resized and stripped of metadata before being stored.
- **FR-020**: The form MUST work in current versions of Firefox, Chrome and Safari, MUST be usable on a mobile phone and with the keyboard alone, and MUST meet WCAG 2.2 AA.
- **FR-021**: The interface MUST be in English, and interface text MUST be kept separate from the form's logic.
- **FR-022**: It MUST remain possible to remove a person from the database, the issues, the generated files and the git history through the documented, tested procedure the constitution requires.

**Conference configuration**

- **FR-023**: The system MUST provide a conference configuration form through which an administrator — a person with write access to the project repository — can set up a conference (title, edition, dates, venue, organizers, front matter text, design) and the questions the registration form asks beyond the standard profile data; administrators MUST NOT have to edit data files by hand.
- **FR-024**: A conference configuration MUST follow the same submission rules as participant data: a filled-in form opens a pre-filled issue for confirmation, the data is validated again when processed, and it is written to the database only when confirmed and valid; a configuration submitted by anyone without repository write access MUST be rejected with an explanation.
- **FR-025**: At most one conference MUST be active at a time; activating a conference MUST retire the previously active one.
- **FR-026**: Changing a conference's field definitions MUST NOT alter or invalidate participant entries already accepted under the previous definitions.

**Photo delivery**

- **FR-027**: The optional photo MUST be delivered by giving a public image URL: the form MUST check the URL's shape on the field, and the system MUST fetch the image only when processing the submission, validate it as a real image in a supported format within the size and fetch limits, and commit the processed photo to the repository so the generated book has no external dependency. Any failure — unreachable URL, a scheme other than http(s), not a real image, unsupported format, or over the limits — MUST be rejected with an explanation naming the problem; because the photo is optional, the participant can proceed without it.

### Key Entities

- **Profile**: the reusable person record shared across conferences — keyed by the person's GitHub username; name and its variants, optional email, affiliation, biography, optional photo, optional nationality. Stored once, per person.
- **Conference**: the event being configured — title, edition, dates, venue, organizers, front matter text, cover images, design choice, the field definitions it asks, and whether it is active; exactly one conference is active at a time.
- **Conference answers**: the participant's responses to the questions one specific conference asks (its field definitions). Combined with the profile they form one entry per conference.
- **Participant entry**: one accepted participation — a profile combined with the accepted answers for one conference; exactly one per person per conference; the unit the book renders.
- **Submission (confirmation issue)**: the reviewable, attributable record of one form submission — the data as entered, its author, the consent recorded with it, and the accepted/rejected reply.
- **Field definitions**: the set of questions a conference asks beyond the standard profile data; they determine what the form collects for that conference and how the answers are validated.
- **Consent record**: the date and the accepted text of the public-data warning, tied to a submission.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A first-time participant completes a full submission — form filled, issue opened and confirmed — in under 10 minutes without external help.
- **SC-002**: In a test run with one deliberately flawed submission per error category (missing required field, malformed email, unrecognised nationality, unusable photo, over-length answer), zero malformed records exist in the database afterwards, and every flawed submission was either caught on the field or rejected with an explanation.
- **SC-003**: 100% of submissions receive a reply — accepted or rejected with errors explained; no submission is left without an outcome.
- **SC-004**: 100% of accepted submissions carry the recorded consent date and accepted text, and no submission can be accepted with the consent checkbox unticked.
- **SC-005**: Fifty submissions arriving at the same time are all processed exactly once: none lost, none duplicated, none left unprocessed.
- **SC-006**: A returning participant confirms a pre-loaded profile without retyping any profile data, and updating the profile leaves every past participation unchanged.
- **SC-007**: The form is fully operable with the keyboard alone and on a mobile-sized screen, passing the project's WCAG 2.2 AA verification.
- **SC-008**: After an accepted correction by the author, the database reflects the correction and the person still has exactly one entry for that conference.
- **SC-009**: In the processing tests, 100% of accepted submissions are recorded under the profile of the GitHub account that authored the confirming issue, and every username/author mismatch is rejected with an explanation.
- **SC-010**: An administrator configures a conference — details plus at least one custom question — end to end through the setup form, after which the registration form asks the configured question; a configuration attempt by anyone without repository write access is rejected with an explanation.
- **SC-011**: In the processing tests, no participant data is written for an issue that was never closed by its author, and a close of an issue by a non-author never confirms it.
- **SC-012**: In the processing tests, a submission confirmed by its author and passing validation is accepted with no administrator action in between.
- **SC-013**: In the tests, a submission whose photo URL is unreachable, is not a real image, or exceeds the fetch limits is rejected with an explanation naming the problem and no photo is stored, and the same submission without a photo is accepted.

## Assumptions

- **Dependencies**: this feature builds on the platform mandated by the constitution: the forms are delivered as static pages, the processing that writes data runs as automated workflows, and the single source of truth is the project's committed SQLite database. It feeds the book generation of feature 001.
- **Conference cardinality**: one active conference per instance at a time (inherited from feature 001); the form targets that active conference and its field definitions.
- **Mechanics deferred to planning**: the exact way a static page opens the pre-filled issue, and the exact processing pipeline, are planning decisions; the specification fixes the observable behaviour (pre-filled issue, confirmation by the issue's author closing it, reply in the issue, serialized idempotent writes).
- **Scope of "all the data"**: the standard profile fields plus whatever the conference's field definitions ask. Anything else a future conference needs must be expressible as a field definition, not as a change to the form itself.
- **Corrections**: corrections reach the database only through this same form and confirmation flow; this feature adds no separate editing mechanism, and none is offered for hand-editing data files (constitution II).
- **Duplicates**: one entry per person per conference; a newer submission from the same author supersedes the earlier one, with the issues preserving the history.
- **Email**: the optional email asked by the form is one the participant confirms they would publish; no private contact channel is requested (constitution VI).
- **Language**: the interface is in English per the constitution; participant content is stored and rendered as submitted.
- **Actors**: "administrator" means a person with write access to the project repository, per the constitution; "participant" is any member of the public with the form's link.
- **GitHub account required**: completing a registration requires a GitHub account, because confirmation happens in an issue the participant authors (constitution II and IV); the form states this requirement up front.
- **Acceptance gate**: acceptance is automatic once a submission is confirmed and valid; there is no administrator approval step, so a deliberately confirmed junk submission is contained by the documented removal procedure rather than by review.
- **Photo URL fetch vs. constitution I**: the workflow's download of a participant-supplied image URL happens only at processing time, inside GitHub Actions, and the processed photo is committed to the repository — so the generated book and every later run depend on no external server. The fetch itself is treated as hostile input per constitution VII: restricted to http(s), bounded in size and time, and content-validated before anything is stored.
- **Out of scope**: the book generation itself (feature 001), accounts and login, registration fees, and administrator data entry on behalf of participants. Conference setup is in scope for this feature (User Story 5).