"""Unit tests for REPORT.md generation (T012, T032, T038).

Contract: contracts/generated-package.md "Issues report format (REPORT.md)" —
the example below is reproduced verbatim by test_matches_contract_example.
"""
from __future__ import annotations

from confbook.book import report


def test_matches_contract_example():
    # contracts/generated-package.md "Issues report format" example, verbatim.
    text = report.build_report(
        [
            report.ReportItem(
                "Ada Lovelace",
                "photo",
                "missing_photo",
                "no usable photo on file; entry rendered without a photo.",
            ),
            report.ReportItem(
                None,
                "foreword",
                "missing_field",
                "foreword text is empty; foreword page omitted.",
            ),
        ],
        report.ReportMeta(edition_label="2027"),
    )
    assert text == (
        "# Generation report — ConfBook 2027\n"
        "\n"
        "## Ada Lovelace\n"
        "- photo (missing_photo): no usable photo on file; entry rendered "
        "without a photo.\n"
        "\n"
        "## 设置问题 (setup-data)\n"
        "- foreword (missing_field): foreword text is empty; foreword page "
        "omitted.\n"
    )


def test_header_carries_sources_hash_and_timestamp():
    # T038: the REPORT.md header includes sources_hash and run timestamp.
    text = report.build_report(
        [],
        report.ReportMeta(
            edition_label="2027",
            sources_hash="abc123",
            generated_at="2026-12-29T12:00:00Z",
        ),
    )
    assert "- sources_hash: abc123" in text
    assert "- generated_at: 2026-12-29T12:00:00Z" in text


def test_one_section_per_participant_with_issues_only():
    text = report.build_report(
        [
            report.ReportItem("Ada Lovelace", "photo", "missing_photo", "no photo."),
            report.ReportItem("Ada Lovelace", "bio", "malformed_answer", "too long."),
        ],
    )
    sections = [line for line in text.splitlines() if line.startswith("## ")]
    assert sections == ["## Ada Lovelace"]
    assert "- photo (missing_photo): no photo." in text
    assert "- bio (malformed_answer): too long." in text


def test_setup_data_section_is_always_last():
    text = report.build_report(
        [
            # Setup item passed first; the section order must still be fixed.
            report.ReportItem(None, "foreword", "missing_field", "empty."),
            report.ReportItem("Ada Lovelace", "photo", "missing_photo", "none."),
        ],
    )
    sections = [line for line in text.splitlines() if line.startswith("## ")]
    assert sections == ["## Ada Lovelace", "## 设置问题 (setup-data)"]


def test_participant_order_follows_book_order():
    text = report.build_report(
        [
            report.ReportItem("Zoe Anand", "photo", "missing_photo", "none."),
            report.ReportItem("Ada Lovelace", "photo", "missing_photo", "none."),
        ],
        participant_order=["Ada Lovelace", "Zoe Anand"],
    )
    sections = [line for line in text.splitlines() if line.startswith("## ")]
    assert sections == ["## Ada Lovelace", "## Zoe Anand"]


def test_unlisted_participants_follow_in_appearance_order():
    text = report.build_report(
        [
            report.ReportItem("Zoe Anand", "photo", "missing_photo", "none."),
            report.ReportItem("Ada Lovelace", "photo", "missing_photo", "none."),
        ],
        participant_order=["Ada Lovelace"],
    )
    sections = [line for line in text.splitlines() if line.startswith("## ")]
    assert sections == ["## Ada Lovelace", "## Zoe Anand"]


def test_empty_report_when_no_issues():
    text = report.build_report([], report.ReportMeta(edition_label="2027"))
    assert text == "# Generation report — ConfBook 2027\n\nNo issues were found.\n"


def test_zero_participants_state_no_accepted_yet():
    # T032 edge case: generation with zero accepted participants still
    # produces a report that states it.
    text = report.build_report([], report.ReportMeta(accepted_count=0))
    assert "no participants have been accepted yet" in text
    assert "## 设置问题 (setup-data)" in text


def test_every_category_renders():
    items = [report.ReportItem(None, "x", cat, "detail.") for cat in report.CATEGORIES]
    text = report.build_report(items)
    for cat in report.CATEGORIES:
        assert f"({cat}): detail." in text


def test_no_edition_label_title():
    text = report.build_report([])
    assert text.startswith("# Generation report — ConfBook\n")