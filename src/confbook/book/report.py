"""Build REPORT.md for one generation run (T012, T032, T038).

Contract: specs/001-book-generation/contracts/generated-package.md
"Issues report format (REPORT.md)":

- plain Markdown, grouped **by participant name** (FR-016/FR-017);
- one section per participant with at least one issue; a final section for
  setup-data issues (no participant);
- each item lists: the field/item, the category
  (``missing_photo | malformed_answer | unrenderable_character |
  missing_field | other``), and a short explanation;
- the report never blocks generation; it only describes what could not be
  used.

The header additionally carries the run's ``sources_hash`` and timestamp
(T038). A timestamp is explicitly allowed in the report — unlike in
``sources/``, where it would break the determinism contract (FR-006).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

#: The issue categories enforced by the issues table's CHECK constraint.
CATEGORIES = (
    "missing_photo",
    "malformed_answer",
    "unrenderable_character",
    "missing_field",
    "other",
)

_NO_ISSUES_LINE = "No issues were found."

_ZERO_PARTICIPANTS_DETAIL = (
    "no participants have been accepted yet; the book contains no entries"
)


@dataclass(frozen=True)
class ReportItem:
    """One issue line. ``participant`` is None for setup-data issues."""

    participant: Optional[str]
    field: str
    category: str
    detail: str


@dataclass(frozen=True)
class ReportMeta:
    """Header metadata for one generation run (T038)."""

    edition_label: str = ""
    sources_hash: Optional[str] = None
    generated_at: Optional[str] = None
    accepted_count: Optional[int] = None


def _format_item(item: ReportItem) -> str:
    return f"- {item.field} ({item.category}): {item.detail}"


def build_report(
    items: Sequence[ReportItem],
    meta: Optional[ReportMeta] = None,
    participant_order: Optional[Sequence[str]] = None,
) -> str:
    """Render REPORT.md as plain Markdown (contract: generated-package.md).

    ``participant_order`` gives the deterministic section order (the book's
    entry order); participants with issues but not listed there follow in
    first-appearance order. The setup-data section is always last.
    """
    meta = meta or ReportMeta()
    lines: list[str] = []

    # Header (contract example + T038 metadata).
    label = meta.edition_label.strip() if meta.edition_label else ""
    title = "# Generation report — ConfBook" + (f" {label}" if label else "")
    lines.append(title)
    if meta.sources_hash:
        lines.append(f"- sources_hash: {meta.sources_hash}")
    if meta.generated_at:
        lines.append(f"- generated_at: {meta.generated_at}")

    # Zero accepted participants (T032 edge case): the report states it.
    items = list(items)
    if meta.accepted_count == 0:
        items.append(
            ReportItem(None, "participants", "other", _ZERO_PARTICIPANTS_DETAIL)
        )

    # Group by participant; setup-data (participant None) goes last.
    participant_items: dict[str, list[ReportItem]] = {}
    setup_items: list[ReportItem] = []
    for item in items:
        if item.participant is None:
            setup_items.append(item)
        else:
            participant_items.setdefault(item.participant, []).append(item)

    if not participant_items and not setup_items:
        lines.append("")
        lines.append(_NO_ISSUES_LINE)
        return "\n".join(lines) + "\n"

    # Section order: book order first, then any remaining names.
    order = list(participant_order or [])
    listed = set(order)
    names = [n for n in order if n in participant_items]
    names += [n for n in participant_items if n not in listed]

    for name in names:
        lines.append("")
        lines.append(f"## {name}")
        for item in participant_items[name]:
            lines.append(_format_item(item))

    if setup_items:
        lines.append("")
        lines.append("## 设置问题 (setup-data)")
        for item in setup_items:
            lines.append(_format_item(item))

    return "\n".join(lines) + "\n"