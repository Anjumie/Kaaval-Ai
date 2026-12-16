"""Tests for the KAAVAL-AI English-to-D2 conversion adapter."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path

import openpyxl

from ml.data.annotate import TEMPLATE_COLUMNS
from ml.data.audit import audit_annotator_packet, audit_dataset_directory
from ml.data.english_adapter import (
    convert_xlsx_to_d2_submissions,
    main as adapter_main,
    run_english_to_d2_adapter,
    sha256_file,
)
from ml.data.schemas import (
    AnnotationLabel,
    ConversationRecord,
    GroomingStage,
)
from ml.data.validate import validate_conversation


def _make_source_conv(
    cid: str,
    *,
    speakers: tuple[str, str] = ("actor_a", "actor_b"),
    with_system: bool = False,
    stage_labels: list[str] | None = None,
    review_status: str = "PENDING",
    extra_ts_decreasing: bool = False,
) -> dict:
    msgs = []
    if with_system:
        msgs.append(
            {
                "message_id": f"{cid}_M001",
                "speaker": None,
                "is_system": True,
                "timestamp_offset_minutes": 0,
                "original_text": "Chat session started.",
                "language_label": "ENGLISH",
                "normalized_manglish": "",
                "malayalam_script": "",
                "english_gloss": "",
                "token_labels": [],
                "stage_labels": [],
                "evidence_spans": [],
                "context": "",
                "review_status": review_status,
            }
        )
    start_idx = len(msgs) + 1
    sample_texts = [
        f"Hi, checking in for {cid} study notes today.",
        f"Sure, let us review the {cid} chapter at the library.",
        f"Sounds good, bring your textbook for {cid} too.",
        f"I will be there by 10am for {cid}.",
        f"Great, see you near the reading room for {cid}.",
    ]
    for offset, text in enumerate(sample_texts):
        idx = start_idx + offset
        ts = idx * 2
        if extra_ts_decreasing and offset == 3:
            ts = 0
        msgs.append(
            {
                "message_id": f"{cid}_M{idx:03d}",
                "speaker": speakers[offset % 2],
                "timestamp_offset_minutes": ts,
                "original_text": text,
                "language_label": "ENGLISH",
                "normalized_manglish": "norm-sample",
                "malayalam_script": "",
                "english_gloss": "gloss-sample",
                "token_labels": ["EN"],
                "stage_labels": stage_labels or [],
                "evidence_spans": [],
                "context": "neutral fixture context",
                "review_status": review_status,
            }
        )
    return {
        "conversation_id": cid,
        "scenario_type": "benign_study_group",
        "scenario_description": "Neutral synthetic fixture conversation.",
        "source_type": "synthetic",
        "messages": msgs,
        "conversation_labels": [],
        "label_rationale": ["Ordinary study planning."],
        "quality_flags": ["easy_negative"],
        "synthetic": True,
    }


def _write_xlsx_from_csv_rows(path: Path, rows: list[dict[str, str]]) -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(list(TEMPLATE_COLUMNS))
    for row in rows:
        ws.append([row[col] for col in TEMPLATE_COLUMNS])
    wb.save(path)


def test_confirmed_pilot_conversion_passes_d2_pipeline_and_preserves_source(tmp_path: Path) -> None:
    # 5 confirmed pilot conversations (actor_a target, actor_b non_target)
    # + 2 pending conversations (PERSON_A / PERSON_B) that must NOT be inferred.
    src_jsonl = tmp_path / "source.jsonl"
    records = [
        _make_source_conv(f"pilot-conv-00{i}", speakers=("actor_a", "actor_b"), with_system=(i in (1, 5)))
        for i in range(1, 6)
    ] + [
        _make_source_conv("SYN_ADI_0001", speakers=("PERSON_A", "PERSON_B")),
        _make_source_conv("SYN_ADI_0002", speakers=("PERSON_A", "PERSON_B")),
    ]
    src_jsonl.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    before_hash = sha256_file(src_jsonl)

    registry = {
        "schema_version": "1.0",
        "confirmed_assignments": {
            f"pilot-conv-00{i}": {
                "status": "confirmed",
                "target_actor_id": "actor_a",
                "speaker_roles": {"actor_a": "target_actor", "actor_b": "non_target"},
                "template_family": f"pilot-fam-00{i}",
                "root_conversation_id": None,
                "guideline_version": "docs/annotation_guidelines.md@v1",
            }
            for i in range(1, 6)
        },
        "pending_assignments": {
            "SYN_ADI_0001": {"status": "pending_confirmation", "target_actor_id": None},
            "SYN_ADI_0002": {"status": "pending_confirmation", "target_actor_id": None},
        },
    }
    reg_path = tmp_path / "registry.json"
    reg_path.write_text(json.dumps(registry), encoding="utf-8")

    out_dir = tmp_path / "d2_out"
    report_json = tmp_path / "report.json"
    report_md = tmp_path / "report.md"

    report = run_english_to_d2_adapter(
        source_jsonl_paths=[src_jsonl],
        assignment_registry_path=reg_path,
        output_dir=out_dir,
        report_json_path=report_json,
        report_md_path=report_md,
    )

    assert sha256_file(src_jsonl) == before_hash
    assert report["original_files_preserved"] is True
    assert report["summary"]["total_source_conversations_inspected"] == 7
    assert report["summary"]["unique_conversation_ids"] == 7
    assert report["summary"]["duplicate_conversation_ids"] == 0
    assert report["summary"]["successful_d2_conversions"] == 5
    assert report["summary"]["missing_or_pending_assignments"] == 2
    assert report["summary"]["invalid_records"] == 0
    assert report["summary"]["source_structural_validation_status"] == "PASS"
    assert report["summary"]["source_structural_error_count"] == 0
    assert report["summary"]["d2_validation_executed"] is True
    assert report["summary"]["d2_validation_status"] == "PASS"
    assert report["summary"]["d2_audit_passed"] is True
    assert report["summary"]["d2_validation_error_count"] == 0

    d2_val = report["d2_pipeline_validation"]
    assert d2_val["status"] == "PASS"
    assert d2_val["d2_validation_executed"] is True
    assert d2_val["d2_audit_passed"] is True
    assert d2_val["d2_records_validated"] == 5
    assert d2_val["audit_status"] == "PASS"
    assert d2_val["annotator_packet_audit_status"] == "PASS"
    assert d2_val["split_and_leakage_status"] == "PASS"
    assert d2_val["annotator_template_generated"] is True

    # Confirm D2 batch files exist only for confirmed pilot conversations.
    d2_batch = out_dir / "d2_batch"
    assert sorted(p.name for p in d2_batch.glob("pilot_conv_*.json")) == [
        f"pilot_conv_pilot-conv-00{i}.json" for i in range(1, 6)
    ]
    assert audit_dataset_directory(d2_batch, require_manifest=True).status == "PASS"
    assert audit_annotator_packet(out_dir / "annotator_packet_preview", source_dataset_dir=d2_batch).status == "PASS"

    # Verify lossless preservation of all non-D2 fields in sidecar.
    sidecar_rows = [
        json.loads(line)
        for line in (out_dir / "preserved_source_fields.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(sidecar_rows) == 7
    pending_sidecar = [r for r in sidecar_rows if r["conversation_id"] == "SYN_ADI_0001"][0]
    assert pending_sidecar["assignment_status"] == "pending_confirmation"
    assert pending_sidecar["confirmed_target_actor_id"] is None
    assert pending_sidecar["human_verified"] is False
    assert pending_sidecar["label_rationale"] == ["Ordinary study planning."]
    assert pending_sidecar["messages"][0]["normalized_manglish"] == "norm-sample"
    assert pending_sidecar["messages"][0]["english_gloss"] == "gloss-sample"

    # Verify synthetic flag and non-system speaker IDs preserved on converted pilot file.
    conv_payload = json.loads((d2_batch / "pilot_conv_pilot-conv-001.json").read_text(encoding="utf-8"))
    assert conv_payload["authoring_metadata"]["synthetic"] is True
    assert conv_payload["d2_conversation"]["target_actor_id"] == "actor_a"
    assert conv_payload["d2_conversation"]["messages"][0]["is_system"] is True
    assert conv_payload["d2_conversation"]["messages"][0]["speaker_id"] is None


def test_invalid_records_and_unconfirmed_targets_are_rejected_and_reported(tmp_path: Path) -> None:
    src_jsonl = tmp_path / "mixed.jsonl"
    bad_ts = _make_source_conv("pilot-conv-001", speakers=("actor_a", "actor_b"), extra_ts_decreasing=True)
    bad_pending_with_label = _make_source_conv(
        "pilot-conv-002",
        speakers=("actor_a", "actor_b"),
        stage_labels=["SECRECY"],
        review_status="PENDING",
    )
    unlisted = _make_source_conv("SYN_UNCONFIRMED_999", speakers=("PERSON_A", "PERSON_B"))

    src_jsonl.write_text(
        "".join(json.dumps(r) + "\n" for r in [bad_ts, bad_pending_with_label, unlisted]) + "{bad json\n",
        encoding="utf-8",
    )

    registry = {
        "confirmed_assignments": {
            "pilot-conv-001": {
                "status": "confirmed",
                "target_actor_id": "actor_a",
                "speaker_roles": {"actor_a": "target_actor", "actor_b": "non_target"},
            },
            "pilot-conv-002": {
                "status": "confirmed",
                "target_actor_id": "actor_a",
                "speaker_roles": {"actor_a": "target_actor", "actor_b": "non_target"},
            },
        },
        "pending_assignments": {},
    }
    reg_path = tmp_path / "registry.json"
    reg_path.write_text(json.dumps(registry), encoding="utf-8")

    report = run_english_to_d2_adapter(
        source_jsonl_paths=[src_jsonl],
        assignment_registry_path=reg_path,
        output_dir=tmp_path / "out",
    )

    assert report["summary"]["successful_d2_conversions"] == 0
    assert report["summary"]["missing_or_pending_assignments"] == 1
    assert report["missing_assignments"][0]["conversation_id"] == "SYN_UNCONFIRMED_999"
    # 2 invalid conversation records + 1 malformed JSON line
    assert report["summary"]["invalid_records"] == 3
    assert report["source_structural_validation"]["status"] == "FAIL"
    assert report["source_structural_validation"]["error_count"] >= 3
    assert report["d2_pipeline_validation"]["d2_validation_executed"] is False
    assert report["d2_pipeline_validation"]["d2_audit_passed"] is False
    assert report["d2_pipeline_validation"]["status"] == "NOT_RUN"
    assert report["d2_pipeline_validation"]["d2_validation_error_count"] is None


def test_xlsx_conversion_enforces_d2_rules_and_rejects_blanks(tmp_path: Path) -> None:
    src_jsonl = tmp_path / "pilot.jsonl"
    src_jsonl.write_text(
        json.dumps(_make_source_conv("pilot-conv-001", speakers=("actor_a", "actor_b"))) + "\n",
        encoding="utf-8",
    )
    reg_path = tmp_path / "registry.json"
    reg_path.write_text(
        json.dumps(
            {
                "confirmed_assignments": {
                    "pilot-conv-001": {
                        "status": "confirmed",
                        "target_actor_id": "actor_a",
                        "speaker_roles": {"actor_a": "target_actor", "actor_b": "non_target"},
                    }
                },
                "pending_assignments": {},
            }
        ),
        encoding="utf-8",
    )

    out_dir = tmp_path / "out"
    run_english_to_d2_adapter(
        source_jsonl_paths=[src_jsonl],
        assignment_registry_path=reg_path,
        output_dir=out_dir,
    )
    conv_raw = json.loads((out_dir / "d2_batch" / "pilot_conv_pilot-conv-001.json").read_text(encoding="utf-8"))
    conv = ConversationRecord.model_validate(conv_raw["d2_conversation"])

    # Build valid XLSX rows from the generated blank CSV template.
    import csv

    with (out_dir / "blank_d2_annotation_template.csv").open("r", encoding="utf-8-sig", newline="") as fh:
        base_rows = list(csv.DictReader(fh))

    valid_rows = []
    for row in base_rows:
        r = dict(row)
        if r["actor_role"] == "target_actor":
            if r["dimension"] == GroomingStage.TRUST.value:
                r["label"] = AnnotationLabel.UNKNOWN.value
                r["unknown_reason"] = "insufficient_history"
            else:
                r["label"] = AnnotationLabel.ABSENT.value
                r["unknown_reason"] = ""
        else:
            r["label"] = AnnotationLabel.NOT_APPLICABLE.value
            r["unknown_reason"] = ""
        valid_rows.append(r)

    valid_xlsx = tmp_path / "valid.xlsx"
    _write_xlsx_from_csv_rows(valid_xlsx, valid_rows)
    subs, _, errs = convert_xlsx_to_d2_submissions(
        valid_xlsx,
        [conv],
        annotator_id="annotator_01",
        annotated_at=datetime.now(timezone.utc),
    )
    assert errs == []
    assert len(subs) == 1
    assert validate_conversation(conv, subs, [], split="train") == []

    # Now test annotator_01 PDF-like errors: blank label on non_target + literal "blank" unknown_reason.
    bad_rows = [dict(r) for r in valid_rows]
    for r in bad_rows:
        if r["actor_role"] == "non_target":
            r["label"] = ""
        if r["label"] == "absent":
            r["unknown_reason"] = "blank"
    bad_xlsx = tmp_path / "bad.xlsx"
    _write_xlsx_from_csv_rows(bad_xlsx, bad_rows)

    bad_subs, _, bad_errs = convert_xlsx_to_d2_submissions(
        bad_xlsx,
        [conv],
        annotator_id="annotator_01",
        annotated_at=datetime.now(timezone.utc),
    )
    assert bad_subs == []
    assert any("blank label is not permitted" in e for e in bad_errs)
    assert any("unknown_reason 'blank' is only permitted when label='unknown'" in e for e in bad_errs)


def test_workspace_english_sample_remains_pending_and_untouched(tmp_path: Path) -> None:
    sample_path = Path("data/synthetic/english/aditya_english_sample.jsonl")
    registry_path = Path("ml/data/pilot_assignments_english.json")
    assert sample_path.is_file()
    assert registry_path.is_file()

    before_hash = sha256_file(sample_path)
    report = run_english_to_d2_adapter(
        source_jsonl_paths=[sample_path],
        assignment_registry_path=registry_path,
        output_dir=tmp_path / "workspace_d2",
        report_json_path=tmp_path / "report.json",
    )
    assert sha256_file(sample_path) == before_hash
    assert report["original_files_preserved"] is True
    assert report["summary"]["total_source_conversations_inspected"] == 10
    assert report["summary"]["unique_conversation_ids"] == 10
    assert report["summary"]["duplicate_conversation_ids"] == 0
    assert report["summary"]["successful_d2_conversions"] == 0
    assert report["summary"]["confirmed_assignments_awaiting_source"] == 5
    assert report["summary"]["missing_or_pending_assignments"] == 10
    assert report["summary"]["invalid_records"] == 0
    assert report["summary"]["source_structural_validation_status"] == "PASS"
    assert report["summary"]["source_structural_error_count"] == 0
    # Zero D2 conversions must NEVER report a passing D2 audit.
    assert report["summary"]["d2_validation_executed"] is False
    assert report["summary"]["d2_validation_status"] == "NOT_RUN"
    assert report["summary"]["d2_audit_passed"] is False
    assert report["summary"]["d2_validation_error_count"] is None
    assert report["d2_pipeline_validation"]["audit_status"] == "NOT_RUN"
    assert report["d2_pipeline_validation"]["split_and_leakage_status"] == "SKIPPED"


def test_combined_overlapping_jsonl_files_flag_duplicate_conversation_ids(tmp_path: Path) -> None:
    # 1) Synthetic cross-file duplicate test covering pending IDs (and conflicting content)
    file_a = tmp_path / "sample_10.jsonl"
    file_b = tmp_path / "negatives_overlap.jsonl"
    shared_recs = [_make_source_conv(f"SYN_ADI_{i:04d}", speakers=("PERSON_A", "PERSON_B")) for i in range(1, 11)]
    extra_recs = [_make_source_conv(f"SYN_ADI_{i:04d}", speakers=("PERSON_A", "PERSON_B")) for i in range(11, 21)]
    file_a.write_text("".join(json.dumps(r) + "\n" for r in shared_recs), encoding="utf-8")
    file_b.write_text("".join(json.dumps(r) + "\n" for r in (shared_recs + extra_recs)), encoding="utf-8")

    reg_path = tmp_path / "registry.json"
    reg_path.write_text(json.dumps({"confirmed_assignments": {}, "pending_assignments": {}}), encoding="utf-8")

    report = run_english_to_d2_adapter(
        source_jsonl_paths=[file_a, file_b],
        assignment_registry_path=reg_path,
        output_dir=tmp_path / "dup_out",
        report_json_path=tmp_path / "dup_report.json",
        report_md_path=tmp_path / "dup_report.md",
    )

    assert report["summary"]["total_source_conversations_inspected"] == 30
    assert report["summary"]["unique_conversation_ids"] == 20
    assert report["summary"]["duplicate_conversation_ids"] == 10
    assert report["summary"]["missing_or_pending_assignments"] == 20
    assert report["summary"]["invalid_records"] == 10
    assert report["source_structural_validation"]["status"] == "FAIL"
    assert report["source_structural_validation"]["duplicate_conversation_id_count"] == 10
    assert report["d2_pipeline_validation"]["d2_validation_executed"] is False
    assert report["d2_pipeline_validation"]["d2_audit_passed"] is False
    assert report["d2_pipeline_validation"]["status"] == "NOT_RUN"
    assert report["d2_pipeline_validation"]["d2_validation_error_count"] is None
    assert [d["conversation_id"] for d in report["duplicate_conversation_ids"]] == [
        f"SYN_ADI_{i:04d}" for i in range(1, 11)
    ]

    # Verify CLI exits non-zero when duplicate IDs are present.
    exit_code = adapter_main(
        [
            "--source-jsonl",
            str(file_a),
            str(file_b),
            "--assignments",
            str(reg_path),
            "--output-dir",
            str(tmp_path / "dup_cli_out"),
            "--report-json",
            str(tmp_path / "dup_cli_report.json"),
            "--report-md",
            str(tmp_path / "dup_cli_report.md"),
        ]
    )
    assert exit_code == 1

    # 2) Combined real workspace files: aditya_english_sample.jsonl (10) + kaaval_ai_english_negatives_v1.jsonl (110)
    sample_path = Path("data/synthetic/english/aditya_english_sample.jsonl")
    negatives_path = Path("data/synthetic/english/kaaval_ai_english_negatives_v1.jsonl")
    workspace_registry = Path("ml/data/pilot_assignments_english.json")
    assert sample_path.is_file() and negatives_path.is_file()

    before_sample_hash = sha256_file(sample_path)
    before_negatives_hash = sha256_file(negatives_path)
    combined_report = run_english_to_d2_adapter(
        source_jsonl_paths=[sample_path, negatives_path],
        assignment_registry_path=workspace_registry,
        output_dir=tmp_path / "combined_out",
        report_json_path=tmp_path / "combined_report.json",
        report_md_path=tmp_path / "combined_report.md",
    )
    assert sha256_file(sample_path) == before_sample_hash
    assert sha256_file(negatives_path) == before_negatives_hash
    assert combined_report["original_files_preserved"] is True
    assert combined_report["summary"]["total_source_conversations_inspected"] == 120
    assert combined_report["summary"]["unique_conversation_ids"] == 110
    assert combined_report["summary"]["duplicate_conversation_ids"] == 10
    assert combined_report["summary"]["missing_or_pending_assignments"] == 110
    assert combined_report["summary"]["invalid_records"] == 10
    assert combined_report["summary"]["successful_d2_conversions"] == 0
    assert combined_report["summary"]["confirmed_assignments_awaiting_source"] == 5
    assert combined_report["summary"]["source_structural_validation_status"] == "FAIL"
    assert combined_report["summary"]["d2_validation_executed"] is False
    assert combined_report["summary"]["d2_audit_passed"] is False
    assert combined_report["summary"]["d2_validation_error_count"] is None
    assert [d["conversation_id"] for d in combined_report["duplicate_conversation_ids"]] == [
        f"SYN_ADI_{i:04d}" for i in range(1, 11)
    ]
