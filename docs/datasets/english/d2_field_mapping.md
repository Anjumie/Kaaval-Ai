KAAVAL-AI English Synthetic Dataset & Pilot Template — D2 Field Mapping Specification
Official Reference Schema: KAAVAL-AI D2 (ml/data/schemas.py, ml/data/validate.py, ml/data/annotate.py, ml/data/audit.py, ml/data/export.py, ml/data/config.json)
Source English Datasets: data/synthetic/english/kaaval_ai_english_negatives_v1.jsonl (110 canonical records: SYN_ADI_0001–SYN_ADI_0110) and data/synthetic/english/aditya_english_sample.jsonl (initial 10-record subset SYN_ADI_0001–SYN_ADI_0010) (immutable — never modified or overwritten)
Adapter Module: ml/data/english_adapter.py
1. Governance & Non-Negotiable Rules
Original Dataset Immutability: data/synthetic/english/aditya_english_sample.jsonl is treated as read-only source input. Every non-D2 field is preserved in a separate lossless sidecar archive (preserved_source_fields.jsonl).
No Inferred Target Actors: target_actor_id is never guessed from message content, speaker order, or speaker name (PERSON_A is never assumed to be the target). Only conversations with an explicit confirmed assignment in ml/data/pilot_assignments_english.json are eligible for D2 conversion.
Confirmed vs. Pending Assignments:
Confirmed (5 pilot conversations): pilot-conv-001, pilot-conv-002, pilot-conv-003, pilot-conv-004, pilot-conv-005 — actor_a -> target_actor, actor_b -> non_target, target_actor_id = "actor_a".
Pending Confirmation (10 English sample conversations): SYN_ADI_0001 through SYN_ADI_0010 (PERSON_A / PERSON_B) remain pending_confirmation until explicitly assigned and are excluded from D2 conversion output.
No Fabricated Labels or Human Verification:
Empty stage_labels: [], blank spreadsheet label cells, and review_status: "PENDING" are never converted into AnnotationLabel.ABSENT or AnnotatorSubmission records.
synthetic: true and source_type: "synthetic" are preserved; synthetic records are never marked human-verified.
D2 Annotation Eligibility Rules:
Exactly one target_actor_id per ConversationRecord.
Speaker IDs (actor_a, actor_b, PERSON_A, PERSON_B) are preserved consistently without renaming.
Target-actor non-system messages (speaker_id == target_actor_id and not is_system) are eligible for the 5 grooming dimensions (trust, isolation, secrecy, sexualization, coercion) using present, absent, or unknown.
Other non-system participants (speaker_id != target_actor_id and not is_system) must receive not_applicable across all 5 dimensions.
System messages (is_system == True, speaker_id == None) are excluded from annotation pairs and sliding windows.
label == "unknown" strictly requires a non-empty unknown_reason from UnknownReason (ambiguous_context, insufficient_history, incomplete_export, non_target_speaker_ambiguity, language_translation_uncertain, other). Non-unknown labels must have unknown_reason = None.
Cross-File Duplicate Conversation ID Detection:
Every loaded conversation (confirmed, pending, or invalid) is tracked in a global seen_conversation_ids index across all --source-jsonl and --pilot-source-dir inputs. Passing overlapping files (such as aditya_english_sample.jsonl alongside kaaval_ai_english_negatives_v1.jsonl) flags every duplicate in duplicate_conversation_ids and invalid_records, prevents double-counting in pending/confirmed outputs, and returns a failing source structural validation status ("FAIL").
Separated Structural Source Validation vs. D2 Pipeline Validation:
source_structural_validation verifies JSONL parsing, required message fields, timestamps, and unique conversation_ids across all source inputs (status: "PASS" | "FAIL").
d2_pipeline_validation validates actual converted D2 output via audit_dataset_directory, audit_annotator_packet, split_conversations, and detect_leakage. When 0 D2 conversations are converted, d2_validation_executed is false, d2_audit_passed is false, status is "NOT_RUN", and d2_validation_error_count is null so an unexecuted D2 audit is never misread as passing with zero errors.
2. Conversation-Level Field Mapping
Source Field	Source Format / Example	D2 Destination	Handling & Validation Rule
conversation_id	"SYN_ADI_0001" or "pilot-conv-001"	d2_conversation.conversation_id & authoring_metadata.conversation_id	Stripped non-empty identifier (validate_identifier).
(assignment registry)	Confirmed target_actor_id (e.g. "actor_a")	d2_conversation.target_actor_id & authoring_metadata.target_actor_id	Must be explicitly confirmed and match a non-system speaker (or declared target) in the conversation. Missing/pending -> skip D2 emission, log in missing_assignments.
(assignment registry / derived)	template_family	d2_conversation.template_family & authoring_metadata.template_family	From registry if present, else deterministic unique family (e.g. adi-fam-<conversation_id>) so ml/data/split.py keeps unrelated records isolated.
(assignment registry / null)	root_conversation_id	d2_conversation.root_conversation_id & authoring_metadata.root_conversation_id	None unless explicitly declared as a controlled variant of a root conversation (must never equal conversation_id).
messages	list[dict]	d2_conversation.messages (list[MessageRecord])	Must contain at least 1 message, unique message_id values, and non-decreasing source timestamps if provided.
scenario_type	"benign_hard_negative_secrecy_lookalike"	Coordinator authoring_manifest.json (scenario_category) + preserved sidecar	Withheld from annotator-facing pilot_conv_*.json (ml/data/audit.py forbids coordinator scenario metadata in annotator packets) and excluded from ConversationRecord (extra="forbid").
scenario_description	"Two friends plan a surprise birthday..."	Preserved sidecar (preserved_source_fields.jsonl) + coordinator manifest	Preserved losslessly outside d2_conversation.
source_type	"synthetic"	Preserved sidecar + authoring_metadata.synthetic	Validated; never elevated to real_evidence or human-verified status.
synthetic	true	authoring_metadata.synthetic + preserved sidecar	Must remain true for synthetic sources; maps to DatasetKind.SYNTHETIC at export.
conversation_labels	[]	Preserved sidecar only	Preserved raw; never inferred into message annotations or absent.
label_rationale	list[str]	Coordinator-only preserved sidecar	Preserved raw; withheld from annotator-facing files (ml/data/audit.py forbids rationale/label leakage).
quality_flags	list[str]	Coordinator-only preserved sidecar + manifest	Preserved losslessly outside d2_conversation.
3. Message-Level Field Mapping
Source Field	Source Format / Example	D2 Destination	Handling & Validation Rule
message_id	"SYN_ADI_0001_M001" or "m-002"	d2_conversation.messages[].message_id	Stripped non-empty identifier; unique per conversation.
speaker / speaker_id	"PERSON_A", "PERSON_B", "actor_a", "actor_b", or None	d2_conversation.messages[].speaker_id	Preserved verbatim without renaming. Required when is_system == False.
original_text / text_original	"Her birthday is Saturday..."	d2_conversation.messages[].content	Stripped by D2 StrictModel. original_evidence_sha256 always records sha256(raw.encode("utf-8")), and dataset_text_sha256 is computed via with_dataset_text_hash().
is_system	bool (absent in Aditya JSONL)	d2_conversation.messages[].is_system	Defaults to False when absent in English synthetic JSONL.
timestamp_offset_minutes	0, 2, 3, ...	Preserved sidecar + authoring metadata	Validated non-negative and non-decreasing across messages; excluded from MessageRecord (extra="forbid").
language_label	"ENGLISH"	authoring_metadata.language_style ("EN") + D5 language sidecar	Mapped "ENGLISH" -> "EN" (valid authoring styles: EN, MANGLISH, ML_SCRIPT, MIXED_EN_ML); preserved verbatim in sidecar.
normalized_manglish	""	Preserved sidecar only	Preserved losslessly; excluded from MessageRecord.
malayalam_script	""	Preserved sidecar only	Preserved losslessly; excluded from MessageRecord.
english_gloss	""	Preserved sidecar only	Preserved losslessly; excluded from MessageRecord.
token_labels	[]	Preserved sidecar only	Preserved losslessly; excluded from MessageRecord.
context	""	Preserved sidecar only	Preserved losslessly; excluded from MessageRecord.
stage_labels	[] (or uppercase stage list)	Preserved sidecar (no D2 AnnotatorSubmission if empty or PENDING)	Empty [] is never turned into absent. If genuine human-reviewed labels exist (review_status == "APPROVED" and human provenance provided), stages map: TRUST_BUILDING -> trust, ISOLATION -> isolation, SECRECY -> secrecy, SEXUALIZATION -> sexualization, COERCION -> coercion.
evidence_spans	[]	Preserved sidecar (and optional EvidenceReference if human-reviewed offsets exist)	Preserved raw; never fabricated.
review_status	"PENDING"	Preserved sidecar / conversion report	"PENDING" blocks emission of human AnnotatorSubmission records.
4. Annotator Spreadsheet / Excel Template Mapping (ml/data/annotate.py & annotator_01_annotation_template_updated)
ml/data/annotate.py defines TEMPLATE_COLUMNS:
conversation_id -> AnnotatorSubmission.conversation_id
message_id -> MessageStageAnnotation.message_id
speaker_id -> verified against MessageRecord.speaker_id
actor_role -> "target_actor" when speaker_id == target_actor_id, else "non_target"
guideline_version -> AnnotatorSubmission.guideline_version (e.g. docs/annotation_guidelines.md@v1)
text_original -> verified exact match against MessageRecord.content
text_sha256 -> verified exact match against MessageRecord.dataset_text_sha256
dimension -> MessageStageAnnotation.stage (trust | isolation | secrecy | sexualization | coercion)
label -> MessageStageAnnotation.label (present | absent | unknown | not_applicable)
unknown_reason -> MessageStageAnnotation.unknown_reason (mandatory from UnknownReason if label == "unknown"; must be empty/None otherwise)
notes -> optional separate qualitative notes JSON (never alters source text or labels)
Known Deviations Observed in annotator_01_annotation_template_updated PDF
non_target (actor_b) rows have blank label cells instead of "not_applicable". Under strict D2 rules, blank labels are invalid and are not silently converted to "absent" or inferred without explicit validation reporting.
unknown_reason contains the literal string "blank" on present/absent rows instead of an empty cell (""), which violates D2 (unknown_reason is only permitted when label == "unknown").
PDF margin truncation: The paginated PDF export truncates long text_original and notes values, making the raw .xlsx workbook or pilot_conv_*.json files required for exact text_sha256 verification of those 5 pilot texts.