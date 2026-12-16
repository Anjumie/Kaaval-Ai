"""Non-destructive D2 conversion adapter for KAAVAL-AI English and pilot datasets.

This module bridges Aditya's English synthetic dataset format and updated
annotator spreadsheet templates into Nikitha's official KAAVAL-AI D2 schema and
validation pipeline without modifying original dataset files or rewriting
existing `ml/data/*` modules.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Mapping, Optional, Sequence

import openpyxl

from .annotate import (
    DEFAULT_GUIDELINE_VERSION,
    TEMPLATE_COLUMNS,
    generate_annotation_template_csv,
    prepare_annotator_workspace,
)
from .audit import audit_annotator_packet, audit_dataset_directory
from .leakage import detect_leakage
from .schemas import (
    AnnotationLabel,
    AnnotationSource,
    AnnotatorSubmission,
    ConversationRecord,
    GroomingStage,
    MessageRecord,
    MessageStageAnnotation,
    UnknownReason,
    compute_text_sha256,
    validate_identifier,
    with_dataset_text_hash,
)
from .split import split_conversations
from .validate import (
    _expected_pairs,
    load_config,
    validate_config,
    validate_conversation,
    validate_root_integrity,
)

STAGE_NAME_MAP: dict[str, GroomingStage] = {
    "TRUST_BUILDING": GroomingStage.TRUST,
    "TRUST": GroomingStage.TRUST,
    "ISOLATION": GroomingStage.ISOLATION,
    "SECRECY": GroomingStage.SECRECY,
    "SEXUALIZATION": GroomingStage.SEXUALIZATION,
    "COERCION": GroomingStage.COERCION,
}

LANGUAGE_STYLE_MAP: dict[str, str] = {
    "ENGLISH": "EN",
    "EN": "EN",
    "MANGLISH": "MANGLISH",
    "ML_SCRIPT": "ML_SCRIPT",
    "MIXED_EN_ML": "MIXED_EN_ML",
}

DEFAULT_AUTHOR_ID = "aditya_english_authoring"


class AdapterError(ValueError):
    """Raised when adapter configuration or strict conversion checks fail."""


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of an input file for immutability checks."""
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_assignment_registry(path: Path) -> dict[str, Any]:
    """Load the explicit target-actor assignment registry JSON."""
    if not path.is_file():
        raise FileNotFoundError(f"Assignment registry not found: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise AdapterError("Assignment registry must be a JSON object")
    confirmed = data.get("confirmed_assignments")
    pending = data.get("pending_assignments")
    if not isinstance(confirmed, dict) or not isinstance(pending, dict):
        raise AdapterError(
            "Assignment registry must contain 'confirmed_assignments' and 'pending_assignments' objects"
        )
    return data


def load_source_jsonl(path: Path) -> tuple[list[tuple[int, dict[str, Any]]], list[dict[str, Any]]]:
    """Read source JSONL records strictly as UTF-8 without modifying the source file."""
    if not path.is_file():
        raise FileNotFoundError(f"Source JSONL not found: {path}")
    records: list[tuple[int, dict[str, Any]]] = []
    invalid_lines: list[dict[str, Any]] = []
    raw_bytes = path.read_bytes()
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        invalid_lines.append(
            {
                "line_number": 0,
                "conversation_id": None,
                "errors": ["Source file contains a UTF-8 BOM"],
            }
        )
        text = raw_bytes.decode("utf-8-sig")
    else:
        text = raw_bytes.decode("utf-8")

    lines = text.splitlines()
    for line_no, raw_line in enumerate(lines, start=1):
        if not raw_line.strip():
            invalid_lines.append(
                {
                    "line_number": line_no,
                    "conversation_id": None,
                    "errors": ["Blank line in JSONL"],
                }
            )
            continue
        try:
            obj = json.loads(raw_line)
        except json.JSONDecodeError as exc:
            invalid_lines.append(
                {
                    "line_number": line_no,
                    "conversation_id": None,
                    "errors": [f"Invalid JSON: {exc}"],
                }
            )
            continue
        if not isinstance(obj, dict):
            invalid_lines.append(
                {
                    "line_number": line_no,
                    "conversation_id": None,
                    "errors": ["JSONL line must decode to a JSON object"],
                }
            )
            continue
        records.append((line_no, obj))
    return records, invalid_lines


def _safe_filename_slug(conversation_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", conversation_id.strip())


def _extract_language_style(messages: Sequence[Mapping[str, Any]], explicit: Optional[str]) -> str:
    if explicit:
        mapped = LANGUAGE_STYLE_MAP.get(explicit.strip().upper())
        if mapped:
            return mapped
    styles: set[str] = set()
    for msg in messages:
        raw_lang = msg.get("language_label")
        if isinstance(raw_lang, str) and raw_lang.strip():
            mapped = LANGUAGE_STYLE_MAP.get(raw_lang.strip().upper())
            if mapped:
                styles.add(mapped)
    if not styles:
        return "EN"
    if len(styles) == 1:
        return next(iter(styles))
    return "MIXED_EN_ML"


def _build_preserved_sidecar(
    raw_record: Mapping[str, Any],
    *,
    source_file: str,
    line_number: int,
    assignment_status: str,
    target_actor_id: Optional[str],
) -> dict[str, Any]:
    """Build a lossless archive preserving every field from the original English record."""
    raw_messages = raw_record.get("messages")
    preserved_messages: list[dict[str, Any]] = []
    if isinstance(raw_messages, list):
        for msg in raw_messages:
            if isinstance(msg, Mapping):
                msg_copy = dict(msg)
                orig_text = msg_copy.get("original_text")
                if isinstance(orig_text, str):
                    msg_copy["original_text_sha256"] = compute_text_sha256(orig_text)
                preserved_messages.append(msg_copy)

    return {
        "source_file": source_file,
        "line_number": line_number,
        "assignment_status": assignment_status,
        "confirmed_target_actor_id": target_actor_id,
        "conversation_id": raw_record.get("conversation_id"),
        "scenario_type": raw_record.get("scenario_type"),
        "scenario_description": raw_record.get("scenario_description"),
        "source_type": raw_record.get("source_type"),
        "synthetic": raw_record.get("synthetic"),
        "conversation_labels": raw_record.get("conversation_labels"),
        "label_rationale": raw_record.get("label_rationale"),
        "quality_flags": raw_record.get("quality_flags"),
        "extra_conversation_fields": {
            k: v
            for k, v in raw_record.items()
            if k
            not in {
                "conversation_id",
                "scenario_type",
                "scenario_description",
                "source_type",
                "messages",
                "conversation_labels",
                "label_rationale",
                "quality_flags",
                "synthetic",
            }
        },
        "messages": preserved_messages,
        "human_verified": False,
    }


def _canonical_record_sha256(raw_record: Mapping[str, Any]) -> str:
    """Compute a deterministic SHA-256 fingerprint for duplicate-record comparison."""
    canonical = json.dumps(raw_record, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return compute_text_sha256(canonical)


def _validate_source_structure(raw_record: Mapping[str, Any]) -> list[str]:
    """Validate structural source requirements independent of D2 target assignment."""
    errors: list[str] = []
    cid_raw = raw_record.get("conversation_id")
    if not isinstance(cid_raw, str) or not cid_raw.strip():
        return ["Missing or empty conversation_id"]
    try:
        cid = validate_identifier(cid_raw)
    except Exception as exc:
        return [f"Invalid conversation_id {cid_raw!r}: {exc}"]

    raw_messages = raw_record.get("messages")
    if not isinstance(raw_messages, list) or not raw_messages:
        errors.append(f"{cid}: messages must be a non-empty list")
        return errors

    seen_msg_ids: set[str] = set()
    prev_ts: Optional[int] = None

    for idx, msg in enumerate(raw_messages, start=1):
        if not isinstance(msg, Mapping):
            errors.append(f"{cid}: message #{idx} is not a JSON object")
            continue

        mid_raw = msg.get("message_id")
        if not isinstance(mid_raw, str) or not mid_raw.strip():
            errors.append(f"{cid}: message #{idx} missing message_id")
            continue
        try:
            mid = validate_identifier(mid_raw)
        except Exception as exc:
            errors.append(f"{cid}: message #{idx} invalid message_id {mid_raw!r}: {exc}")
            continue

        if mid in seen_msg_ids:
            errors.append(f"{cid}/{mid}: duplicate message_id within conversation")
        seen_msg_ids.add(mid)

        is_system = bool(msg.get("is_system", False))
        speaker_raw = msg.get("speaker_id") if "speaker_id" in msg else msg.get("speaker")
        if not is_system:
            if not isinstance(speaker_raw, str) or not speaker_raw.strip():
                errors.append(f"{cid}/{mid}: non-system message missing speaker_id")
            else:
                try:
                    validate_identifier(speaker_raw)
                except Exception as exc:
                    errors.append(f"{cid}/{mid}: invalid speaker_id {speaker_raw!r}: {exc}")

        text_raw = msg.get("content") if "content" in msg else msg.get("original_text")
        if not isinstance(text_raw, str) or not text_raw.strip():
            errors.append(f"{cid}/{mid}: message text is empty")

        ts_offset = msg.get("timestamp_offset_minutes")
        if ts_offset is not None:
            if type(ts_offset) is not int:
                errors.append(f"{cid}/{mid}: timestamp_offset_minutes must be an integer")
            elif ts_offset < 0:
                errors.append(f"{cid}/{mid}: timestamp_offset_minutes cannot be negative")
            elif prev_ts is not None and ts_offset < prev_ts:
                errors.append(
                    f"{cid}/{mid}: timestamp_offset_minutes decreases ({ts_offset} < {prev_ts})"
                )
            else:
                prev_ts = ts_offset

        review_status = msg.get("review_status")
        stage_labels = msg.get("stage_labels")
        if isinstance(stage_labels, list) and stage_labels and review_status == "PENDING":
            errors.append(
                f"{cid}/{mid}: PENDING message carries non-empty stage_labels {stage_labels!r}"
            )

    return errors


def _validate_and_convert_record(
    raw_record: Mapping[str, Any],
    *,
    assignment: Mapping[str, Any],
) -> tuple[Optional[dict[str, Any]], list[dict[str, Any]], list[str]]:
    """
    Validate a single source conversation against a confirmed assignment and D2 schemas.
    Never infers target_actor_id or invents annotation labels.
    """
    errors: list[str] = []
    cid_raw = raw_record.get("conversation_id")
    if not isinstance(cid_raw, str) or not cid_raw.strip():
        return None, [], ["Missing or empty conversation_id"]
    cid = validate_identifier(cid_raw)

    # Reject ambiguous or multiple target declarations if present on raw source.
    if "target_actor_ids" in raw_record:
        raw_targets = raw_record.get("target_actor_ids")
        if not isinstance(raw_targets, list) or len(raw_targets) != 1:
            errors.append(f"{cid}: D2 requires exactly one target_actor_id")

    target_actor_raw = assignment.get("target_actor_id")
    if not isinstance(target_actor_raw, str) or not target_actor_raw.strip():
        errors.append(f"{cid}: confirmed assignment is missing target_actor_id")
        return None, [], errors
    target_actor_id = validate_identifier(target_actor_raw)

    if "target_actor_id" in raw_record and raw_record.get("target_actor_id") is not None:
        src_target = str(raw_record["target_actor_id"]).strip()
        if src_target != target_actor_id:
            errors.append(
                f"{cid}: source target_actor_id {src_target!r} conflicts with confirmed assignment {target_actor_id!r}"
            )

    raw_messages = raw_record.get("messages")
    if not isinstance(raw_messages, list) or not raw_messages:
        errors.append(f"{cid}: messages must be a non-empty list")
        return None, [], errors

    speaker_roles = assignment.get("speaker_roles") or {}
    if isinstance(speaker_roles, Mapping) and speaker_roles:
        declared_targets = [
            spk for spk, role in speaker_roles.items() if role == "target_actor"
        ]
        if declared_targets != [target_actor_id]:
            errors.append(
                f"{cid}: speaker_roles must designate exactly {[target_actor_id]} as target_actor, got {declared_targets}"
            )

    d2_messages: list[MessageRecord] = []
    lang_sidecar_rows: list[dict[str, Any]] = []
    non_system_speakers: set[str] = set()
    prev_ts: Optional[int] = None

    for idx, msg in enumerate(raw_messages, start=1):
        if not isinstance(msg, Mapping):
            errors.append(f"{cid}: message #{idx} is not a JSON object")
            continue

        mid_raw = msg.get("message_id")
        if not isinstance(mid_raw, str) or not mid_raw.strip():
            errors.append(f"{cid}: message #{idx} missing message_id")
            continue
        mid = validate_identifier(mid_raw)

        is_system = bool(msg.get("is_system", False))
        speaker_raw = msg.get("speaker_id") if "speaker_id" in msg else msg.get("speaker")
        if is_system:
            speaker_id = None
        else:
            if not isinstance(speaker_raw, str) or not speaker_raw.strip():
                errors.append(f"{cid}/{mid}: non-system message missing speaker_id")
                continue
            speaker_id = validate_identifier(speaker_raw)
            non_system_speakers.add(speaker_id)
            if isinstance(speaker_roles, Mapping) and speaker_roles and speaker_id not in speaker_roles:
                errors.append(
                    f"{cid}/{mid}: speaker {speaker_id!r} not declared in confirmed speaker_roles {sorted(speaker_roles)}"
                )

        text_raw = msg.get("content") if "content" in msg else msg.get("original_text")
        if not isinstance(text_raw, str) or not text_raw.strip():
            errors.append(f"{cid}/{mid}: message text is empty")
            continue

        ts_offset = msg.get("timestamp_offset_minutes")
        if ts_offset is not None:
            if type(ts_offset) is not int:
                errors.append(f"{cid}/{mid}: timestamp_offset_minutes must be an integer")
            elif ts_offset < 0:
                errors.append(f"{cid}/{mid}: timestamp_offset_minutes cannot be negative")
            elif prev_ts is not None and ts_offset < prev_ts:
                errors.append(f"{cid}/{mid}: timestamp_offset_minutes decreases ({ts_offset} < {prev_ts})")
            else:
                prev_ts = ts_offset

        # Check review_status vs label provenance consistency.
        review_status = msg.get("review_status")
        stage_labels = msg.get("stage_labels")
        if isinstance(stage_labels, list) and stage_labels and review_status == "PENDING":
            errors.append(
                f"{cid}/{mid}: PENDING message carries non-empty stage_labels {stage_labels!r}"
            )

        orig_hash = compute_text_sha256(text_raw)

        try:
            msg_record = MessageRecord(
                message_id=mid,
                speaker_id=speaker_id,
                content=text_raw,
                is_system=is_system,
                original_evidence_sha256=orig_hash,
            )
            msg_record = with_dataset_text_hash(msg_record)
            d2_messages.append(msg_record)
        except Exception as exc:
            errors.append(f"{cid}/{mid}: MessageRecord validation failed: {exc}")
            continue

        raw_lang = msg.get("language_label")
        mapped_lang = (
            LANGUAGE_STYLE_MAP.get(str(raw_lang).strip().upper(), "EN")
            if isinstance(raw_lang, str) and raw_lang.strip()
            else _extract_language_style([msg], assignment.get("language_style"))
        )
        lang_sidecar_rows.append(
            {
                "conversation_id": cid,
                "message_id": mid,
                "language_script": mapped_lang,
                "source": "human_metadata",
            }
        )

    if non_system_speakers and target_actor_id not in non_system_speakers:
        errors.append(
            f"{cid}: confirmed target_actor_id {target_actor_id!r} not found among speakers {sorted(non_system_speakers)}"
        )

    if errors:
        return None, [], errors

    template_family = assignment.get("template_family") or f"adi-fam-{_safe_filename_slug(cid)}"
    root_conversation_id = assignment.get("root_conversation_id")
    guideline_version = str(assignment.get("guideline_version") or DEFAULT_GUIDELINE_VERSION)
    author_id = str(assignment.get("author_id") or DEFAULT_AUTHOR_ID)
    language_style = _extract_language_style(raw_messages, assignment.get("language_style"))

    synthetic_flag = raw_record.get("synthetic")
    if synthetic_flag is None:
        synthetic_flag = raw_record.get("source_type") == "synthetic"
    if synthetic_flag is not True:
        errors.append(f"{cid}: synthetic source flag must be true for synthetic dataset integration")
        return None, [], errors

    try:
        conv_record = ConversationRecord(
            conversation_id=cid,
            target_actor_id=target_actor_id,
            messages=d2_messages,
            template_family=template_family,
            root_conversation_id=root_conversation_id,
        )
    except Exception as exc:
        errors.append(f"{cid}: ConversationRecord validation failed: {exc}")
        return None, [], errors

    envelope = {
        "authoring_metadata": {
            "conversation_id": conv_record.conversation_id,
            "template_family": conv_record.template_family,
            "root_conversation_id": conv_record.root_conversation_id,
            "language_style": language_style,
            "target_actor_id": conv_record.target_actor_id,
            "author_id": author_id,
            "synthetic": True,
            "guideline_version": guideline_version,
        },
        "d2_conversation": conv_record.model_dump(mode="json"),
    }
    return envelope, lang_sidecar_rows, []


def _load_xlsx_rows(xlsx_path: Path, sheet_name: Optional[str] = None) -> list[dict[str, str]]:
    """Load rows from an Excel annotator template (.xlsx) preserving blank cells as ''."""
    if not xlsx_path.is_file():
        raise FileNotFoundError(f"Excel template not found: {xlsx_path}")
    wb = openpyxl.load_workbook(xlsx_path, data_only=True, read_only=True)
    try:
        ws = wb[sheet_name] if sheet_name else wb.active
        row_iter = ws.iter_rows(values_only=True)
        try:
            header_raw = next(row_iter)
        except StopIteration as exc:
            raise AdapterError(f"{xlsx_path.name}: Excel worksheet is empty") from exc
        headers = [str(cell).strip() if cell is not None else "" for cell in header_raw]
        if tuple(headers) != TEMPLATE_COLUMNS:
            raise AdapterError(
                f"{xlsx_path.name}: columns {headers!r} do not match expected D2 TEMPLATE_COLUMNS {list(TEMPLATE_COLUMNS)!r}"
            )
        rows: list[dict[str, str]] = []
        for values in row_iter:
            if all(v is None or str(v).strip() == "" for v in values):
                continue
            row_dict: dict[str, str] = {}
            for col_name, cell_val in zip(headers, values):
                row_dict[col_name] = "" if cell_val is None else str(cell_val)
            rows.append(row_dict)
        return rows
    finally:
        wb.close()


def convert_xlsx_to_d2_submissions(
    xlsx_path: Path,
    d2_conversations: Sequence[ConversationRecord],
    *,
    annotator_id: str,
    label_source: AnnotationSource = AnnotationSource.INDEPENDENT_HUMAN_ANNOTATOR,
    annotated_at: Optional[datetime] = None,
    guideline_version: str = DEFAULT_GUIDELINE_VERSION,
    sheet_name: Optional[str] = None,
) -> tuple[list[AnnotatorSubmission], list[dict[str, str]], list[str]]:
    """
    Validate a completed Excel (.xlsx) annotator workbook against D2 ConversationRecords.
    Strictly enforces D2 rules:
    - Never converts blank labels into `absent` or `not_applicable`.
    - Rejects literal `"blank"` or unexpected values in `unknown_reason`.
    - Enforces `unknown_reason` allowlist on `unknown` labels.
    - Enforces `not_applicable` on non-target non-system messages and forbids it on target messages.
    Returns `(valid_submissions, qualitative_notes, validation_errors)`.
    """
    clean_annotator = validate_identifier(annotator_id)
    ts = annotated_at if annotated_at is not None else datetime.now(timezone.utc)
    if ts.tzinfo is None or ts.utcoffset() is None:
        raise AdapterError("annotated_at must be timezone-aware")

    errors: list[str] = []
    try:
        rows = _load_xlsx_rows(xlsx_path, sheet_name=sheet_name)
    except Exception as exc:
        return [], [], [str(exc)]

    conv_by_id = {conv.conversation_id: conv for conv in d2_conversations}
    msg_lookup: dict[tuple[str, str], MessageRecord] = {
        (conv.conversation_id, msg.message_id): msg
        for conv in d2_conversations
        for msg in conv.messages
    }

    seen_triples: set[tuple[str, str, GroomingStage]] = set()
    anns_by_conv: dict[str, list[MessageStageAnnotation]] = defaultdict(list)
    gver_by_conv: dict[str, str] = {}
    qualitative_notes: list[dict[str, str]] = []

    for row_idx, row in enumerate(rows, start=2):
        cid = row["conversation_id"].strip()
        mid = row["message_id"].strip()
        spk_raw = row["speaker_id"].strip()
        role_raw = row["actor_role"].strip()
        gver_raw = row["guideline_version"].strip() or guideline_version
        text_orig = row["text_original"]
        sha_raw = row["text_sha256"].strip().lower()
        dim_raw = row["dimension"].strip()
        lbl_raw = row["label"].strip()
        reason_raw = row["unknown_reason"].strip()
        note_raw = row["notes"].strip()

        conv = conv_by_id.get(cid)
        if conv is None:
            errors.append(f"Row {row_idx}: unknown conversation_id {cid!r}")
            continue
        if cid in gver_by_conv and gver_by_conv[cid] != gver_raw:
            errors.append(f"Row {row_idx} ({cid}): inconsistent guideline_version {gver_raw!r}")
        gver_by_conv.setdefault(cid, gver_raw)

        msg = msg_lookup.get((cid, mid))
        if msg is None:
            errors.append(f"Row {row_idx} ({cid}/{mid}): unknown message_id")
            continue
        if msg.is_system:
            errors.append(f"Row {row_idx} ({cid}/{mid}): system message cannot appear in annotation template")
            continue

        expected_role = "target_actor" if msg.speaker_id == conv.target_actor_id else "non_target"
        if spk_raw != (msg.speaker_id or ""):
            errors.append(
                f"Row {row_idx} ({cid}/{mid}): speaker_id {spk_raw!r} does not match D2 {msg.speaker_id!r}"
            )
            continue
        if role_raw != expected_role:
            errors.append(
                f"Row {row_idx} ({cid}/{mid}): actor_role {role_raw!r} does not match {expected_role!r}"
            )
            continue
        if text_orig != msg.content:
            errors.append(f"Row {row_idx} ({cid}/{mid}): text_original was altered or truncated")
            continue
        if sha_raw != (msg.dataset_text_sha256 or compute_text_sha256(msg.content)):
            errors.append(f"Row {row_idx} ({cid}/{mid}): text_sha256 mismatch")
            continue

        try:
            stage = GroomingStage(dim_raw)
        except ValueError:
            errors.append(f"Row {row_idx} ({cid}/{mid}): invalid dimension {dim_raw!r}")
            continue

        triple = (cid, mid, stage)
        if triple in seen_triples:
            errors.append(f"Row {row_idx} ({cid}/{mid}/{stage.value}): duplicate message-dimension row")
            continue
        seen_triples.add(triple)

        if not lbl_raw:
            errors.append(
                f"Row {row_idx} ({cid}/{mid}/{stage.value}, {expected_role}): blank label is not permitted (must not auto-infer absent or not_applicable)"
            )
            continue

        try:
            label = AnnotationLabel(lbl_raw)
        except ValueError:
            errors.append(f"Row {row_idx} ({cid}/{mid}/{stage.value}): invalid label {lbl_raw!r}")
            continue

        if expected_role == "target_actor" and label == AnnotationLabel.NOT_APPLICABLE:
            errors.append(
                f"Row {row_idx} ({cid}/{mid}/{stage.value}): target_actor cannot use not_applicable"
            )
            continue
        if expected_role == "non_target" and label != AnnotationLabel.NOT_APPLICABLE:
            errors.append(
                f"Row {row_idx} ({cid}/{mid}/{stage.value}): non_target must use not_applicable, got {label.value!r}"
            )
            continue

        unknown_reason: Optional[UnknownReason] = None
        if label == AnnotationLabel.UNKNOWN:
            if not reason_raw:
                errors.append(
                    f"Row {row_idx} ({cid}/{mid}/{stage.value}): unknown label requires unknown_reason"
                )
                continue
            try:
                unknown_reason = UnknownReason(reason_raw)
            except ValueError:
                errors.append(
                    f"Row {row_idx} ({cid}/{mid}/{stage.value}): invalid unknown_reason {reason_raw!r}"
                )
                continue
        elif reason_raw:
            errors.append(
                f"Row {row_idx} ({cid}/{mid}/{stage.value}): unknown_reason {reason_raw!r} is only permitted when label='unknown'"
            )
            continue

        anns_by_conv[cid].append(
            MessageStageAnnotation(
                message_id=mid,
                stage=stage,
                label=label,
                unknown_reason=unknown_reason,
            )
        )
        if note_raw:
            qualitative_notes.append(
                {
                    "annotator_id": clean_annotator,
                    "conversation_id": cid,
                    "message_id": mid,
                    "dimension": stage.value,
                    "notes": note_raw,
                }
            )

    submissions: list[AnnotatorSubmission] = []
    for cid in sorted(conv_by_id.keys()):
        conv = conv_by_id[cid]
        expected_pairs = _expected_pairs(conv)
        conv_anns = anns_by_conv.get(cid, [])
        actual_pairs = {(a.message_id, a.stage) for a in conv_anns}
        missing = expected_pairs - actual_pairs
        if missing:
            errors.append(f"{cid}: missing {len(missing)} valid message-dimension pair(s)")
            continue
        sub = AnnotatorSubmission(
            conversation_id=cid,
            annotator_id=clean_annotator,
            label_source=label_source,
            guideline_version=gver_by_conv.get(cid, guideline_version),
            annotated_at=ts,
            annotations=conv_anns,
        )
        d2_errs = validate_conversation(conv, [sub], [], split="train")
        if d2_errs:
            errors.extend(d2_errs)
            continue
        submissions.append(sub)

    return submissions, qualitative_notes, errors


def run_english_to_d2_adapter(
    *,
    source_jsonl_paths: Sequence[Path],
    assignment_registry_path: Path,
    output_dir: Path,
    report_json_path: Optional[Path] = None,
    report_md_path: Optional[Path] = None,
    pilot_source_dir: Optional[Path] = None,
    xlsx_path: Optional[Path] = None,
    xlsx_annotator_id: str = "annotator_01",
) -> dict[str, Any]:
    """
    Convert confirmed conversations to KAAVAL-AI D2 format without altering original datasets,
    preserve all original fields in a sidecar archive, run Nikitha's D2 validation pipeline,
    and emit a structured conversion report.
    """
    registry = load_assignment_registry(assignment_registry_path)
    confirmed_map: dict[str, dict[str, Any]] = registry["confirmed_assignments"]
    pending_map: dict[str, dict[str, Any]] = registry["pending_assignments"]

    source_hashes_before: dict[str, str] = {}
    all_raw_records: list[tuple[str, int, dict[str, Any]]] = []
    invalid_records: list[dict[str, Any]] = []

    for src_path in source_jsonl_paths:
        source_hashes_before[str(src_path)] = sha256_file(src_path)
        parsed_recs, parse_errors = load_source_jsonl(src_path)
        for err_rec in parse_errors:
            err_rec["source_file"] = str(src_path)
            invalid_records.append(err_rec)
        for line_no, rec in parsed_recs:
            all_raw_records.append((str(src_path), line_no, rec))

    if pilot_source_dir is not None and pilot_source_dir.is_dir():
        for json_path in sorted(pilot_source_dir.glob("*.json")):
            if json_path.name == "authoring_manifest.json":
                continue
            source_hashes_before[str(json_path)] = sha256_file(json_path)
            try:
                raw_obj = json.loads(json_path.read_text(encoding="utf-8"))
                if isinstance(raw_obj, dict) and "d2_conversation" in raw_obj:
                    d2_part = dict(raw_obj["d2_conversation"])
                    meta_part = raw_obj.get("authoring_metadata") or {}
                    merged = {
                        **d2_part,
                        "synthetic": meta_part.get("synthetic", True),
                        "source_type": "synthetic",
                    }
                    all_raw_records.append((str(json_path), 1, merged))
                elif isinstance(raw_obj, dict):
                    all_raw_records.append((str(json_path), 1, raw_obj))
                else:
                    invalid_records.append(
                        {
                            "source_file": str(json_path),
                            "line_number": 1,
                            "conversation_id": None,
                            "errors": ["Pilot JSON must be an object"],
                        }
                    )
            except Exception as exc:
                invalid_records.append(
                    {
                        "source_file": str(json_path),
                        "line_number": 1,
                        "conversation_id": None,
                        "errors": [f"Malformed pilot JSON: {exc}"],
                    }
                )

    successful_conversions: list[dict[str, Any]] = []
    missing_assignments: list[dict[str, Any]] = []
    preserved_sidecars: list[dict[str, Any]] = []
    language_sidecar_rows: list[dict[str, Any]] = []
    converted_conversations: list[ConversationRecord] = []
    manifest_entries: list[dict[str, Any]] = []
    seen_confirmed_cids: set[str] = set()
    seen_conversation_ids: dict[str, dict[str, Any]] = {}
    duplicate_conversation_ids: list[dict[str, Any]] = []

    d2_batch_dir = output_dir / "d2_batch"
    d2_batch_dir.mkdir(parents=True, exist_ok=True)
    # Clean previously generated pilot_conv_* files inside adapter's own output directory only.
    for old_file in d2_batch_dir.glob("pilot_conv_*.json"):
        old_file.unlink()

    for _, (src_file, line_no, raw_rec) in enumerate(all_raw_records, start=1):
        cid = raw_rec.get("conversation_id")
        if not isinstance(cid, str) or not cid.strip():
            invalid_records.append(
                {
                    "source_file": src_file,
                    "line_number": line_no,
                    "conversation_id": None,
                    "error_type": "missing_conversation_id",
                    "errors": ["Missing or empty conversation_id"],
                }
            )
            continue
        cid_clean = cid.strip()
        rec_sha256 = _canonical_record_sha256(raw_rec)

        if cid_clean in seen_conversation_ids:
            first_seen = seen_conversation_ids[cid_clean]
            reason = (
                f"Duplicate conversation_id {cid_clean!r} already seen at "
                f"{first_seen['source_file']}:{first_seen['line_number']}"
            )
            is_identical = rec_sha256 == first_seen["record_sha256"]
            duplicate_conversation_ids.append(
                {
                    "conversation_id": cid_clean,
                    "first_source_file": first_seen["source_file"],
                    "first_line_number": first_seen["line_number"],
                    "first_assignment_status": first_seen["assignment_status"],
                    "duplicate_source_file": src_file,
                    "duplicate_line_number": line_no,
                    "content_identical": is_identical,
                    "reason": reason,
                }
            )
            invalid_records.append(
                {
                    "source_file": src_file,
                    "line_number": line_no,
                    "conversation_id": cid_clean,
                    "error_type": "duplicate_conversation_id",
                    "first_seen": {
                        "source_file": first_seen["source_file"],
                        "line_number": first_seen["line_number"],
                    },
                    "content_identical": is_identical,
                    "errors": [reason],
                }
            )
            continue

        seen_conversation_ids[cid_clean] = {
            "source_file": src_file,
            "line_number": line_no,
            "record_sha256": rec_sha256,
            "assignment_status": "unknown",
        }

        struct_errors = _validate_source_structure(raw_rec)
        if struct_errors:
            seen_conversation_ids[cid_clean]["assignment_status"] = "invalid_record"
            invalid_records.append(
                {
                    "source_file": src_file,
                    "line_number": line_no,
                    "conversation_id": cid_clean,
                    "error_type": "source_structural_error",
                    "errors": struct_errors,
                }
            )
            preserved_sidecars.append(
                _build_preserved_sidecar(
                    raw_rec,
                    source_file=src_file,
                    line_number=line_no,
                    assignment_status="invalid_record",
                    target_actor_id=confirmed_map.get(cid_clean, {}).get("target_actor_id"),
                )
            )
            continue

        if cid_clean in confirmed_map:
            assignment = confirmed_map[cid_clean]
            if assignment.get("status") != "confirmed":
                seen_conversation_ids[cid_clean]["assignment_status"] = "pending_confirmation"
                missing_assignments.append(
                    {
                        "conversation_id": cid_clean,
                        "source_file": src_file,
                        "line_number": line_no,
                        "observed_speakers": sorted(
                            {
                                str(m.get("speaker") or m.get("speaker_id"))
                                for m in (raw_rec.get("messages") or [])
                                if isinstance(m, Mapping) and (m.get("speaker") or m.get("speaker_id"))
                            }
                        ),
                        "status": str(assignment.get("status") or "pending_confirmation"),
                        "reason": "Assignment status is not 'confirmed'.",
                    }
                )
                preserved_sidecars.append(
                    _build_preserved_sidecar(
                        raw_rec,
                        source_file=src_file,
                        line_number=line_no,
                        assignment_status="pending_confirmation",
                        target_actor_id=None,
                    )
                )
                continue

            envelope, lang_rows, rec_errors = _validate_and_convert_record(
                raw_rec, assignment=assignment
            )
            if rec_errors or envelope is None:
                seen_conversation_ids[cid_clean]["assignment_status"] = "invalid_record"
                invalid_records.append(
                    {
                        "source_file": src_file,
                        "line_number": line_no,
                        "conversation_id": cid_clean,
                        "error_type": "d2_conversion_error",
                        "errors": rec_errors,
                    }
                )
                preserved_sidecars.append(
                    _build_preserved_sidecar(
                        raw_rec,
                        source_file=src_file,
                        line_number=line_no,
                        assignment_status="invalid_record",
                        target_actor_id=assignment.get("target_actor_id"),
                    )
                )
                continue

            seen_conversation_ids[cid_clean]["assignment_status"] = "confirmed"
            seen_confirmed_cids.add(cid_clean)
            conv_obj = ConversationRecord.model_validate(envelope["d2_conversation"])
            converted_conversations.append(conv_obj)

            out_filename = f"pilot_conv_{_safe_filename_slug(cid_clean)}.json"
            out_path = d2_batch_dir / out_filename
            out_path.write_text(
                json.dumps(envelope, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )

            meta = envelope["authoring_metadata"]
            manifest_entries.append(
                {
                    "file": out_filename,
                    "conversation_id": conv_obj.conversation_id,
                    "template_family": conv_obj.template_family,
                    "root_conversation_id": conv_obj.root_conversation_id,
                    "language_style": meta["language_style"],
                    "target_actor_id": conv_obj.target_actor_id,
                    "author_id": meta["author_id"],
                    "synthetic": True,
                    "guideline_version": meta["guideline_version"],
                    "scenario_category": raw_rec.get("scenario_type") or assignment.get("scenario_category") or "pilot_synthetic",
                    "source_file": src_file,
                    "human_verified": False,
                }
            )
            language_sidecar_rows.extend(lang_rows)
            preserved_sidecars.append(
                _build_preserved_sidecar(
                    raw_rec,
                    source_file=src_file,
                    line_number=line_no,
                    assignment_status="confirmed",
                    target_actor_id=conv_obj.target_actor_id,
                )
            )
            successful_conversions.append(
                {
                    "conversation_id": conv_obj.conversation_id,
                    "target_actor_id": conv_obj.target_actor_id,
                    "template_family": conv_obj.template_family,
                    "message_count": len(conv_obj.messages),
                    "non_system_message_count": sum(1 for m in conv_obj.messages if not m.is_system),
                    "output_file": str(out_path),
                    "synthetic": True,
                    "human_verified": False,
                }
            )
        else:
            seen_conversation_ids[cid_clean]["assignment_status"] = "pending_confirmation"
            pending_entry = pending_map.get(cid_clean, {})
            observed_speakers = sorted(
                {
                    str(m.get("speaker") or m.get("speaker_id"))
                    for m in (raw_rec.get("messages") or [])
                    if isinstance(m, Mapping) and (m.get("speaker") or m.get("speaker_id"))
                }
            )
            missing_assignments.append(
                {
                    "conversation_id": cid_clean,
                    "source_file": src_file,
                    "line_number": line_no,
                    "observed_speakers": observed_speakers,
                    "status": pending_entry.get("status", "pending_confirmation"),
                    "reason": pending_entry.get(
                        "reason",
                        "No confirmed target_actor_id assignment; target actor is never inferred.",
                    ),
                }
            )
            preserved_sidecars.append(
                _build_preserved_sidecar(
                    raw_rec,
                    source_file=src_file,
                    line_number=line_no,
                    assignment_status="pending_confirmation",
                    target_actor_id=None,
                )
            )

    confirmed_awaiting_source = [
        {
            "conversation_id": cid,
            "target_actor_id": info.get("target_actor_id"),
            "speaker_roles": info.get("speaker_roles"),
            "template_family": info.get("template_family"),
            "guideline_version": info.get("guideline_version"),
            "observed_message_ids_in_annotator_01_pdf": info.get(
                "observed_message_ids_in_annotator_01_pdf", []
            ),
            "reason": "Target assignment is confirmed, but raw conversation JSON/XLSX source file is not present in workspace.",
        }
        for cid, info in sorted(confirmed_map.items())
        if cid not in seen_confirmed_cids
    ]

    # Write lossless sidecar archive & D5 language sidecar in output_dir (outside d2_batch).
    output_dir.mkdir(parents=True, exist_ok=True)
    sidecar_path = output_dir / "preserved_source_fields.jsonl"
    sidecar_path.write_text(
        "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in preserved_sidecars),
        encoding="utf-8",
    )
    lang_sidecar_path = output_dir / "language_sidecar.jsonl"
    lang_sidecar_path.write_text(
        "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in language_sidecar_rows),
        encoding="utf-8",
    )

    # 1. Source structural validation summary (completely separate from D2 pipeline audit).
    source_structural_errors: list[str] = []
    for rec_err in invalid_records:
        cid_label = rec_err.get("conversation_id") or "<missing_conversation_id>"
        src_label = rec_err.get("source_file", "<unknown_source>")
        line_label = rec_err.get("line_number", "?")
        for msg_err in rec_err.get("errors", []):
            source_structural_errors.append(f"{src_label}:{line_label} ({cid_label}): {msg_err}")

    source_structural_validation: dict[str, Any] = {
        "status": "FAIL" if (invalid_records or duplicate_conversation_ids) else "PASS",
        "passed": not bool(invalid_records or duplicate_conversation_ids),
        "total_source_records_inspected": len(all_raw_records),
        "unique_conversation_ids": len(seen_conversation_ids),
        "duplicate_conversation_id_count": len(duplicate_conversation_ids),
        "invalid_record_count": len(invalid_records),
        "error_count": len(source_structural_errors),
        "errors": source_structural_errors,
    }

    # 2. D2 pipeline validation (explicitly NOT_RUN / d2_audit_passed=False when 0 conversations converted).
    config_errors = validate_config(load_config())
    d2_validation_results: dict[str, Any] = {
        "status": "NOT_RUN",
        "d2_validation_executed": False,
        "d2_audit_passed": False,
        "d2_records_validated": 0,
        "d2_validation_error_count": None,
        "config_validation_status": "FAIL" if config_errors else "PASS",
        "config_validation_errors": config_errors,
        "root_integrity_errors": [],
        "audit_status": "NOT_RUN",
        "audit_errors": [],
        "audit_warnings": [],
        "annotator_template_generated": False,
        "annotator_packet_audit_status": "NOT_RUN",
        "annotator_packet_audit_errors": [],
        "split_and_leakage_status": "SKIPPED",
        "leakage_errors": [],
        "leakage_warnings": [],
        "xlsx_submission_errors": [],
        "xlsx_submissions_validated": 0,
        "errors": [],
        "note": (
            "D2 conversation audit, annotator packet audit, and split/leakage checks "
            "did not execute because 0 records were converted to D2 format "
            "(pending English source records withheld and confirmed pilot raw source files unavailable)."
        ),
    }

    if converted_conversations:
        manifest_payload = {
            "restricted_to": "dataset_coordinator",
            "schema_version": "1.0",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "conversation_count": len(manifest_entries),
            "conversations": manifest_entries,
        }
        (d2_batch_dir / "authoring_manifest.json").write_text(
            json.dumps(manifest_payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

        # Validate using Nikitha's actual D2 tools.
        d2_validation_results["root_integrity_errors"] = validate_root_integrity(
            converted_conversations
        )

        audit_rep = audit_dataset_directory(d2_batch_dir, require_manifest=True)
        d2_validation_results["audit_status"] = audit_rep.status
        d2_validation_results["audit_errors"] = [
            f"[{i.code}] {i.file}: {i.detail}"
            for i in audit_rep.issues
            if i.severity == "error"
        ]
        d2_validation_results["audit_warnings"] = [
            f"[{i.code}] {i.file}: {i.detail}"
            for i in audit_rep.issues
            if i.severity == "warning"
        ]

        # Generate blank D2 CSV template & verify isolated annotator packet.
        template_csv_path = output_dir / "blank_d2_annotation_template.csv"
        row_count = generate_annotation_template_csv(
            d2_batch_dir, template_csv_path, overwrite=True
        )
        d2_validation_results["annotator_template_generated"] = True
        d2_validation_results["annotator_template_rows"] = row_count

        packet_dir = output_dir / "annotator_packet_preview"
        prepare_annotator_workspace(
            d2_batch_dir,
            packet_dir,
            annotator_id=xlsx_annotator_id,
            copy_conversations=True,
            overwrite=True,
        )
        packet_audit = audit_annotator_packet(packet_dir, source_dataset_dir=d2_batch_dir)
        d2_validation_results["annotator_packet_audit_status"] = packet_audit.status
        d2_validation_results["annotator_packet_audit_errors"] = [
            f"[{i.code}] {i.file}: {i.detail}"
            for i in packet_audit.issues
            if i.severity == "error"
        ]

        if len(converted_conversations) >= 3:
            try:
                splits = split_conversations(converted_conversations)
                leakage_rep = detect_leakage(converted_conversations, splits)
                d2_validation_results["split_and_leakage_status"] = (
                    "PASS" if leakage_rep.passed else "FAIL"
                )
                d2_validation_results["leakage_errors"] = [
                    f.detail for f in leakage_rep.findings if f.severity.value == "error"
                ]
                d2_validation_results["leakage_warnings"] = [
                    f.detail for f in leakage_rep.findings if f.severity.value == "warning"
                ]
            except Exception as exc:
                d2_validation_results["split_and_leakage_status"] = "ERROR"
                d2_validation_results["leakage_errors"] = [str(exc)]
        else:
            d2_validation_results["split_and_leakage_status"] = (
                f"SKIPPED_NEEDS_MIN_3_CONVERSATIONS (got {len(converted_conversations)})"
            )

        if xlsx_path is not None:
            subs, _, xlsx_errs = convert_xlsx_to_d2_submissions(
                xlsx_path,
                converted_conversations,
                annotator_id=xlsx_annotator_id,
            )
            d2_validation_results["xlsx_submissions_validated"] = len(subs)
            d2_validation_results["xlsx_submission_errors"] = xlsx_errs

        d2_pipeline_errors: list[str] = (
            list(d2_validation_results["config_validation_errors"])
            + list(d2_validation_results["root_integrity_errors"])
            + list(d2_validation_results["audit_errors"])
            + list(d2_validation_results["annotator_packet_audit_errors"])
            + list(d2_validation_results["leakage_errors"])
            + list(d2_validation_results["xlsx_submission_errors"])
        )
        d2_audit_passed = (
            d2_validation_results["audit_status"] == "PASS"
            and d2_validation_results["annotator_packet_audit_status"] == "PASS"
            and len(d2_pipeline_errors) == 0
        )
        d2_validation_results["d2_validation_executed"] = True
        d2_validation_results["d2_records_validated"] = len(converted_conversations)
        d2_validation_results["d2_validation_error_count"] = len(d2_pipeline_errors)
        d2_validation_results["d2_audit_passed"] = d2_audit_passed
        d2_validation_results["status"] = "PASS" if d2_audit_passed else "FAIL"
        d2_validation_results["errors"] = d2_pipeline_errors
        d2_validation_results["note"] = (
            f"Executed D2 pipeline validation against {len(converted_conversations)} converted conversation(s)."
        )
    else:
        # Ensure stale manifest isn't left behind if 0 conversions happened.
        stale_manifest = d2_batch_dir / "authoring_manifest.json"
        if stale_manifest.exists():
            stale_manifest.unlink()
        if xlsx_path is not None:
            d2_validation_results["xlsx_submission_errors"] = [
                "Cannot validate Excel submission without converted D2 source ConversationRecords."
            ]
        not_run_errors = (
            list(d2_validation_results["config_validation_errors"])
            + list(d2_validation_results["xlsx_submission_errors"])
        )
        d2_validation_results["errors"] = not_run_errors
        if not_run_errors:
            d2_validation_results["status"] = "FAIL"
            d2_validation_results["d2_validation_error_count"] = len(not_run_errors)

    source_hashes_after = {path_str: sha256_file(Path(path_str)) for path_str in source_hashes_before}
    original_files_preserved = source_hashes_before == source_hashes_after

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "assignment_registry": str(assignment_registry_path),
        "source_files": list(source_hashes_before.keys()),
        "original_files_preserved": original_files_preserved,
        "source_sha256": source_hashes_after,
        "output_dir": str(output_dir),
        "preserved_sidecar_file": str(sidecar_path),
        "language_sidecar_file": str(lang_sidecar_path),
        "summary": {
            "total_source_conversations_inspected": len(all_raw_records),
            "unique_conversation_ids": len(seen_conversation_ids),
            "duplicate_conversation_ids": len(duplicate_conversation_ids),
            "successful_d2_conversions": len(successful_conversions),
            "confirmed_assignments_awaiting_source": len(confirmed_awaiting_source),
            "missing_or_pending_assignments": len(missing_assignments),
            "invalid_records": len(invalid_records),
            "source_structural_validation_status": source_structural_validation["status"],
            "source_structural_error_count": source_structural_validation["error_count"],
            "d2_validation_executed": d2_validation_results["d2_validation_executed"],
            "d2_validation_status": d2_validation_results["status"],
            "d2_audit_passed": d2_validation_results["d2_audit_passed"],
            "d2_validation_error_count": d2_validation_results["d2_validation_error_count"],
        },
        "source_structural_validation": source_structural_validation,
        "d2_pipeline_validation": d2_validation_results,
        "duplicate_conversation_ids": duplicate_conversation_ids,
        "successful_conversions": successful_conversions,
        "confirmed_assignments_awaiting_source": confirmed_awaiting_source,
        "missing_assignments": missing_assignments,
        "invalid_records": invalid_records,
    }

    if report_json_path is not None:
        report_json_path.parent.mkdir(parents=True, exist_ok=True)
        report_json_path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    if report_md_path is not None:
        report_md_path.parent.mkdir(parents=True, exist_ok=True)
        report_md_path.write_text(_format_markdown_report(report), encoding="utf-8")

    return report


def _format_markdown_report(report: Mapping[str, Any]) -> str:
    s = report["summary"]
    ssv = report["source_structural_validation"]
    d2v = report["d2_pipeline_validation"]
    d2_err_display = (
        str(d2v["d2_validation_error_count"])
        if d2v["d2_validation_error_count"] is not None
        else "N/A (NOT_RUN — 0 D2 records converted)"
    )

    lines = [
        "# KAAVAL-AI English Dataset → D2 Conversion Report",
        "",
        f"- **Generated at:** `{report['generated_at']}`",
        f"- **Original files preserved (SHA-256 unchanged):** `{report['original_files_preserved']}`",
        f"- **Preserved sidecar archive:** `{report['preserved_sidecar_file']}`",
        "",
        "## Summary",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Source records inspected | {s['total_source_conversations_inspected']} |",
        f"| Unique conversation IDs | {s['unique_conversation_ids']} |",
        f"| Duplicate conversation IDs | {s['duplicate_conversation_ids']} |",
        f"| Successful D2 conversions | {s['successful_d2_conversions']} |",
        f"| Confirmed pilot assignments awaiting raw source files | {s['confirmed_assignments_awaiting_source']} |",
        f"| Missing / pending target assignments | {s['missing_or_pending_assignments']} |",
        f"| Invalid records | {s['invalid_records']} |",
        f"| Source structural validation status | `{ssv['status']}` ({ssv['error_count']} error(s)) |",
        f"| D2 pipeline validation executed | `{d2v['d2_validation_executed']}` |",
        f"| D2 pipeline validation status | `{d2v['status']}` (`d2_audit_passed={d2v['d2_audit_passed']}`) |",
        f"| D2 pipeline validation errors | `{d2_err_display}` |",
        "",
        "## 1. Source Structural Validation (Input & Deduplication)",
        "",
        f"- Status: `{ssv['status']}`",
        f"- Records inspected: `{ssv['total_source_records_inspected']}` | Unique conversation IDs: `{ssv['unique_conversation_ids']}`",
        f"- Duplicate conversation IDs detected: `{ssv['duplicate_conversation_id_count']}`",
        f"- Invalid records: `{ssv['invalid_record_count']}`",
        "",
        "## 2. D2 Pipeline Validation (Converted D2 Output Only)",
        "",
        f"- D2 validation executed: `{d2v['d2_validation_executed']}` (`d2_records_validated={d2v['d2_records_validated']}`)",
        f"- D2 validation status: `{d2v['status']}` (`d2_audit_passed={d2v['d2_audit_passed']}`)",
        f"- Static D2 config validation: `{d2v['config_validation_status']}` (`{len(d2v['config_validation_errors'])}` error(s))",
        f"- Audit status: `{d2v['audit_status']}`",
        f"- Annotator packet audit status: `{d2v['annotator_packet_audit_status']}`",
        f"- Split & leakage check: `{d2v['split_and_leakage_status']}`",
        f"- Note: {d2v['note']}",
        "",
    ]

    if d2v["errors"]:
        lines.append("### D2 Pipeline Validation Errors")
        for err in d2v["errors"]:
            lines.append(f"- {err}")
        lines.append("")

    lines.extend(["## Duplicate Conversation IDs", ""])
    if report["duplicate_conversation_ids"]:
        for item in report["duplicate_conversation_ids"]:
            lines.append(
                f"- `{item['conversation_id']}`: first seen at `{item['first_source_file']}:{item['first_line_number']}`, "
                f"duplicate at `{item['duplicate_source_file']}:{item['duplicate_line_number']}` "
                f"(identical={item['content_identical']})"
            )
    else:
        lines.append("- None.")

    lines.extend(["", "## Confirmed Assignments Awaiting Raw Pilot Source Files", ""])
    if report["confirmed_assignments_awaiting_source"]:
        for item in report["confirmed_assignments_awaiting_source"]:
            lines.append(
                f"- `{item['conversation_id']}` → `target_actor_id={item['target_actor_id']}` "
                f"(roles: `{item['speaker_roles']}`) — {item['reason']}"
            )
    else:
        lines.append("- None.")

    lines.extend(["", "## Successful Conversions", ""])
    if report["successful_conversions"]:
        for item in report["successful_conversions"]:
            lines.append(
                f"- `{item['conversation_id']}` → `target_actor_id={item['target_actor_id']}`, "
                f"messages={item['message_count']} (`{item['output_file']}`)"
            )
    else:
        lines.append("- None emitted (confirmed pilot raw JSON/XLSX source files not yet present; pending English records withheld per policy).")

    lines.extend(["", "## Missing / Pending Target Assignments", ""])
    if report["missing_assignments"]:
        for item in report["missing_assignments"]:
            lines.append(
                f"- `{item['conversation_id']}` (`{item['status']}`): speakers={item['observed_speakers']} — {item['reason']}"
            )
    else:
        lines.append("- None.")

    lines.extend(["", "## Invalid Records", ""])
    if report["invalid_records"]:
        for item in report["invalid_records"]:
            lines.append(
                f"- `{item.get('conversation_id')}` (`{item.get('source_file')}:{item.get('line_number')}`): "
                f"{'; '.join(item.get('errors', []))}"
            )
    else:
        lines.append("- None.")

    lines.append("")
    return "\n".join(lines)


def _parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Convert English synthetic / pilot records to KAAVAL-AI D2 format without altering source datasets."
    )
    parser.add_argument(
        "--source-jsonl",
        type=Path,
        nargs="*",
        default=[Path("data/synthetic/english/kaaval_ai_english_negatives_v1.jsonl")],
    )
    parser.add_argument(
        "--assignments",
        type=Path,
        default=Path("ml/data/pilot_assignments_english.json"),
    )
    parser.add_argument(
        "--pilot-source-dir",
        type=Path,
        default=None,
        help="Optional directory containing raw pilot_conv_*.json source files.",
    )
    parser.add_argument(
        "--xlsx",
        type=Path,
        default=None,
        help="Optional completed annotator Excel (.xlsx) workbook to validate against D2 conversations.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/d2/english_pilot"),
    )
    parser.add_argument(
        "--report-json",
        type=Path,
        default=Path("reports/validation/english/d2_conversion_report.json"),
    )
    parser.add_argument(
        "--report-md",
        type=Path,
        default=Path("reports/validation/english/d2_conversion_report.md"),
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _parse_args(argv)
    report = run_english_to_d2_adapter(
        source_jsonl_paths=args.source_jsonl,
        assignment_registry_path=args.assignments,
        output_dir=args.output_dir,
        report_json_path=args.report_json,
        report_md_path=args.report_md,
        pilot_source_dir=args.pilot_source_dir,
        xlsx_path=args.xlsx,
    )
    print(json.dumps(report["summary"], indent=2))
    has_source_errors = bool(report["invalid_records"] or report["duplicate_conversation_ids"])
    has_d2_errors = bool(report["d2_pipeline_validation"]["errors"])
    return 1 if (has_source_errors or has_d2_errors) else 0


if __name__ == "__main__":
    raise SystemExit(main())
