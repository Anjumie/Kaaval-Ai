#!/usr/bin/env python3
"""Self-test for validate_dataset.py.

Fixtures use neutral dummy words only. The point is to check that each kind of
structural fault is detected, not to model any conversation.
"""


import copy
import sys
from pathlib import Path

# Locate backend/scripts/data/
validator_dir = Path(__file__).resolve().parents[1] / "scripts" / "data"
sys.path.insert(0, str(validator_dir))

import validate_dataset as v


def base(cid="SYN_ADI_0001", labelled=False):
    words = ["alpha beta gamma", "delta epsilon", "zeta eta theta", "iota kappa", "lambda mu nu"]
    msgs = []
    for i, w in enumerate(words, 1):
        msgs.append({
            "message_id": f"{cid}_M{i:03d}", "speaker": "PERSON_A" if i % 2 else "PERSON_B",
            "timestamp_offset_minutes": i * 2, "original_text": w, "language_label": "ENGLISH",
            "normalized_manglish": "", "malayalam_script": "", "english_gloss": "",
            "token_labels": [], "stage_labels": [], "evidence_spans": [], "context": "",
            "review_status": "PENDING"})
    conv = {"conversation_id": cid, "scenario_type": "benign_test", "scenario_description": "fixture",
            "source_type": "synthetic", "messages": msgs, "conversation_labels": [],
            "label_rationale": ["fixture"], "quality_flags": ["test"], "synthetic": True}
    if labelled:
        conv["scenario_type"] = "labelled_test"
        conv["conversation_labels"] = ["SECRECY"]
        msgs[0]["stage_labels"] = ["SECRECY"]
        msgs[0]["evidence_spans"] = [{"label": "SECRECY", "start_char": 0, "end_char": 5, "text": "alpha"}]
    return conv


def run(convs, **kw):
    recs = [(i + 1, c) for i, c in enumerate(convs)]
    errors, _, _ = v.validate_records(recs, **kw)
    return errors


def mutate(fn, labelled=False):
    c = base(labelled=labelled)
    fn(c)
    return c


CASES = [
    ("missing field", lambda: [mutate(lambda c: c["messages"][0].pop("context"))], "missing field 'context'"),
    ("missing conversation field", lambda: [mutate(lambda c: c.pop("label_rationale"))], "missing field 'label_rationale'"),
    ("wrong type", lambda: [mutate(lambda c: c["messages"][0].__setitem__("timestamp_offset_minutes", "5"))], "should be int"),
    ("invalid stage label", lambda: [mutate(lambda c: c["messages"][0].__setitem__("stage_labels", ["BOGUS"]))], "invalid stage label"),
    ("invalid conversation label", lambda: [mutate(lambda c: c.__setitem__("conversation_labels", ["BOGUS"]))], "invalid conversation label"),
    ("duplicate conversation id", lambda: [base(), base()], "duplicate conversation_id"),
    ("duplicate message id", lambda: [mutate(lambda c: c["messages"][1].__setitem__("message_id", c["messages"][0]["message_id"]))], "duplicate message_id"),
    ("bad message id", lambda: [mutate(lambda c: c["messages"][0].__setitem__("message_id", "SYN_ADI_0001_M009"))], "message_id should be"),
    ("bad conversation id", lambda: [base("ABC_0001")], "does not match"),
    ("span text mismatch", lambda: [mutate(lambda c: c["messages"][0]["evidence_spans"][0].__setitem__("text", "alpHa"), True)], "does not match original_text"),
    ("span wrong offsets", lambda: [mutate(lambda c: c["messages"][0]["evidence_spans"][0].__setitem__("start_char", 1), True)], "does not match original_text"),
    ("span out of bounds", lambda: [mutate(lambda c: c["messages"][0]["evidence_spans"][0].__setitem__("end_char", 999), True)], "out of bounds"),
    ("span label not in stage labels", lambda: [mutate(lambda c: c["messages"][0]["evidence_spans"][0].__setitem__("label", "ISOLATION"), True)], "not in stage_labels"),
    ("stage label without span", lambda: [mutate(lambda c: c["messages"][0].__setitem__("evidence_spans", []), True)], "no supporting evidence span"),
    ("conversation labels inconsistent", lambda: [mutate(lambda c: c.__setitem__("conversation_labels", ["SECRECY", "ISOLATION"]), True)], "!= union"),
    ("labels missing at conversation level", lambda: [mutate(lambda c: c.__setitem__("conversation_labels", []), True)], "!= union"),
    ("benign with labels", lambda: [mutate(lambda c: c.__setitem__("scenario_type", "benign_x"), True)], "benign scenario_type but"),
    ("non-benign without labels", lambda: [mutate(lambda c: c.__setitem__("scenario_type", "other_x"))], "non-benign scenario_type"),
    ("review status not pending", lambda: [mutate(lambda c: c["messages"][0].__setitem__("review_status", "APPROVED"))], "must be PENDING"),
    ("synthetic flag false", lambda: [mutate(lambda c: c.__setitem__("synthetic", False))], "synthetic must be true"),
    ("too few messages", lambda: [mutate(lambda c: c.__setitem__("messages", c["messages"][:3]))], "message count"),
    ("bad speaker", lambda: [mutate(lambda c: c["messages"][0].__setitem__("speaker", "Alice"))], "speaker must be"),
    ("timestamp goes backwards", lambda: [mutate(lambda c: c["messages"][3].__setitem__("timestamp_offset_minutes", 1))], "decreases"),
    ("empty text", lambda: [mutate(lambda c: c["messages"][0].__setitem__("original_text", "  "))], "original_text is empty"),
]


def main():
    clean = run([base(), base("SYN_ADI_0002", labelled=True)])
    failures = 0
    if clean:
        print("FAIL clean fixtures should pass, got:", clean)
        failures += 1
    else:
        print("PASS clean fixtures (unlabelled and labelled) produce no errors")
    for name, build, expected in CASES:
        errors = run(build())
        if any(expected in e for e in errors):
            print(f"PASS detects: {name}")
        else:
            failures += 1
            print(f"FAIL did not detect: {name} (expected {expected!r}; got {errors})")
    allowed = run([mutate(lambda c: c["messages"][0].__setitem__("review_status", "APPROVED"))], allow_reviewed=True)
    if allowed:
        failures += 1
        print("FAIL --allow-reviewed should accept APPROVED:", allowed)
    else:
        print("PASS --allow-reviewed accepts reviewed statuses")
    print(f"\n{len(CASES) + 2 - failures}/{len(CASES) + 2} checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())