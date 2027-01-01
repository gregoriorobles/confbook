/* Conference setup page logic (feature 002, US5, task T033).
 * All display text comes from STRINGS (site/assets/strings.js, FR-021) —
 * this file contains no user-facing literals. Client-side checks are UX
 * only; the processing workflow re-validates everything and enforces the
 * write-access gate (constitution VII, FR-019).
 */
"use strict";

(() => {
  const form = document.getElementById("configure-form");
  const errorSummary = document.getElementById("error-summary");
  const errorList = document.getElementById("error-list");
  const confirmation = document.getElementById("confirmation");
  const confirmationLink = document.getElementById("confirmation-link");
  const doesNotFit = document.getElementById("does-not-fit");
  const manualIssueLink = document.getElementById("manual-issue-link");
  const dataUnavailable = document.getElementById("data-unavailable");
  const prefillNotice = document.getElementById("prefill-notice");
  const destinationRepo = document.getElementById("destination-repo");
  const definitionsContainer = document.getElementById("definitions");
  const addDefinitionButton = document.getElementById("add-definition");
  const previewContainer = document.getElementById("preview");
  const designSelect = document.getElementById("design_slug");

  const FIELD_ID_RE = /^[a-z][a-z0-9_]*$/;
  const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

  let snapshot = null;
  let prefilled = false;
  let definitions = [];

  async function loadJson(path) {
    const response = await fetch(path, { cache: "no-cache" });
    if (!response.ok) throw new Error(`HTTP ${response.status} for ${path}`);
    return response.json();
  }

  function elementFor(id) {
    return document.getElementById(id);
  }

  function slugify(text) {
    return String(text).toLowerCase().trim()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "");
  }

  /* ------------------------------------------------------------------ */
  /* Field-definition editor                                            */

  function addDefinition(definition) {
    definitions.push(definition || {
      id: "", label: "", type: "text", choices: [], required: false,
    });
    renderDefinitions();
    renderPreview();
  }

  function renderDefinitions() {
    definitionsContainer.textContent = "";
    definitions.forEach((definition, index) => {
      const row = document.createElement("fieldset");
      row.className = "definition-row";

      const add = (labelText, control) => {
        const wrapper = document.createElement("div");
        wrapper.className = "field";
        const label = document.createElement("label");
        label.htmlFor = control.id ||
          `def-${index}-${labelText}`;
        label.textContent = labelText;
        wrapper.appendChild(label);
        wrapper.appendChild(control);
        row.appendChild(wrapper);
        return wrapper;
      };

      const makeInput = (id, type, value) => {
        const input = document.createElement("input");
        input.type = type;
        input.id = id;
        input.name = id;
        input.value = value === null || value === undefined ? "" : value;
        return input;
      };

      const idInput = makeInput(`def-id-${index}`, "text", definition.id);
      idInput.setAttribute("aria-describedby",
        `hint-def-id-${index} err-def-id-${index}`);
      const idHint = document.createElement("p");
      idHint.className = "hint";
      idHint.id = `hint-def-id-${index}`;
      idHint.textContent = STRINGS.configure.hints.fieldId;
      const idError = document.createElement("p");
      idError.className = "field-error";
      idError.id = `err-def-id-${index}`;
      idError.hidden = true;
      const idWrapper = add(STRINGS.configure.labels.fieldId, idInput);
      idWrapper.appendChild(idHint);
      idWrapper.appendChild(idError);

      const labelInput = makeInput(`def-label-${index}`, "text",
        definition.label);
      labelInput.setAttribute("aria-describedby",
        `err-def-label-${index}`);
      const labelError = document.createElement("p");
      labelError.className = "field-error";
      labelError.id = `err-def-label-${index}`;
      labelError.hidden = true;
      const labelWrapper = add(STRINGS.configure.labels.fieldLabel,
        labelInput);
      labelWrapper.appendChild(labelError);

      const typeSelect = document.createElement("select");
      typeSelect.id = `def-type-${index}`;
      typeSelect.name = typeSelect.id;
      for (const type of ["text", "link", "choice"]) {
        const option = document.createElement("option");
        option.value = type;
        option.textContent = type;
        if (definition.type === type) option.selected = true;
        typeSelect.appendChild(option);
      }
      add(STRINGS.configure.labels.fieldType, typeSelect);

      const choicesInput = makeInput(`def-choices-${index}`, "text",
        (definition.choices || []).join(", "));
      choicesInput.setAttribute("aria-describedby",
        `hint-def-choices-${index} err-def-choices-${index}`);
      const choicesHint = document.createElement("p");
      choicesHint.className = "hint";
      choicesHint.id = `hint-def-choices-${index}`;
      choicesHint.textContent = STRINGS.configure.hints.choices;
      const choicesError = document.createElement("p");
      choicesError.className = "field-error";
      choicesError.id = `err-def-choices-${index}`;
      choicesError.hidden = true;
      const choicesWrapper = add(STRINGS.configure.labels.fieldChoices,
        choicesInput);
      choicesWrapper.appendChild(choicesHint);
      choicesWrapper.appendChild(choicesError);

      const requiredLabel = document.createElement("label");
      const requiredInput = document.createElement("input");
      requiredInput.type = "checkbox";
      requiredInput.id = `def-required-${index}`;
      requiredInput.checked = Boolean(definition.required);
      requiredLabel.htmlFor = requiredInput.id;
      requiredLabel.appendChild(requiredInput);
      requiredLabel.append(
        " " + STRINGS.configure.labels.fieldRequired);
      const requiredWrapper = document.createElement("div");
      requiredWrapper.className = "field";
      requiredWrapper.appendChild(requiredLabel);
      row.appendChild(requiredWrapper);

      const buttons = document.createElement("div");
      buttons.className = "definition-actions";
      const makeButton = (text, handler, className) => {
        const button = document.createElement("button");
        button.type = "button";
        button.className = className || "btn secondary small";
        button.textContent = text;
        button.addEventListener("click", handler);
        return button;
      };
      buttons.appendChild(makeButton(STRINGS.configure.labels.moveUp,
        () => { move(index, -1); }));
      buttons.appendChild(makeButton(STRINGS.configure.labels.moveDown,
        () => { move(index, 1); }));
      buttons.appendChild(makeButton(STRINGS.configure.labels.remove,
        () => { remove(index); }));
      row.appendChild(buttons);

      const sync = () => {
        definition.id = idInput.value.trim();
        definition.label = labelInput.value;
        definition.type = typeSelect.value;
        definition.choices = choicesInput.value
          .split(",").map((choice) => choice.trim()).filter(Boolean);
        definition.required = requiredInput.checked;
        choicesWrapper.hidden = definition.type !== "choice";
        renderPreview();
      };
      for (const element of [idInput, labelInput, typeSelect,
        choicesInput, requiredInput]) {
        element.addEventListener("input", sync);
        element.addEventListener("change", sync);
      }
      sync();

      definitionsContainer.appendChild(row);
    });
  }

  function move(index, delta) {
    const target = index + delta;
    if (target < 0 || target >= definitions.length) return;
    const [item] = definitions.splice(index, 1);
    definitions.splice(target, 0, item);
    renderDefinitions();
    renderPreview();
  }

  function remove(index) {
    definitions.splice(index, 1);
    renderDefinitions();
    renderPreview();
  }

  /* Live preview: exactly how the registration form renders the questions
   * (labels, required markers, choice options) — data, not interface
   * text, except the required marker which is UI text. */
  function renderPreview() {
    previewContainer.textContent = "";
    if (!definitions.length) {
      const empty = document.createElement("p");
      empty.className = "note";
      empty.textContent = STRINGS.configure.previewEmpty;
      previewContainer.appendChild(empty);
      return;
    }
    for (const definition of definitions) {
      const wrapper = document.createElement("div");
      wrapper.className = "field";
      const label = document.createElement("label");
      label.textContent =
        (definition.label || "…") +
        (definition.required ? STRINGS.requiredMarker : "");
      wrapper.appendChild(label);
      if (definition.type === "choice") {
        const list = document.createElement("p");
        list.className = "note";
        list.textContent = (definition.choices || []).join(" · ");
        wrapper.appendChild(list);
      } else if (definition.type === "link") {
        const hint = document.createElement("p");
        hint.className = "note";
        hint.textContent = "https://…";
        wrapper.appendChild(hint);
      }
      previewContainer.appendChild(wrapper);
    }
  }

  /* ------------------------------------------------------------------ */
  /* Collection & validation                                            */

  function collectConference() {
    const value = (name) => {
      const element = elementFor(name);
      return element ? element.value.trim() : "";
    };
    return {
      title: value("title"),
      edition_label: value("edition_label"),
      start_date: value("start_date"),
      end_date: value("end_date"),
      venue: value("venue"),
      organizers: value("organizers"),
      foreword_text: value("foreword_text"),
      intro_text: value("intro_text"),
      design_slug: designSelect.value,
      field_definitions: definitions.map((definition) => {
        const entry = {
          id: definition.id,
          label: definition.label,
          type: definition.type,
          required: Boolean(definition.required),
        };
        if (definition.type === "choice") entry.choices = definition.choices;
        return entry;
      }),
      activate: elementFor("activate").checked,
    };
  }

  function validateConference(conference) {
    const errors = {};
    const S = STRINGS.configure;
    if (!conference.title) errors["title"] = S.errors.titleRequired;
    if (!conference.edition_label) {
      errors["edition_label"] = S.errors.editionRequired;
    }
    const datesValid = DATE_RE.test(conference.start_date) &&
      DATE_RE.test(conference.end_date) &&
      !Number.isNaN(Date.parse(conference.start_date)) &&
      !Number.isNaN(Date.parse(conference.end_date));
    if (!datesValid) {
      errors["start_date"] = S.errors.datesInvalid;
      errors["end_date"] = S.errors.datesInvalid;
    } else if (conference.end_date < conference.start_date) {
      errors["end_date"] = S.errors.datesOrder;
    }
    if (!conference.design_slug) {
      errors["design_slug"] = S.errors.designRequired;
    }
    if (!conference.field_definitions.length) {
      errors["definitions"] = S.errors.definitionsEmpty;
    }
    const seen = new Set();
    conference.field_definitions.forEach((definition, index) => {
      if (!definition.id || !FIELD_ID_RE.test(definition.id) ||
          seen.has(definition.id)) {
        errors[`def-id-${index}`] = definition.id &&
          FIELD_ID_RE.test(definition.id)
            ? S.errors.duplicateId : S.errors.idInvalid;
        seen.add(definition.id);
      } else {
        seen.add(definition.id);
      }
      if (!definition.label.trim()) {
        errors[`def-label-${index}`] = S.errors.fieldLabelRequired;
      }
      if (definition.type === "choice" && !definition.choices.length) {
        errors[`def-choices-${index}`] = S.errors.choicesRequired;
      }
    });
    return errors;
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
      const errorElement = elementFor(`err-${name}`);
      if (errorElement) {
        errorElement.textContent = errors[name];
        errorElement.hidden = false;
      }
      const item = document.createElement("li");
      item.textContent = errors[name];
      errorList.appendChild(item);
      const input = elementFor(name);
      if (input) {
        if (!firstInvalid) firstInvalid = input;
        const field = input.closest(".field") || input.closest("fieldset");
        if (field) field.classList.add("invalid");
      }
    }
    return firstInvalid;
  }

  /* ------------------------------------------------------------------ */
  /* Submission                                                         */

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    doesNotFit.hidden = true;

    const conference = collectConference();
    const errors = validateConference(conference);
    const firstInvalid = showFieldErrors(errors);
    if (firstInvalid) {
      firstInvalid.focus();
      return;
    }

    const payload = { kind: "conference", version: 1, conference };

    const summaryLines = [STRINGS.summaryIntro];
    summaryLines.push(
      (prefilled ? STRINGS.configure.summaryChange
                 : STRINGS.configure.summaryNew)
        .replace("{title}", conference.title)
        .replace("{edition}", conference.edition_label)
    );
    const body = ConfBookForm.buildBody(summaryLines, payload);

    /* FR-012: over the cap → block, explain, offer the alternative.
     * Never silently truncate. */
    if (ConfBookForm.encodedBodyLength(body) > ConfBookForm.BODY_CHAR_LIMIT) {
      errorSummary.hidden = true;
      const coords = ConfBookForm.repoCoordinates();
      manualIssueLink.href =
        `https://github.com/${coords.owner}/${coords.repo}` +
        `/issues/new?labels=conference-setup`;
      ConfBookForm.showDoesNotFit(payload, null);
      doesNotFit.hidden = false;
      doesNotFit.scrollIntoView({ block: "start" });
      return;
    }

    const title = STRINGS.configure.issueTitle.replace(
      "{title}", conference.title);
    const url = ConfBookForm.buildIssueUrl(title, body,
      ["conference-setup"]);
    confirmationLink.href = url;
    confirmation.hidden = false;
    window.open(url, "_blank", "noopener");
    confirmation.scrollIntoView({ block: "start" });
  });

  addDefinitionButton.addEventListener("click", () => addDefinition());

  /* ------------------------------------------------------------------ */
  /* Init                                                               */

  async function init() {
    ConfBookForm.applyStrings(document);

    const coords = ConfBookForm.repoCoordinates();
    destinationRepo.textContent = `${coords.owner}/${coords.repo}`;

    try {
      snapshot = await loadJson("data/confbook.json");
    } catch (error) {
      /* 404 state: the snapshot has not been exported yet. */
      dataUnavailable.hidden = false;
      form.hidden = true;
      return;
    }

    const designs = Array.isArray(snapshot.designs) ? snapshot.designs : [];
    for (const design of designs) {
      const option = document.createElement("option");
      option.value = design.slug;
      option.textContent = `${design.name} (${design.slug})`;
      designSelect.appendChild(option);
    }

    const active = snapshot.active_conference;
    if (active) {
      prefilled = true;
      prefillNotice.hidden = false;
      elementFor("title").value = active.title || "";
      elementFor("edition_label").value = active.edition_label || "";
      elementFor("start_date").value = active.start_date || "";
      elementFor("end_date").value = active.end_date || "";
      elementFor("venue").value = active.venue || "";
      elementFor("organizers").value = active.organizers || "";
      elementFor("foreword_text").value = active.foreword_text || "";
      elementFor("intro_text").value = active.intro_text || "";
      if (active.design_slug) designSelect.value = active.design_slug;
      const defs = Array.isArray(active.field_definitions)
        ? active.field_definitions : [];
      for (const definition of defs) {
        definitions.push({
          id: definition.id || "",
          label: definition.label || "",
          type: definition.type || "text",
          choices: Array.isArray(definition.choices)
            ? definition.choices : [],
          required: Boolean(definition.required),
        });
      }
    }
    renderDefinitions();
    renderPreview();
  }

  init();
})();