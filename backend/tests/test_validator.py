
#!/usr/bin/env python3
"""Pytest-compatible structural tests for validate_dataset.py.

Fixtures use neutral dummy words only. These tests check structural faults,
not conversation quality or annotation correctness.

Run:
    python -m pytest backend/tests/test_validator.py -v

Legacy direct execution:
    python backend/tests/test_validator.py
"""

import copy
import sys
from pathlib import Path

import pytest

# Locate backend/scripts/data/
validator_dir = Path(__file__).resolve().parents[1] / "scripts" / "data"
sys.path.insert(0, str(validator_dir))

import validate_dataset as v


def base(cid="SYN_ADI_0001", labelled=False):
    words = [
        "alpha beta gamma",
        "delta epsilon",
        "zeta eta theta",
        "iota kappa",
        "lambda mu nu",
    ]

    msgs = []

    for i, word in enumerate(words, 1):
        msgs.append({
            "message_id": f"{cid}_M{i:03d}",
            "speaker": "PERSON_A" if i % 2 else "PERSON_B",
            "timestamp_offset_minutes": i * 2,
            "original_text": word,
            "language_label": "ENGLISH",
            "normalized_manglish": "",
            "malayalam_script": "",
            "english_gloss": "",
            "token_labels": [],
            "stage_labels": [],
            "evidence_spans": [],
            "context": "",
            "review_status": "PENDING",
        })

    conv = {
        "conversation_id": cid,
        "scenario_type": "benign_test",
        "scenario_description": "fixture",
        "source_type": "synthetic",
        "messages": msgs,
        "conversation_labels": [],
        "label_rationale": ["fixture"],
        "quality_flags": ["test"],
        "synthetic": True,
    }

    if labelled:
        conv["scenario_type"] = "labelled_test"
        conv["conversation_labels"] = ["SECRECY"]
        msgs[0]["stage_labels"] = ["SECRECY"]
        msgs[0]["evidence_spans"] = [{
            "label": "SECRECY",
            "start_char": 0,
            "end_char": 5,
            "text": "alpha",
        }]

    return conv


def run(convs, **kw):
    records = [(i + 1, c) for i, c in enumerate(convs)]
    errors, _, _ = v.validate_records(records, **kw)
    return errors


def mutate(fn, labelled=False):
    conversation = base(labelled=labelled)
    fn(conversation)
    return conversation


