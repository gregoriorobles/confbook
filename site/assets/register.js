/* Registration page logic (contracts/pages.md). All display text comes
 * from STRINGS (site/assets/strings.js, FR-021) — this file contains no
 * user-facing literals. Client-side checks are UX only; the processing
 * workflow re-validates everything (constitution VII).
 */
"use strict";

(() => {
  const form = document.getElementById("register-form");
  const errorSummary = document.getElementById("error-summary");
  const errorList = document.getElementById("error-list");
  const confirmation = document.getElementById("confirmation");
  const confirmationLink = document.getElementById("confirmation-link");
  const doesNotFit = document.getElementById("does-not-fit");
  const manualIssueLink = document.getElementById("manual-issue-link");
  const snapshotNotice = document.getElementById("snapshot-notice");
  const prefillNotice = document.getElementById("prefill-notice");
  const conferenceCard = document.getElementById("conference-card");
  const conferenceFields = document.getElementById("conference-fields");
  const draftBanner = document.getElementById("draft-banner");
  const destinationRepo = document.getElementById("destination-repo");

  const PROFILE_FIELDS = [
    "github_username", "primary_given_name", "primary_surname",
    "other_name_variants", "email", "affiliation", "bio", "nationality",
    "photo_url",
  ];

  let snapshot = null;
  let countries = [];
  let fieldDefinitions = [];

  async function loadJson(path) {
    const response = await fetch(path, { cache: "no-cache" });
    if (!response.ok) throw new Error(`HTTP ${response.status} for ${path}`);
    return response.json();
  }

  function elementFor(id) {
    return document.getElementById(id);
  }

  function collectValues() {
    const values = {};
    for (const name of PROFILE_FIELDS) {
      const element = elementFor(name);
      values[name] = element ? element.value : "";
    }
    for (const definition of fieldDefinitions) {
      const element = elementFor(`answer:${definition.id}`);
      values[`answer:${definition.id}`] = element ? element.value : "";
    }
    values.consent = elementFor("consent").checked;
    return values;
  }

  function applyValues(values) {
    for (const [name, value] of Object.entries(values || {})) {
      if (name === "consent") {
        elementFor("consent").checked = Boolean(value);
        continue;
      }
      const element = elementFor(name);
      if (element) {
        element.value = value === null || value === undefined ? "" : value;
      }
    }
  }

  /* Conference questions come from the snapshot's field definitions — their
   * labels are conference DATA, not interface text (FR-021 governs the
   * interface text, which stays in STRINGS). */
  function renderConferenceFields() {
    conferenceFields.textContent = "";
    if (!fieldDefinitions.length) {
      conferenceCard.hidden = true;
      return;
    }
    conferenceCard.hidden = false;
    for (const definition of fieldDefinitions) {
      const id = `answer:${definition.id}`;
      const wrapper = document.createElement("div");
      wrapper.className = "field";

      const label = document.createElement("label");
      label.htmlFor = id;
      label.textContent =
        String(definition.label) +
        (definition.required ? STRINGS.requiredMarker : "");

      let input;
      if (definition.type === "choice" && Array.isArray(definition.choices)) {
        input = document.createElement("select");
        const placeholder = document.createElement("option");
        placeholder.value = "";
        placeholder.textContent = STRINGS.choicePlaceholder;
        input.appendChild(placeholder);
        for (const choice of definition.choices) {
          const option = document.createElement("option");
          option.value = choice;
          option.textContent = choice;
          input.appendChild(option);
        }
      } else if (definition.type === "link") {
        input = document.createElement("input");
        input.type = "url";
        input.inputMode = "url";
      } else {
        input = document.createElement("textarea");
        input.rows = 3;
      }
      input.id = id;
      input.name = id;
      if (definition.required) input.required = true;
      if (typeof definition.max_length === "number") {
        input.maxLength = definition.max_length;
      }
      input.setAttribute("aria-describedby", `err-${id}`);

      const error = document.createElement("p");
      error.className = "field-error";
      error.id = `err-${id}`;
      error.hidden = true;

      wrapper.appendChild(label);
      wrapper.appendChild(input);
      wrapper.appendChild(error);
      conferenceFields.appendChild(wrapper);
    }
  }

  /* Pre-fill from the committed public snapshot (FR-015). Pre-filled values
   * are a convenience for review — everything stays editable, and nothing
   * is submitted without the participant pressing Submit and confirming. */
  function prefillFromSnapshot(username) {
    if (!snapshot || !snapshot.profiles) return;
    const profile = snapshot.profiles[String(username).trim().toLowerCase()];
    if (!profile) {
      prefillNotice.hidden = true;
      return;
    }
    const mapping = {
      primary_given_name: profile.primary_given_name,
      primary_surname: profile.primary_surname,
      other_name_variants: (profile.other_name_variants || []).join(", "),
      email: profile.email,
      affiliation: profile.affiliation,
      bio: profile.bio,
      nationality: profile.nationality,
    };
    for (const [name, value] of Object.entries(mapping)) {
      const element = elementFor(name);
      if (element && value) element.value = value;
    }
    prefillNotice.hidden = false;
  }

  function showFieldErrors(errors) {
    document.querySelectorAll(".field-error").forEach((element) => {
      element.hidden = true;
      element.textContent = "";
    });
    document.querySelectorAll(".invalid").forEach((element) => {
      element.classList.remove("invalid");
    });
    errorList.textContent = "";
    const names = Object.keys(errors);
    if (!names.length) {
      errorSummary.hidden = true;
      return null;
    }
    errorSummary.hidden = false;
    let firstInvalid = null;
    for (const name of names) {
      const errorElement =
        elementFor(name === "consent" ? "err-consent" : `err-${name}`);
      if (errorElement) {
        errorElement.textContent = errors[name];
        errorElement.hidden = false;
      }
      const item = document.createElement("li");
      item.textContent = errors[name];
      errorList.appendChild(item);
      const input = elementFor(name === "consent" ? "consent" : name);
      if (input) {
        if (!firstInvalid) firstInvalid = input;
        const field = input.closest(".field") || input.closest(".consent");
        if (field) field.classList.add("invalid");
      }
    }
    return firstInvalid;
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    doesNotFit.hidden = true;

    const values = collectValues();
    const errors = ConfBookForm.validateProfileValues(values, countries);
    Object.assign(errors, ConfBookForm.validateAnswers(values, fieldDefinitions));
    if (!values.consent) {
      errors.consent = STRINGS.errors.consentRequired;
    }

    const firstInvalid = showFieldErrors(errors);
    if (firstInvalid) {
      firstInvalid.focus();
      return;
    }

    const payload = ConfBookForm.buildParticipantPayload(
      values, fieldDefinitions, snapshot
    );

    const summaryLines = [STRINGS.summaryIntro];
    summaryLines.push(
      STRINGS.summaryParticipant.replace("{username}", payload.github_username)
    );
    if (snapshot && snapshot.active_conference) {
      summaryLines.push(
        STRINGS.summaryConference
          .replace("{title}", snapshot.active_conference.title || "")
          .replace("{edition}", snapshot.active_conference.edition_label || "")
      );
    }
    const body = ConfBookForm.buildBody(summaryLines, payload);

    /* FR-012: over the cap → block, explain, offer the alternative.
     * Never silently truncate. */
    if (ConfBookForm.encodedBodyLength(body) > ConfBookForm.BODY_CHAR_LIMIT) {
      errorSummary.hidden = true;
      const coords = ConfBookForm.repoCoordinates();
      manualIssueLink.href =
        `https://github.com/${coords.owner}/${coords.repo}` +
        `/issues/new?labels=submission`;
      ConfBookForm.showDoesNotFit(
        payload, ConfBookForm.answerLabelsFor(fieldDefinitions));
      doesNotFit.hidden = false;
      doesNotFit.scrollIntoView({ block: "start" });
      return;
    }

    const title = STRINGS.issueTitle.replace(
      "{username}", payload.github_username
    );
    const url = ConfBookForm.buildIssueUrl(title, body, ["submission"]);
    confirmationLink.href = url;
    confirmation.hidden = false;
    window.open(url, "_blank", "noopener");
    ConfBookForm.clearDraft();
    confirmation.scrollIntoView({ block: "start" });
  });

  async function init() {
    ConfBookForm.applyStrings(document);

    const coords = ConfBookForm.repoCoordinates();
    destinationRepo.textContent = `${coords.owner}/${coords.repo}`;

    try {
      countries = await loadJson("assets/countries.json");
      const datalist = elementFor("countries-list");
      datalist.textContent = "";
      for (const country of countries) {
        const option = document.createElement("option");
        option.value = country;
        datalist.appendChild(option);
      }
    } catch (_) {
      /* Nationality check degrades to shape-only client-side; the server
       * still validates against the committed list. */
    }

    try {
      snapshot = await loadJson("data/confbook.json");
      if (snapshot && snapshot.active_conference &&
          Array.isArray(snapshot.active_conference.field_definitions)) {
        fieldDefinitions = snapshot.active_conference.field_definitions;
        renderConferenceFields();
      }
    } catch (_) {
      /* Graceful degradation (contracts/pages.md): the form still works;
       * pre-fill and conference questions may be missing. */
      snapshotNotice.hidden = false;
    }

    /* Draft restore (edge case: slow or interrupted connection). */
    const draft = ConfBookForm.loadDraft();
    if (draft) {
      draftBanner.hidden = false;
      elementFor("draft-restore").addEventListener("click", () => {
        applyValues(draft);
        draftBanner.hidden = true;
      });
      elementFor("draft-discard").addEventListener("click", () => {
        ConfBookForm.clearDraft();
        draftBanner.hidden = true;
      });
    }

    form.addEventListener("input", () => {
      if (!confirmation.hidden) return;  // no re-drafting after success
      ConfBookForm.saveDraft(collectValues());
    });

    const usernameInput = elementFor("github_username");
    usernameInput.addEventListener("change", () => {
      prefillFromSnapshot(usernameInput.value);
    });
    usernameInput.addEventListener("blur", () => {
      prefillFromSnapshot(usernameInput.value);
    });
  }

  document.addEventListener("DOMContentLoaded", init);
})();