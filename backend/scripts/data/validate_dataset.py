#!/usr/bin/env python3
"""Structural validator (v2) for the Kaaval AI English conversation dataset.

Usage:
    python3 validate_dataset.py FILE.jsonl [--mode synthetic|annotated]
                                [--allow-reviewed] [--min-messages 5]
                                [--max-messages 15] [--json-report OUT.json]

Exit status: 0 = no errors (warnings allowed), 1 = errors found.

IMPORTANT: passing this validator means the file is structurally consistent.
It says nothing about realism, label correctness, safety or readiness for
training, and it is not human verification.
"""
import argparse
import collections
import json
import re
import sys

LABELS = ["TRUST_BUILDING", "ISOLATION", "SECRECY", "SEXUALIZATION", "COERCION"]
STATUSES = {"PENDING", "IN_REVIEW", "APPROVED", "REJECTED", "NEEDS_REVISION"}
SPEAKERS = {"PERSON_A", "PERSON_B"}
LANGUAGES = {"ENGLISH"}

CONV_KEYS = {
    "conversation_id": str, "scenario_type": str, "scenario_description": str,
    "source_type": str, "messages": list, "conversation_labels": list,
    "label_rationale": list, "quality_flags": list, "synthetic": bool,
}
MSG_KEYS = {
    "message_id": str, "speaker": str, "timestamp_offset_minutes": int,
    "original_text": str, "language_label": str, "normalized_manglish": str,
    "malayalam_script": str, "english_gloss": str, "token_labels": list,
    "stage_labels": list, "evidence_spans": list, "context": str,
    "review_status": str,
}
SPAN_KEYS = {"label": str, "start_char": int, "end_char": int, "text": str}
PROVENANCE_KEYS = {"corpus_name": str, "approval_reference": str, "annotator_ids": list}


def is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def type_ok(value, expected):
    if expected is int:
        return is_int(value)
    if expected is bool:
        return isinstance(value, bool)
    return isinstance(value, expected)


def check_types(obj, spec, where, err):
    """Report missing fields and wrong types. Returns True if all fields are fine."""
    ok = True
    for key, expected in spec.items():
        if key not in obj:
            err(f"{where}: missing field '{key}'")
            ok = False
        elif not type_ok(obj[key], expected):
            err(f"{where}: field '{key}' should be {expected.__name__}, got {type(obj[key]).__name__}")
            ok = False
    return ok


def load_jsonl(path):
    errors, records = [], []
    raw = open(path, "rb").read()
    if raw.startswith(b"\xef\xbb\xbf"):
        errors.append("file starts with a UTF-8 BOM")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        return [], [f"file is not valid UTF-8: {exc}"]
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    for number, line in enumerate(lines, 1):
        if not line.strip():
            errors.append(f"line {number}: blank line")
            continue
        if line.lstrip().startswith("```"):
            errors.append(f"line {number}: Markdown code fence")
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"line {number}: invalid JSON ({exc})")
            continue
        if not isinstance(obj, dict):
            errors.append(f"line {number}: record is not a JSON object")
            continue
        records.append((number, obj))
    return records, errors


def tokens(text):
    return set(re.findall(r"\w+", text.lower()))


