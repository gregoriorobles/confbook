"""Participant submission processing (feature 002).

All v2 business logic lives here so it is importable, CLI-exposed, and
testable locally without GitHub (constitution: Development Workflow). The
GitHub Actions workflow ``process-submission.yml`` is a thin shell around
the ``confbook process-submission`` CLI, which drives this package.

Modules (see ``specs/002-participant-web-form/`` for the contracts):

- :mod:`confbook.submissions.payload` — strict issue-body payload parsing
- :mod:`confbook.submissions.validate` — server-side re-validation
- :mod:`confbook.submissions.photo` — bounded public-URL photo fetch
- :mod:`confbook.submissions.process` — the confirmation → parse → validate
  → write → reply orchestrator
- :mod:`confbook.submissions.export` — the public JSON snapshot for the forms
"""