"""FR-003 (completion half): the admin generate page exposes the run link and
the package/report downloads for a completed run.

``contracts/generation-workflow.md`` (Trigger: Primary) makes ``site/generate.html``
the administrator trigger page: a static thin client (constitution I — no
secrets, no generation logic, no third-party resources) that links to the Actions
run and tells the administrator where to obtain the ``confbook-package`` and
``confbook-report`` artifacts when the run completes, and where to read the
reason when it fails. T025 requires a test asserting this; T049 supplies it.

The page is static, so "exposes the run link and the package/report download"
is verified structurally: the page links to the workflow run page and names both
artifact uploads exactly as ``.github/workflows/generate-book.yml`` produces them.
"""
from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
GENERATE_PAGE = REPO_ROOT / "site" / "generate.html"
WORKFLOW_LINK = "actions/workflows/generate-book.yml"


def _page() -> str:
    assert GENERATE_PAGE.is_file(), "site/generate.html must exist (T025/T049)"
    return GENERATE_PAGE.read_text(encoding="utf-8")


def test_generate_page_exposes_the_run_link():
    """The page links to the workflow run page so the admin can trigger and
    follow the run (generation-workflow.md Trigger: Primary; FR-003)."""
    html = _page()
    assert WORKFLOW_LINK in html, (
        "generate.html must link to the workflow run page "
        "(actions/workflows/generate-book.yml)"
    )


def test_generate_page_offers_package_and_report_for_a_completed_run():
    """FR-003 completion half: where to obtain the package + report when the
    run completes. The artifact names must match the workflow's uploads."""
    html = _page()
    assert "confbook-package" in html, (
        "generate.html must expose the confbook-package artifact download"
    )
    assert "confbook-report" in html, (
        "generate.html must expose the confbook-report artifact download"
    )


def test_generate_page_holds_no_secrets_and_no_generation_logic():
    """Constitution I / generation-workflow.md: the page carries no token and no
    generation logic — it only triggers and links to the run."""
    html = _page()
    lowered = html.lower()
    # No credential-shaped strings (tokens, keys, passwords) in the page.
    for forbidden in ("ghp_", "github_pat_", "api_key", "apikey", "password", "secret="):
        assert forbidden not in lowered, f"generate.html must not contain '{forbidden}'"
    # No scripted workflow triggering (the page is a static thin client).
    assert "<script" not in lowered, (
        "generate.html must be a static page with no generation logic (constitution I)"
    )