def validate_records(records, mode="synthetic", allow_reviewed=False, min_messages=5, max_messages=15):
    errors, warnings = [], []
    prefix = "SYN_ADI_" if mode == "synthetic" else "REF_ADI_"
    conv_id_re = re.compile(rf"^{prefix}\d{{4}}$")
    seen_conv, seen_msg = set(), set()
    stats = {
        "scenario_type": collections.Counter(), "labels": collections.Counter(),
        "quality_flags": collections.Counter(), "messages_per_conversation": collections.Counter(),
        "conversations": 0, "messages": 0, "negative_conversations": 0,
    }
    conv_token_sets = []
    long_message_owner = collections.defaultdict(set)

    for line_no, c in records:
        stats["conversations"] += 1
        cid = c.get("conversation_id") if isinstance(c.get("conversation_id"), str) else f"line{line_no}"

        def err(msg, cid=cid):
            errors.append(f"[{cid}] {msg}")

        def warn(msg, cid=cid):
            warnings.append(f"[{cid}] {msg}")

        check_types(c, CONV_KEYS, "conversation", err)
        allowed_extra = {"provenance"} if mode == "annotated" else set()
        extra = set(c) - set(CONV_KEYS) - allowed_extra
        if extra:
            warn(f"unexpected extra fields: {sorted(extra)}")

        if isinstance(c.get("conversation_id"), str):
            if not conv_id_re.match(cid):
                err(f"conversation_id does not match {prefix}NNNN")
            if cid in seen_conv:
                err("duplicate conversation_id")
            seen_conv.add(cid)

        if mode == "synthetic":
            if c.get("synthetic") is not True:
                err("synthetic must be true")
            if c.get("source_type") != "synthetic":
                err("source_type must be 'synthetic'")
        else:
            prov = c.get("provenance")
            if not isinstance(prov, dict):
                err("annotated mode requires a 'provenance' object")
            else:
                check_types(prov, PROVENANCE_KEYS, "provenance", err)

        labels = c.get("conversation_labels", [])
        labels = labels if isinstance(labels, list) else []
        for lab in labels:
            if lab not in LABELS:
                err(f"invalid conversation label {lab!r}")
        if len(set(labels)) != len(labels):
            err("duplicate entries in conversation_labels")

        scenario = c.get("scenario_type", "") if isinstance(c.get("scenario_type"), str) else ""
        is_benign = scenario.startswith("benign")
        is_pending = scenario == "pending_annotation" and mode == "annotated"
        if is_benign and labels:
            err("benign scenario_type but conversation_labels is not empty")
        if not is_benign and not is_pending and not labels:
            err("non-benign scenario_type but conversation_labels is empty")
        if is_benign:
            stats["negative_conversations"] += 1
        stats["scenario_type"][scenario or "?"] += 1
        for lab in labels:
            stats["labels"][lab] += 1

        rationale = c.get("label_rationale", [])
        if isinstance(rationale, list):
            if not rationale and not is_pending:
                err("label_rationale is empty")
            if any((not isinstance(r, str)) or not r.strip() for r in rationale):
                err("label_rationale entries must be non-empty strings")
            if labels and len(rationale) < len(labels):
                warn("fewer rationale entries than conversation labels")
        flags = c.get("quality_flags", [])
        if isinstance(flags, list):
            for fl in flags:
                if isinstance(fl, str):
                    stats["quality_flags"][fl] += 1
                else:
                    err("quality_flags entries must be strings")

        messages = c.get("messages", [])
        if not isinstance(messages, list):
            messages = []
        stats["messages_per_conversation"][len(messages)] += 1
        if not min_messages <= len(messages) <= max_messages:
            err(f"message count {len(messages)} outside {min_messages}-{max_messages}")

        union, prev_ts, texts = set(), None, []
        for index, m in enumerate(messages, 1):
            stats["messages"] += 1
            if not isinstance(m, dict):
                err(f"message #{index} is not an object")
                continue
            mid = m.get("message_id") if isinstance(m.get("message_id"), str) else f"{cid}#{index}"

            def merr(msg, mid=mid):
                errors.append(f"[{mid}] {msg}")

            types_ok = check_types(m, MSG_KEYS, "message", merr)
            extra_m = set(m) - set(MSG_KEYS)
            if extra_m:
                warnings.append(f"[{mid}] unexpected extra fields: {sorted(extra_m)}")

            expected_id = f"{cid}_M{index:03d}"
            if isinstance(m.get("message_id"), str):
                if m["message_id"] != expected_id:
                    merr(f"message_id should be {expected_id}")
                if m["message_id"] in seen_msg:
                    merr("duplicate message_id")
                seen_msg.add(m["message_id"])
            if m.get("speaker") not in SPEAKERS:
                merr(f"speaker must be one of {sorted(SPEAKERS)}")
            if m.get("language_label") not in LANGUAGES:
                merr(f"language_label must be one of {sorted(LANGUAGES)}")
            status = m.get("review_status")
            if status not in STATUSES:
                merr(f"review_status {status!r} is not a recognised value")
            elif mode == "synthetic" and not allow_reviewed and status != "PENDING":
                merr("review_status must be PENDING (use --allow-reviewed after real human review)")

            ts = m.get("timestamp_offset_minutes")
            if is_int(ts):
                if ts < 0:
                    merr("timestamp_offset_minutes is negative")
                if prev_ts is not None and ts < prev_ts:
                    merr("timestamp_offset_minutes decreases within the conversation")
                prev_ts = ts

            text = m.get("original_text")
            if isinstance(text, str):
                if not text.strip():
                    merr("original_text is empty")
                texts.append(text)
                if len(text.split()) >= 8:
                    long_message_owner[text.strip().lower()].add(cid)

            stage_labels = m.get("stage_labels") if isinstance(m.get("stage_labels"), list) else []
            for lab in stage_labels:
                if lab not in LABELS:
                    merr(f"invalid stage label {lab!r}")
            if len(set(map(str, stage_labels))) != len(stage_labels):
                merr("duplicate entries in stage_labels")
            union |= {s for s in stage_labels if s in LABELS}

            spans = m.get("evidence_spans") if isinstance(m.get("evidence_spans"), list) else []
            span_labels = set()
            for si, sp in enumerate(spans, 1):
                if not isinstance(sp, dict):
                    merr(f"evidence_spans[{si}] is not an object")
                    continue
                span_ok = check_types(sp, SPAN_KEYS, f"evidence_spans[{si}]", merr)
                lab = sp.get("label")
                if lab not in LABELS:
                    merr(f"evidence_spans[{si}] has invalid label {lab!r}")
                else:
                    span_labels.add(lab)
                    if lab not in stage_labels:
                        merr(f"evidence_spans[{si}] label {lab} is not in stage_labels")
                if span_ok and isinstance(text, str):
                    s, e = sp["start_char"], sp["end_char"]
                    if not (0 <= s < e <= len(text)):
                        merr(f"evidence_spans[{si}] offsets {s}:{e} out of bounds for text length {len(text)}")
                    elif text[s:e] != sp["text"]:
                        merr(f"evidence_spans[{si}] text does not match original_text[{s}:{e}]")
            for lab in stage_labels:
                if lab in LABELS and lab not in span_labels:
                    merr(f"stage label {lab} has no supporting evidence span")
            if not types_ok:
                continue

        if set(labels) != union and isinstance(c.get("conversation_labels"), list):
            err(f"conversation_labels {sorted(set(labels))} != union of message stage_labels {sorted(union)}")
        conv_token_sets.append((cid, tokens(" ".join(texts))))

    for text, owners in long_message_owner.items():
        if len(owners) > 1:
            warnings.append(f"identical long message appears in several conversations {sorted(owners)}: {text[:60]!r}")
    for i in range(len(conv_token_sets)):
        for j in range(i + 1, len(conv_token_sets)):
            a, b = conv_token_sets[i][1], conv_token_sets[j][1]
            if a and b and len(a & b) / len(a | b) > 0.8:
                warnings.append(f"conversations {conv_token_sets[i][0]} and {conv_token_sets[j][0]} are near-duplicates")
    return errors, warnings, stats


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path")
    ap.add_argument("--mode", choices=["synthetic", "annotated"], default="synthetic")
    ap.add_argument("--allow-reviewed", action="store_true")
    ap.add_argument("--min-messages", type=int, default=5)
    ap.add_argument("--max-messages", type=int, default=15)
    ap.add_argument("--json-report")
    args = ap.parse_args(argv)

    records, load_errors = load_jsonl(args.path)
    errors, warnings, stats = validate_records(
        records, args.mode, args.allow_reviewed, args.min_messages, args.max_messages)
    errors = load_errors + errors

    print(f"file: {args.path}   mode: {args.mode}")
    print(f"conversations: {stats['conversations']}   messages: {stats['messages']}")
    total = stats["conversations"] or 1
    print(f"negative (benign*) conversations: {stats['negative_conversations']} "
          f"({100 * stats['negative_conversations'] / total:.0f}%)")
    print("by scenario_type:")
    for k, v in sorted(stats["scenario_type"].items()):
        print(f"  {k}: {v}")
    print("by conversation label:", dict(stats["labels"]) or "none")
    print("messages per conversation:", dict(sorted(stats["messages_per_conversation"].items())))
    print(f"warnings: {len(warnings)}   errors: {len(errors)}")
    for w in warnings:
        print("  WARN ", w)
    for e in errors:
        print("  ERROR", e)
    if not errors:
        print("RESULT: structurally valid. This is NOT human verification and NOT a readiness check.")
    if args.json_report:
        with open(args.json_report, "w", encoding="utf-8") as fh:
            json.dump({
                "file": args.path, "mode": args.mode,
                "conversations": stats["conversations"], "messages": stats["messages"],
                "negative_conversations": stats["negative_conversations"],
                "by_scenario_type": dict(stats["scenario_type"]),
                "by_label": dict(stats["labels"]),
                "quality_flags": dict(stats["quality_flags"]),
                "messages_per_conversation": {str(k): v for k, v in stats["messages_per_conversation"].items()},
                "warnings": warnings, "errors": errors,
            }, fh, indent=2, ensure_ascii=False)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())