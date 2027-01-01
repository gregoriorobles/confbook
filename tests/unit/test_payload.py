"""Unit tests for the submission payload parser (feature 002, task T008).

Contract: ``specs/002-participant-web-form/contracts/submission-payload.md``.
The parser is strict (constitution VII): the FIRST fenced block tagged
``confbook-submission`` is the payload; missing, duplicated or malformed
blocks are named errors, never crashes.
"""
from __future__ import annotations

import copy
import json

import pytest

from confbook.submissions import payload as pl

VALID_PARTICIPANT = {
    "kind": "participant",
    "version": 1,
    "conference": {"title": "ConfBook 2027", "edition_label": "2027"},
    "github_username": "fixture-invent-01",
    "profile": {
        "primary_surname": "Bergström",
        "primary_given_name": "Elin",
        "other_name_variants": [],
        "email": "elin.bergstrom@example.org",
        "affiliation": "Uppsala Algorithmic Studies",
        "bio": "Books about books.",
        "nationality": "Sweden",
        "photo_url": None,
    },
    "answers": {"position": "Researcher"},
    "consent": {"text": "The data will be public.", "accepted_at":
                "2027-01-01T10:00:00Z"},
}

VALID_CONFERENCE = {
    "kind": "conference",
    "version": 1,
    "conference": {
        "title": "Example Conference",
        "edition_label": "2027",
        "start_date": "2027-05-01",
        "end_date": "2027-05-04",
        "venue": "Example City",
        "organizers": "Example Society",
        "design_slug": "classic",
        "intro_text": "…",
        "foreword_text": "…",
        "field_definitions": [
            {"id": "talk_title", "label": "Talk title", "type": "text",
             "required": True, "choices": None},
        ],
        "activate": True,
    },
}


def _body(payload_obj, tag="confbook-submission"):
    return (
        "## ConfBook submission\n\nhuman summary\n\n"
        f"```{tag}\n" + json.dumps(payload_obj, ensure_ascii=False) + "\n```\n\n"
        "> close this issue to confirm\n"
    )


def test_parses_valid_participant_payload():
    parsed = pl.parse_submission(_body(VALID_PARTICIPANT))
    assert parsed["kind"] == "participant"
    assert parsed["github_username"] == "fixture-invent-01"
    assert parsed["profile"]["primary_surname"] == "Bergström"


def test_parses_valid_conference_payload():
    parsed = pl.parse_submission(_body(VALID_CONFERENCE))
    assert parsed["kind"] == "conference"
    assert parsed["conference"]["field_definitions"][0]["id"] == "talk_title"


def test_missing_fence_is_a_named_error():
    with pytest.raises(pl.PayloadError) as exc:
        pl.parse_submission("no payload block at all\n")
    assert "missing or malformed" in str(exc.value)


def test_other_fences_are_ignored_but_not_substituted():
    body = "```json\n{\"not\": \"the payload\"}\n```\n"
    with pytest.raises(pl.PayloadError):
        pl.parse_submission(body)


def test_duplicated_fence_is_a_named_error():
    body = _body(VALID_PARTICIPANT) + "\n" + _body(VALID_PARTICIPANT)
    with pytest.raises(pl.PayloadError) as exc:
        pl.parse_submission(body)
    assert "missing or malformed" in str(exc.value)


def test_malformed_json_is_a_named_error():
    body = "```confbook-submission\n{not valid json\n```\n"
    with pytest.raises(pl.PayloadError):
        pl.parse_submission(body)


def test_json_array_instead_of_object_is_rejected():
    body = "```confbook-submission\n[1, 2, 3]\n```\n"
    with pytest.raises(pl.PayloadError):
        pl.parse_submission(body)


def test_unknown_top_level_key_is_rejected():
    payload = dict(VALID_PARTICIPANT, sneaky_key="x")
    with pytest.raises(pl.PayloadError):
        pl.parse_submission(_body(payload))


def test_missing_kind_is_rejected():
    payload = {k: v for k, v in VALID_PARTICIPANT.items() if k != "kind"}
    with pytest.raises(pl.PayloadError):
        pl.parse_submission(_body(payload))


def test_version_must_be_one():
    payload = dict(VALID_PARTICIPANT, version=2)
    with pytest.raises(pl.PayloadError):
        pl.parse_submission(_body(payload))


def test_wrong_version_type_is_rejected():
    payload = dict(VALID_PARTICIPANT, version="1")
    with pytest.raises(pl.PayloadError):
        pl.parse_submission(_body(payload))


def test_participant_payload_requires_identity_and_consent_keys():
    payload = {k: v for k, v in VALID_PARTICIPANT.items()
               if k not in ("github_username", "consent")}
    with pytest.raises(pl.PayloadError):
        pl.parse_submission(_body(payload))


def test_conference_payload_rejects_unknown_top_level_keys():
    payload = dict(VALID_CONFERENCE, extra=1)
    with pytest.raises(pl.PayloadError):
        pl.parse_submission(_body(payload))


def test_first_fence_wins_when_prose_mentions_the_tag():
    body = (
        "the word confbook-submission appears in prose\n\n"
        + _body(VALID_PARTICIPANT)
    )
    parsed = pl.parse_submission(body)
    assert parsed["github_username"] == "fixture-invent-01"


def test_canonical_form_is_stable_across_key_order():
    a = {"b": 1, "a": {"z": [1, 2], "y": "x"}}
    b = {"a": {"y": "x", "z": [1, 2]}, "b": 1}
    assert pl.canonical_payload(a) == pl.canonical_payload(b)


def test_hash_is_deterministic_and_change_sensitive():
    h1 = pl.payload_hash(VALID_PARTICIPANT)
    h2 = pl.payload_hash(copy.deepcopy(VALID_PARTICIPANT))
    assert h1 == h2
    changed = copy.deepcopy(VALID_PARTICIPANT)
    changed["profile"]["bio"] = "Different."
    assert pl.payload_hash(changed) != h1


def test_hash_is_sha256_hex():
    digest = pl.payload_hash(VALID_PARTICIPANT)
    assert len(digest) == 64
    int(digest, 16)  # valid hex