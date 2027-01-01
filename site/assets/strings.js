/* ConfBook interface texts — feature 002 (FR-021).
 *
 * Every user-visible string on the registration and setup pages lives here;
 * the page scripts contain no hard-coded display text (enforced by
 * tests/contract/test_strings_separation.py). Elements pull their text via
 * data-string / data-string-placeholder attributes (form-core.js).
 *
 * First-party only (constitution I): no third-party resources, no build
 * step. Plain script; defines the global STRINGS.
 */
"use strict";

const STRINGS = {
  /* Repository coordinates used when the page is NOT served from
   * <owner>.github.io/<repo>/ (local development, custom domains) —
   * research.md R13. The form always shows the issue destination it will
   * open, so the fallback is transparent, never magical. */
  fallbackRepo: { owner: "gregoriorobles", repo: "confbook" },

  /* The public-data warning (FR-004, constitution VI). This exact text is
   * what gets recorded as consent.text (FR-005, SC-004) — do not reword it
   * without updating tests/fixtures/issue-accepted.json. */
  publicDataWarning:
    "Everything you enter — your name, affiliation, biography, answers and " +
    "any photo URL — together with the confirmation issue itself, will be " +
    "publicly visible on the Internet. Public means public: the data will " +
    "remain in the project's history and may be copied or reused in ways " +
    "that cannot be undone. Do not enter anything you do not want the whole " +
    "world to see.",

  consentLabel:
    "I have read the notice above and understand that my submission and its " +
    "confirmation issue will be public and may remain in the project's " +
    "history.",

  pageTitle: "Register your participation",
  pageLede:
    "Enter your data once, confirm it by closing your issue, and it becomes " +
    "part of the conference book.",
  formLegend: "Your data",
  conferenceHeading: "Conference questions",
  consentHeading: "Consent",

  labels: {
    githubUsername: "GitHub username",
    givenName: "Given name",
    surname: "Surname",
    nameVariants: "Other name variants",
    email: "Email",
    affiliation: "Affiliation",
    bio: "Biography",
    nationality: "Nationality",
    photoUrl: "Photo URL",
    submit: "Open my submission issue",
  },

  hints: {
    githubUsername:
      "Your submission is confirmed by closing an issue opened from your own " +
      "account.",
    nameVariants: "Alternate spellings or scripts, separated by commas.",
    email: "Optional. Checked for shape only — it stays in the public record.",
    nationality: "Optional. Choose from the recognised list, or leave empty.",
    photoUrl:
      "Optional. A public http(s) image URL. It is fetched once, checked, " +
      "cleaned of metadata, and a copy is stored.",
    optional: "(optional)",
  },

  notices: {
    snapshotUnavailable:
      "The conference data snapshot could not be loaded. The form still " +
      "works, but pre-fill and the conference questions may be missing — " +
      "ask an administrator to regenerate site/data/confbook.json.",
    profilePreFilled:
      "We found your public profile — please check the pre-filled values; " +
      "everything stays editable.",
    issueDestination: "Issue will be opened in:",
  },

  errors: {
    usernameRequired: "GitHub username is required.",
    usernameShape:
      "GitHub usernames use letters, numbers and single hyphens " +
      "(1–39 characters, not starting or ending with a hyphen).",
    givenNameRequired: "Given name is required.",
    surnameRequired: "Surname is required.",
    affiliationRequired: "Affiliation is required.",
    emailShape: "That email address does not look valid.",
    nationalityUnknown:
      "That nationality is not on the recognised list — leave it empty if " +
      "unsure.",
    photoUrlShape: "The photo URL must start with http:// or https://.",
    answerRequired: "This answer is required.",
    choiceInvalid: "Choose one of the listed options.",
    consentRequired:
      "You must accept the public-data notice before submitting.",
    fixErrors: "Please fix the following and try again:",
    answerTooLong:
      "This answer is over the limit ({max} characters; you have {length}).",
  },

  /* Issue title + human-readable summary templates ({…} filled at submit). */
  issueTitle: "[submission] {username}",
  summaryIntro: "Submitted through the ConfBook registration form.",
  summaryParticipant: "- Participant: {username}",
  summaryConference: "- Conference: {title} ({edition})",

  skipLink: "Skip to main content",
  footer: "ConfBook · conference book generation · GNU GPL v3 or later.",
  requiredMarker: " *",
  choicePlaceholder: "—",

  confirmation: {
    heading: "Your submission is open — one step left",
    body:
      "A new GitHub issue has been opened with your data. It is not complete " +
      "until you confirm it: sign in as yourself, review the issue, and " +
      "close it. The outcome arrives as a comment on that issue.",
    openIssue: "Open the issue now",
    closeReminder:
      "Close the issue to confirm. Until you do, nothing is stored.",
    notComplete:
      "Reminder: a submission is not complete until its author closes the " +
      "issue.",
  },

  doesNotFit: {
    heading: "Your submission does not fit",
    body:
      "Pre-filled GitHub issue URLs have a size limit. Your data is too " +
      "large — nothing has been truncated or sent. Shorten the largest " +
      "fields ({fields}) and try again, or open a minimal issue manually.",
    bodyGeneric:
      "Pre-filled GitHub issue URLs have a size limit. Your data is too " +
      "large — nothing has been truncated or sent. Shorten the longest " +
      "entries and try again, or open a minimal issue manually.",
    manualLink: "Open a minimal issue manually instead",
    /* Human-readable names for the does-not-fit panel (FR-012: the panel
     * must name the large fields). Payload paths map to display names. */
    fieldNames: {
      primary_given_name: "given name",
      primary_surname: "surname",
      other_name_variants: "name variants",
      email: "email",
      affiliation: "affiliation",
      bio: "biography",
      nationality: "nationality",
      photo_url: "photo URL",
    },
    conferenceNames: {
      title: "conference title",
      edition_label: "edition",
      start_date: "start date",
      end_date: "end date",
      design_slug: "design",
    },
    definitionName: 'field definition "{label}"',
  },

  draft: {
    prompt: "A partially filled form from an earlier visit was found.",
    restore: "Restore it",
    discard: "Discard it",
  },

  // Issue body template (contracts/submission-payload.md): human-readable
  // summary + one fenced payload + confirmation instructions. The fence tag
  // itself is wire format and stays in form-core.js.
  issue: {
    heading: "## ConfBook submission",
    payloadLabel: "Machine-readable payload:",
    confirm:
      "> **Confirming this submission:** close this issue to confirm. The\n" +
      "> submission is not complete until its author has closed the issue;\n" +
      "> the outcome arrives as a comment on this issue.",
  },

  configure: {
    pageTitle: "Configure the conference",
    pageLede:
      "Organizer setup form for the book of abstracts. A completed form " +
      "opens a pre-filled issue; closing the issue applies the configuration.",
    permissionNote:
      "Only repository maintainers with write access can apply a " +
      "configuration. Submissions from other accounts are rejected " +
      "automatically, with an explanatory comment on the issue.",
    prefillNotice:
      "Pre-filled from the currently active conference configuration. " +
      "Everything stays editable — nothing is submitted without your " +
      "confirmation.",
    formLegend: "Conference details",
    designLegend: "Book design",
    definitionsLegend: "Participant questions",
    activateLegend: "Activation",
    labels: {
      title: "Conference title",
      editionLabel: "Edition label",
      startDate: "Start date",
      endDate: "End date",
      venue: "Venue",
      organizers: "Organizers",
      forewordText: "Foreword text",
      introText: "Introduction text",
      design: "Design",
      activate: "Make this the active conference",
      addField: "Add question",
      remove: "Remove",
      moveUp: "Move up",
      moveDown: "Move down",
      fieldId: "Field id",
      fieldLabel: "Question label",
      fieldType: "Answer type",
      fieldChoices: "Choices (comma-separated)",
      fieldRequired: "Required",
    },
    hints: {
      dates:
        "Both dates are required and the end date must not precede the " +
        "start date.",
      choices: "Comma-separated options for a choice question.",
      fieldId:
        "Stable identifier used to store answers (lowercase letters, " +
        "digits and underscores; must start with a letter).",
    },
    definitionsNote:
      "Changing these questions does not affect entries that were " +
      "already accepted — their answers are stored as they are.",
    errors: {
      titleRequired: "The conference title is required.",
      editionRequired: "The edition label is required.",
      datesInvalid: "Dates must be written as YYYY-MM-DD.",
      datesOrder: "The end date must not precede the start date.",
      designRequired: "Choose a book design.",
      definitionsEmpty: "Define at least one participant question.",
      duplicateId: "Field ids must be unique and non-empty.",
      fieldLabelRequired: "Every question needs a label.",
      choicesRequired: "A choice question needs at least one option.",
      idInvalid:
        "Field ids must start with a lowercase letter and contain only " +
        "lowercase letters, digits and underscores.",
    },
    previewHeading: "Preview — how participants will see the questions",
    previewEmpty: "No questions defined yet.",
    issueTitle: "[conference-setup] {title}",
    summaryChange:
      "- Change the conference configuration for {title} ({edition}).",
    summaryNew: "- New conference configuration: {title} ({edition}).",
    dataUnavailable:
      "Conference data is not available on this site yet. Ask a " +
      "maintainer to run the export workflow, then reload this page.",
  },
  backLink: "← Back to the ConfBook overview",
};