CASES = [
    (
        "missing field",
        lambda: [mutate(lambda c: c["messages"][0].pop("context"))],
        "missing field 'context'",
    ),
    (
        "missing conversation field",
        lambda: [mutate(lambda c: c.pop("label_rationale"))],
        "missing field 'label_rationale'",
    ),
    (
        "wrong type",
        lambda: [mutate(lambda c: c["messages"][0].__setitem__(
            "timestamp_offset_minutes", "5"
        ))],
        "should be int",
    ),
    (
        "invalid stage label",
        lambda: [mutate(lambda c: c["messages"][0].__setitem__(
            "stage_labels", ["BOGUS"]
        ))],
        "invalid stage label",
    ),
    (
        "invalid conversation label",
        lambda: [mutate(lambda c: c.__setitem__(
            "conversation_labels", ["BOGUS"]
        ))],
        "invalid conversation label",
    ),
    (
        "duplicate conversation id",
        lambda: [base(), base()],
        "duplicate conversation_id",
    ),
    (
        "duplicate message id",
        lambda: [mutate(lambda c: c["messages"][1].__setitem__(
            "message_id", c["messages"][0]["message_id"]
        ))],
        "duplicate message_id",
    ),
    (
        "bad message id",
        lambda: [mutate(lambda c: c["messages"][0].__setitem__(
            "message_id", "SYN_ADI_0001_M009"
        ))],
        "message_id should be",
    ),
    (
        "bad conversation id",
        lambda: [base("ABC_0001")],
        "does not match",
    ),
    (
        "span text mismatch",
        lambda: [mutate(lambda c: c["messages"][0]["evidence_spans"][0].__setitem__(
            "text", "alpHa"
        ), True)],
        "does not match original_text",
    ),
    (
        "span wrong offsets",
        lambda: [mutate(lambda c: c["messages"][0]["evidence_spans"][0].__setitem__(
            "start_char", 1
        ), True)],
        "does not match original_text",
    ),
    (
        "span out of bounds",
        lambda: [mutate(lambda c: c["messages"][0]["evidence_spans"][0].__setitem__(
            "end_char", 999
        ), True)],
        "out of bounds",
    ),
    (
        "span label not in stage labels",
        lambda: [mutate(lambda c: c["messages"][0]["evidence_spans"][0].__setitem__(
            "label", "ISOLATION"
        ), True)],
        "not in stage_labels",
    ),
    (
        "stage label without span",
        lambda: [mutate(lambda c: c["messages"][0].__setitem__(
            "evidence_spans", []
        ), True)],
        "no supporting evidence span",
    ),
    (
        "conversation labels inconsistent",
        lambda: [mutate(lambda c: c.__setitem__(
            "conversation_labels", ["SECRECY", "ISOLATION"]
        ), True)],
        "!= union",
    ),
    (
        "labels missing at conversation level",
        lambda: [mutate(lambda c: c.__setitem__(
            "conversation_labels", []
        ), True)],
        "!= union",
    ),
    (
        "benign with labels",
        lambda: [mutate(lambda c: c.__setitem__(
            "scenario_type", "benign_x"
        ), True)],
        "benign scenario_type but",
    ),
    (
        "non-benign without labels",
        lambda: [mutate(lambda c: c.__setitem__(
            "scenario_type", "other_x"
        ))],
        "non-benign scenario_type",
    ),
    (
        "review status not pending",
        lambda: [mutate(lambda c: c["messages"][0].__setitem__(
            "review_status", "APPROVED"
        ))],
        "must be PENDING",
    ),
    (
        "synthetic flag false",
        lambda: [mutate(lambda c: c.__setitem__(
            "synthetic", False
        ))],
        "synthetic must be true",
    ),
    (
        "too few messages",
        lambda: [mutate(lambda c: c.__setitem__(
            "messages", c["messages"][:3]
        ))],
        "message count",
    ),
    (
        "bad speaker",
        lambda: [mutate(lambda c: c["messages"][0].__setitem__(
            "speaker", "Alice"
        ))],
        "speaker must be",
    ),
    (
        "timestamp goes backwards",
        lambda: [mutate(lambda c: c["messages"][3].__setitem__(
            "timestamp_offset_minutes", 1
        ))],
        "decreases",
    ),
    (
        "empty text",
        lambda: [mutate(lambda c: c["messages"][0].__setitem__(
            "original_text", "  "
        ))],
        "original_text is empty",
    ),
]


def test_clean_fixtures():
    """Both benign and labelled fixtures should pass."""
    errors = run([
        base(),
        base("SYN_ADI_0002", labelled=True),
    ])

    assert not errors, f"Clean fixtures should pass, got: {errors}"


@pytest.mark.parametrize(
    "name,build,expected",
    CASES,
    ids=[case[0] for case in CASES],
)
def test_validator_detects_structural_fault(name, build, expected):
    """Each malformed fixture should trigger its expected validation error."""
    errors = run(build())

    assert any(expected in error for error in errors), (
        f"Did not detect: {name}. "
        f"Expected {expected!r}; received: {errors}"
    )


def test_allow_reviewed_accepts_approved_status():
    """--allow-reviewed should permit an APPROVED synthetic record."""
    errors = run(
        [mutate(lambda c: c["messages"][0].__setitem__(
            "review_status", "APPROVED"
        ))],
        allow_reviewed=True,
    )

    assert not errors, f"--allow-reviewed should accept APPROVED: {errors}"


def main():
    """Keep the original direct Python execution workflow available."""
    failures = 0
    total = len(CASES) + 2

    clean_errors = run([
        base(),
        base("SYN_ADI_0002", labelled=True),
    ])

    if clean_errors:
        print("FAIL clean fixtures:", clean_errors)
        failures += 1
    else:
        print("PASS clean fixtures")

    for name, build, expected in CASES:
        errors = run(build())

        if any(expected in error for error in errors):
            print(f"PASS detects: {name}")
        else:
            print(f"FAIL did not detect: {name}")
            print(f"Expected: {expected!r}")
            print(f"Received: {errors}")
            failures += 1

    reviewed_errors = run(
        [mutate(lambda c: c["messages"][0].__setitem__(
            "review_status", "APPROVED"
        ))],
        allow_reviewed=True,
    )

    if reviewed_errors:
        print("FAIL --allow-reviewed:", reviewed_errors)
        failures += 1
    else:
        print("PASS --allow-reviewed accepts reviewed statuses")

    print(f"\n{total - failures}/{total} checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
