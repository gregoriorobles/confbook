/* ConfBook form core — shared logic for the registration and setup pages
 * (contracts/pages.md). No display text lives here: every string comes from
 * STRINGS (site/assets/strings.js, FR-021).
 *
 * First-party only (constitution I): vanilla JS, no build step, no
 * third-party resources, no secrets. Client-side checks are UX only — the
 * processing workflow re-validates everything (constitution VII).
 */
"use strict";

const ConfBookForm = (() => {
  /* FR-012: the percent-encoded issue body must stay below this many
   * characters; above it the form blocks and explains — never truncates. */
  const BODY_CHAR_LIMIT = 7500;

  const DRAFT_KEY = "confbo...t-v1";

  const USERNAME_RE = /^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$/;
  const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
  const URL_RE = /^https?:\/\/\S+$/i;

  /* --- Repository coordinates (research.md R13) ------------------------- */

  function repoCoordinates() {
    const host = window.location.hostname;
    const segments = window.location.pathname.split("/").filter(Boolean);
    if (host.endsWith(".github.io") && segments.length >= 1) {
      return { owner: host.split(".")[0], repo: segments[0], local: false };
    }
    return { owner: STRINGS.fallbackRepo.owner,
             repo: STRINGS.fallbackRepo.repo, local: true };
  }

  function buildIssueUrl(title, body, labels) {
    const { owner, repo } = repoCoordinates();
    const query = new URLSearchParams({
      title: title,
      body: body,
      labels: labels.join(","),
    });
    return `https://github.com/${owner}/${repo}/issues/new?${query.toString()}`;
  }

  function encodedBodyLength(body) {
    return encodeURIComponent(body).length;
  }

  /* --- Issue body assembly (contracts/submission-payload.md) ------------ */

  function buildBody(summaryLines, payload) {
    return [
      "## ConfBook submission",
      "",
      ...summaryLines,
      "",
      "Machine-readable payload:",
      "",
      "```confbook-submission",
      JSON.stringify(payload, null, 2),
      "```",
      "",
      "> **Confirming this submission:** close this issue to confirm. The",
      "> submission is not complete until its author has closed the issue;",
      "> the outcome arrives as a comment on this issue.",
    ].join("\n");
  }

  /* --- Interface text application (FR-021) ------------------------------ */

  function resolveString(path) {
    return path.split(".").reduce((node, key) => {
      return node === null || node === undefined ? undefined : node[key];
    }, STRINGS);
  }

  function applyStrings(root) {
    const scope = root || document;
    scope.querySelectorAll("[data-string]").forEach((element) => {
      const value = resolveString(element.getAttribute("data-string"));
      if (typeof value === "string") element.textContent = value;
    });
    scope.querySelectorAll("[data-string-placeholder]").forEach((element) => {
      const value = resolveString(element.getAttribute("data-string-placeholder"));
      if (typeof value === "string") element.setAttribute("placeholder", value);
    });
  }

  /* --- Draft persistence (slow-connection / interrupted-visit edge case) - */

  function saveDraft(state) {
    try {
      window.localStorage.setItem(DRAFT_KEY, JSON.stringify(state));
    } catch (_) { /* private mode etc.: drafts are a convenience */ }
  }

  function loadDraft() {
    try {
      const raw = window.localStorage.getItem(DRAFT_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch (_) {
      return null;
    }
  }

  function clearDraft() {
    try {
      window.localStorage.removeItem(DRAFT_KEY);
    } catch (_) { /* ignore */ }
  }

  /* --- Client-side validation (UX only; the server re-validates) --------- */

  function validateProfileValues(values, countries) {
    const errors = {};
    const username = (values.github_username || "").trim();
    if (!username) {
      errors.github_username = STRINGS.errors.usernameRequired;
    } else if (!USERNAME_RE.test(username)) {
      errors.github_username = STRINGS.errors.usernameShape;
    }
    if (!(values.primary_given_name || "").trim()) {
      errors.primary_given_name = STRINGS.errors.givenNameRequired;
    }
    if (!(values.primary_surname || "").trim()) {
      errors.primary_surname = STRINGS.errors.surnameRequired;
    }
    if (!(values.affiliation || "").trim()) {
      errors.affiliation = STRINGS.errors.affiliationRequired;
    }
    const email = (values.email || "").trim();
    if (email && !EMAIL_RE.test(email)) {
      errors.email = STRINGS.errors.emailShape;
    }
    const nationality = (values.nationality || "").trim();
    if (nationality && Array.isArray(countries) && countries.length &&
        !countries.includes(nationality)) {
      errors.nationality = STRINGS.errors.nationalityUnknown;
    }
    const photoUrl = (values.photo_url || "").trim();
    if (photoUrl && !URL_RE.test(photoUrl)) {
      errors.photo_url = STRINGS.errors.photoUrlShape;
    }
    return errors;
  }

  function validateAnswers(values, fieldDefinitions) {
    const errors = {};
    for (const definition of fieldDefinitions || []) {
      const value = values[`answer:${definition.id}`];
      const text = value === null || value === undefined ? "" : String(value).trim();
      if (!text) {
        if (definition.required) {
          errors[`answer:${definition.id}`] = STRINGS.errors.answerRequired;
        }
        continue;
      }
      if (definition.type === "choice" && Array.isArray(definition.choices) &&
          !definition.choices.includes(text)) {
        errors[`answer:${definition.id}`] = STRINGS.errors.choiceInvalid;
      }
      const maxLength = definition.max_length;
      if (typeof maxLength === "number" && text.length > maxLength) {
        errors[`answer:${definition.id}`] =
          STRINGS.errors.answerTooLong
            .replace("{max}", String(maxLength))
            .replace("{length}", String(text.length));
      }
    }
    return errors;
  }

  /* --- Payload building (contracts/submission-payload.md) ---------------- */

  function buildParticipantPayload(values, fieldDefinitions, snapshot) {
    const conference = {};
    if (snapshot && snapshot.active_conference) {
      conference.title = snapshot.active_conference.title;
      conference.edition_label = snapshot.active_conference.edition_label;
    }
    const answers = {};
    for (const definition of fieldDefinitions || []) {
      const value = values[`answer:${definition.id}`];
      if (value !== null && value !== undefined &&
          String(value).trim() !== "") {
        answers[definition.id] = String(value).trim();
      }
    }
    const variants = String(values.other_name_variants || "")
      .split(",").map((part) => part.trim()).filter(Boolean);
    return {
      kind: "participant",
      version: 1,
      conference: conference,
      github_username: (values.github_username || "").trim(),
      profile: {
        primary_surname: (values.primary_surname || "").trim(),
        primary_given_name: (values.primary_given_name || "").trim(),
        other_name_variants: variants,
        email: (values.email || "").trim() || null,
        affiliation: (values.affiliation || "").trim(),
        bio: values.bio || "",
        nationality: (values.nationality || "").trim() || null,
        photo_url: (values.photo_url || "").trim() || null,
      },
      answers: answers,
      consent: {
        text: STRINGS.publicDataWarning,
        accepted_at: new Date().toISOString(),
      },
    };
  }

  return {
    BODY_CHAR_LIMIT: BODY_CHAR_LIMIT,
    USERNAME_RE: USERNAME_RE,
    EMAIL_RE: EMAIL_RE,
    URL_RE: URL_RE,
    repoCoordinates: repoCoordinates,
    buildIssueUrl: buildIssueUrl,
    encodedBodyLength: encodedBodyLength,
    buildBody: buildBody,
    applyStrings: applyStrings,
    saveDraft: saveDraft,
    loadDraft: loadDraft,
    clearDraft: clearDraft,
    validateProfileValues: validateProfileValues,
    validateAnswers: validateAnswers,
    buildParticipantPayload: buildParticipantPayload,
  };
})();