# Contract: web pages (site/)

Static pages published by the existing `pages.yml`. Vanilla HTML + JS only:
no build step, no framework, no third-party resources, no tokens or secrets
(constitution I). All display text comes from `site/assets/strings.js`
(FR-021); logic lives in `site/assets/form-core.js` + per-page scripts.

## Shared page rules

- Semantic HTML matching the existing pages' pattern (`site/index.html`,
  `site/generate.html`): skip link, `aria-labelledby` on the main region,
  one `<h1>`.
- Accessibility target: WCAG 2.2 AA (FR-020) — every input has a visible
  `<label for>`; errors are announced in an `aria-live="polite"` summary and
  linked from each field via `aria-describedby`; focus moves to the first
  invalid field on submit; full keyboard operability; sufficient contrast
  via `style.css`.
- Responsive: usable on mobile viewports (single-column form layout).
- **Public-data warning (FR-004/FR-005, constitution VI)**: on `register.html`
  a prominent warning block states that everything entered becomes publicly
  visible, appears **before** any input is enabled for editing, and the
  consent checkbox is unticked by default. Submission is blocked until it is
  ticked. The exact warning text (also stored as `consent.text`) lives in
  `strings.js`.
- **Draft persistence**: form state is saved to `localStorage` on every
  change and offered for restoration after a reload/interruption (spec edge
  case: slow connection); cleared after a successfully opened issue.
- **Issue destination transparency**: before opening, the page shows the
  target repository URL derived from `location` (R13) with the configured
  fallback.

## register.html — participant registration (US1–US4)

Flow:

1. On load: fetch `data/confbook.json` (the committed snapshot, R6). If it
   is missing or stale, the form still works — fields render from a
   documented default field set and pre-fill is simply unavailable (the
   participant is told so).
2. Username field: on a confirmed (blur/change) entry, look the username up
   in the snapshot; if found, pre-fill surname, given name, affiliation,
   bio, email, nationality, photo for **review** (FR-015). Pre-filled values
   are always editable; nothing is submitted without the participant
   pressing Submit and confirming the issue.
3. Dynamic conference fields: rendered from
   `active_conference.field_definitions` — `text` ⇒ input/textarea with
   `maxlength`, `link` ⇒ url input, `choice` ⇒ select/radio from `choices`.
   Required flags enforced client-side (UX only).
4. Nationality: datalist/select fed by `assets/countries.json` (R9); empty
   allowed; unknown value blocked client-side and re-checked server-side.
5. Photo: optional URL field; client checks only the http(s) shape and
   length (the real validation happens in processing, FR-027).
6. On Submit:
   a. run full client validation; on failure show the error summary and
      focus the first invalid field — nothing is opened;
   b. build the payload per `contracts/submission-payload.md`, measure the
      encoded body; if over the 7,500-char cap, show the "does not fit"
      explanation naming the largest fields and the manual-issue fallback —
      **never truncate** (FR-012);
   c. record `consent.text` + `consent.accepted_at` (now, ISO 8601);
   d. open the pre-filled issue URL in a new tab and show the confirmation
      panel: "Your submission is the opened issue. It is **not complete
      until you close it** — sign in as <you>, review, and close the issue
      to confirm" (constitution II), plus a link to the issue and a status
      note that the result arrives as a comment on that issue.

## configure.html — conference setup (US5, administrator)

Same shared rules, plus:

- Header states this page is for conference administrators and that
  submissions are only accepted from repository writers (the check happens
  server-side, R5 — the page says so plainly, it does not try to enforce it).
- Field-definition editor: add/remove/reorder fields; per field: id
  (unique, `^[a-z][a-z0-9_]*$`), label, type (text/link/choice), required,
  choices (when type = choice). Client enforces: non-empty list, unique ids,
  valid types, non-empty choices for choice fields.
- Dates: ISO input, end ≥ start enforced.
- On Submit: identical build → measure → open flow as `register.html`,
  label `conference-setup`, title `[conference-setup] …`.
- A notice that changing field definitions does not affect already accepted
  entries (FR-026).

## index.html — overview (updated)

Landing page listing the three actions (register, configure, generate) with
one-line descriptions and the same public-data note. No logic.

## assets/countries.json

Static list of recognised nationality names (R9):
`["Afghanistan", "Albania", …]` — ISO 3166-1 short names, sorted. Committed
data file; the page fetches it same-origin. Server-side validation reads the
same file (single source for the list).

## assets/strings.js

Every display string, including: warning text (verbatim source of
`consent.text`), error messages per validation rule, "does not fit"
explanation, confirmation instructions, fallback `{owner, repo}` coordinates.
No string may be hard-coded in page scripts (testable by a contract test
that greps the scripts for literal user-facing text patterns).