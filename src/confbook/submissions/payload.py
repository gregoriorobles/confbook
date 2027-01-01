"""Strict parsing of the submission payload embedded in an issue body.

Contract: ``specs/002-participant-web-form/contracts/submission-payload.md``.
The issue body carries a human-readable summary plus exactly one fenced code
block tagged ``confbook-submission`` holding the canonical JSON payload. The
parser takes the FIRST fence with that tag and ignores everything else; a
missing, duplicated or malformed block is a named :class:`PayloadError`,
never a crash (constitution VII: all input is hostile).
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

FENCE_TAG = "confbook-submission"

_FENCE_RE = re.compile(
    r"^```" + FENCE_TAG + r"[ \t]*\n(.*?)\n```[ \t]*$",
    re.MULTILINE | re.DOTALL,
)

PARTICIPANT_TOP_KEYS = frozenset({
    "kind", "version", "conference", "github_username", "profile",
    "answers", "consent",
})
#: ``answers`` is optional at the payload level (it is required only when the
#: active conference defines fields — checked at validation time).
PARTICIPANT_REQUIRED_KEYS = PARTICIPANT_TOP_KEYS - {"answers"}
CONFERENCE_TOP_KEYS = frozenset({"kind", "version", "conference"})
CONFERENCE_REQUIRED_KEYS = CONFERENCE_TOP_KEYS

_VALID_KINDS = ("participant", "conference")


class PayloadError(Exception):
    """The submission block is missing, duplicated or malformed."""


def parse_submission(body: Any) -> dict:
    """Parse the ``confbook-submission`` fence out of an issue body.

    Returns the payload dict. Raises :class:`PayloadError` with a named
    reason for every malformed case.
    """
    malformed = "the submission block is missing or malformed"
    if not isinstance(body, str) or not body.strip():
        raise PayloadError(malformed)

    matches = _FENCE_RE.findall(body)
    if len(matches) == 0:
        raise PayloadError(malformed)
    if len(matches) > 1:
        raise PayloadError(malformed + " (the block is duplicated)")

    try:
        payload = json.loads(matches[0])
    except (json.JSONDecodeError, ValueError):
        raise PayloadError(malformed + " (the block is not valid JSON)") from None
    if not isinstance(payload, dict):
        raise PayloadError(malformed + " (the block is not a JSON object)")

    kind = payload.get("kind")
    if kind not in _VALID_KINDS:
        raise PayloadError(
            f"unknown submission kind {kind!r} (expected 'participant' or "
            f"'conference')"
        )

    version = payload.get("version")
    if isinstance(version, bool) or version != 1:
        raise PayloadError(
            f"unsupported submission version {version!r} (expected 1)"
        )

    allowed = (PARTICIPANT_TOP_KEYS if kind == "participant"
               else CONFERENCE_TOP_KEYS)
    unknown = sorted(set(payload) - allowed)
    if unknown:
        raise PayloadError(
            f"unknown top-level key(s) in the submission block: "
            f"{', '.join(unknown)}"
        )
    required = (PARTICIPANT_REQUIRED_KEYS if kind == "participant"
                else CONFERENCE_REQUIRED_KEYS)
    missing = sorted(required - set(payload))
    if missing:
        raise PayloadError(
            f"missing required key(s) in the submission block: "
            f"{', '.join(missing)}"
        )
    return payload


def canonical_payload(payload: dict) -> str:
    """Canonical JSON form used for hashing: sorted keys, compact separators.

    Two payloads that differ only in key order or insignificant whitespace
    canonicalise to the same string, so their hashes match (FR-013 idempotency
    compares hashes, not raw text).
    """
    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )


def payload_hash(payload: dict) -> str:
    """SHA-256 (hex) of the canonical payload form."""
    return hashlib.sha256(
        canonical_payload(payload).encode("utf-8")
    ).hexdigest()