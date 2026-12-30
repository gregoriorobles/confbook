<!--
SYNC IMPACT REPORT (temporary scratch material — remove before committing)
=========================================================================
Version change: none (unfilled template scaffold) -> 1.0.0 (initial ratification)
Bump rationale: first adoption of the constitution; user-specified initial
version 1.0.0. No prior project-specific values existed to preserve.

Modified principles: none (all principle sections newly instantiated)
  - [PRINCIPLE_1_NAME]    -> I. Everything Lives on GitHub
  - [PRINCIPLE_2_NAME]    -> II. Data Always Comes In Through Forms
  - [PRINCIPLE_3_NAME]    -> III. SQLite Is the Single Source of Truth
  - [PRINCIPLE_4_NAME]    -> IV. GitHub Identity and Permissions
  - [PRINCIPLE_5_NAME]    -> V. Reusable Data
  - (extended beyond the 5 template slots per user instruction)
  - VI. Public Means Public
  - VII. All Input Is Hostile
  - VIII. LaTeX That Compiles First Time

Added sections:
  - Additional Constraints (browsers, mobile/keyboard accessibility,
    language, license)
  - Development Workflow (spec-first, tested business rules, end-to-end
    test, local runnability, simplicity)
  - Governance rules (precedence, amendment procedure, versioning policy,
    compliance review)

Removed sections: none

Deferred items / TODOs: none. No placeholders intentionally left.
-->

# ConfBook Generator Constitution

## Core Principles

### I. Everything Lives on GitHub

Non-negotiable rules:

- The user interface MUST be delivered as a set of static pages served by
  GitHub Pages.
- Code that writes data MUST run only in GitHub Actions.
- The project MUST NOT depend on any server or external service other than
  GitHub.
- Pages MUST NOT load third-party resources and MUST NOT contain a token or
  any other secret.
- Anyone MUST be able to set up their own instance by copying the repository
  and following the README.

Rationale: GitHub alone provides hosting, automation and identity, which
removes infrastructure, secret management and lock-in from the project.

### II. Data Always Comes In Through Forms

Non-negotiable rules:

- All participant data MUST enter the system through web forms.
- A filled-in form MUST open a pre-filled GitHub issue for the participant to
  confirm, and the interface MUST make clear that a submission is not complete
  until the issue is confirmed.
- Nobody MUST edit data files by hand, including administrators configuring a
  conference; configuration MUST also go through forms.
- If a submission does not fit in the URL, the user MUST be told and offered
  another way; data MUST NOT be silently truncated.
- Every submission MUST receive a reply in its issue: either accepted, or
  rejected with the errors explained.

Rationale: the issue is the reviewable, attributable audit record of every
change, so nothing may enter or bypass it silently.

### III. SQLite Is the Single Source of Truth

Non-negotiable rules:

- The single source of truth MUST be a SQLite database, a public file versioned
  in the repository.
- Only a GitHub Actions workflow MUST write to it, and writes MUST be
  serialized so exactly one run proceeds at a time; simultaneous submissions
  MUST NOT lose data or leave any submission unprocessed.
- Processing the same issue twice MUST produce the same result (idempotency).
- The schema MUST be versioned, and every schema change MUST ship with a tested
  migration.

Rationale: one committed, serialized, idempotent writer removes lost updates
and schema drift from a system with no server database.

### IV. GitHub Identity and Permissions

Non-negotiable rules:

- The author of an issue MUST own the data it carries: only that author or an
  administrator MUST be able to modify or delete it.
- Administrators MUST be exactly those with write access to the repository.
- Permissions MUST be checked in the workflow and MUST NOT be enforced only in
  the page.

Rationale: GitHub's own access model is the permission system, and enforcement
must live where it cannot be bypassed by a crafted page.

### V. Reusable Data

Non-negotiable rules:

- A person's profile MUST be stored separately from their answers for each
  conference.
- When someone registers for another conference, the form MUST load their
  profile for them to review and confirm.
- Changing a profile MUST NOT alter past participations.

Rationale: separating durable identity from per-event answers cuts retyping
while keeping historical records immutable.

### VI. Public Means Public

Non-negotiable rules:

- Before submitting, the form MUST prominently warn that the data and the issue
  will be public on the Internet, will remain in the git history, and may be
  copied in ways that cannot be undone.
- Submitting MUST require ticking a checkbox that is unticked by default, and
  the date and the accepted text MUST be recorded.
- The system MUST request only data people would publish on their own website:
  never private email, phone number, identity documents, health data or
  allergies. Nationality and photo MUST always be optional.
- A documented and tested procedure MUST exist to remove a person from the
  database, the issues, the generated files and the git history.
- Tests MUST use invented data only.

Rationale: consent must be informed and recorded, and removal must actually be
possible in a system whose storage is permanent.

### VII. All Input Is Hostile

Non-negotiable rules:

- Workflows MUST run with minimal permissions and MUST NOT insert issue text
  into a shell command or a workflow expression.
- The workflow MUST validate everything again; client-side validation MUST NOT
  be relied on.
- SQL MUST be parameterised, and text MUST be escaped when generating HTML or
  LaTeX.
- No participant text MUST be able to execute LaTeX commands.
- Photos MUST be checked, resized and stripped of metadata.

Rationale: issue bodies are untrusted input, so every field must be treated as
an attack and validated and escaped at the trust boundary.

### VIII. LaTeX That Compiles First Time

Non-negotiable rules:

- The administrator MUST receive a self-contained zip with the .tex files, the
  images and the compile command, plus the PDF.
- The book MUST compile with a single command on a full TeX Live installation,
  offline, without shell-escape and without fonts from outside TeX Live.
- Content MUST be separate from design; the .tex MUST be editable by hand; and
  the same data MUST always produce the same source files.
- Names in any script MUST be rendered correctly.
- Missing or faulty data MUST NOT prevent the book from being generated; it
  MUST be listed in an issues report.

Rationale: the deliverable is a book the administrator can compile and adjust
without expert intervention, deterministically.

## Additional Constraints

- The interface MUST work in current versions of Firefox, Chrome and Safari.
- Forms MUST be usable on a mobile phone and with the keyboard alone, meeting
  WCAG 2.2 AA.
- The interface MUST be in English, and interface text MUST be kept separate
  from code.
- The project MUST be licensed under the GNU GPL version 3 or later.

## Development Workflow

- Every visible change MUST start in the specification.
- Every business rule MUST have an automated test that includes an edge case.
- An end-to-end test MUST configure a conference, process submissions from
  invented participants, generate the zip and compile it.
- All logic MUST be runnable and testable locally, without GitHub.
- The simplest solution that meets the specification MUST be chosen.

## Governance

- This constitution supersedes any plan; where a plan conflicts with a
  principle, the plan MUST be changed.
- Amendments MUST be justified in writing and MUST be committed on their own
  commit, separate from any other change.
- This constitution uses semantic versioning: MAJOR for backward-incompatible
  principle removals or redefinitions, MINOR for a new principle or section or
  materially expanded guidance, PATCH for clarifications and non-semantic
  refinements.
- Every plan MUST check compliance with all eight principles before
  implementation, and any deviation MUST be justified in the plan itself.
- Compliance review happens at every plan and review: reviewers MUST verify
  each touched requirement against the principles above.

**Version**: 1.0.0 | **Ratified**: 2026-12-28 | **Last Amended**: 2026-12-28