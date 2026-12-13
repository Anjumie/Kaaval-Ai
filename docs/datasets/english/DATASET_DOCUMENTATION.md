# Kaaval AI English Synthetic Conversation Dataset: Documentation

**Dataset file:** `kaaval_ai_english_negatives_v1.jsonl`
**Version:** v1 (negatives only)
**Owner:** Aditya ML, Kaaval AI project (LBSITW)

> ## Status
> - All content is **AI-generated and fictional**. Nothing has been reviewed by a human, the project guide or any domain expert. Every message has `review_status: "PENDING"`.
> - This version contains **only benign and hard-negative conversations**. It has **no positive examples** for any of the five labels.
> - It is **not ready for training** a grooming-pattern classifier, and it must not be described as human-verified. See section 6 for what is still missing.
> - A label (or its absence) is a signal for human review, never proof of anything about any person.

---

## 1. Files

| File | Purpose |
|---|---|
| `kaaval_ai_english_negatives_v1.jsonl` | 110 conversations (the accepted 10-conversation sample plus 100 new ones), IDs `SYN_ADI_0001` to `SYN_ADI_0110` |
| `kaaval_ai_english_sample_batch.jsonl` | The accepted first batch of 10, unchanged (also contained in the file above) |
| `validate_dataset.py` | Structural validator (v2) |
| `test_validator.py` | Self-test proving the validator catches 24 classes of fault (26 checks in total) |
| `validation_output_negatives_v1.txt`, `validation_report_negatives_v1.json` | Validator output for v1 |
| `ANNOTATION_GUIDELINE.md` | Definitions, boundaries and workflow for human annotators |
| `annotation_template_positive_review.jsonl` | Blank record format for qualified reviewers working with approved research material (`REF_ADI_` IDs) |
| `annotation_sheet_template.csv` | Spreadsheet for double annotation and adjudication |
| `batch_sample_summary.md`, `validation_output.txt` | Earlier sample-batch artefacts (v1 validator) |

---

## 2. Composition (computed by the validator, not estimated)

| Measure | Value |
|---|---|
| Conversations | 110 |
| Messages | 678 |
| Messages per conversation | 5 to 8 (5: 22, 6: 57, 7: 22, 8: 9) |
| Conversations with any grooming-pattern label | **0** |
| Benign / hard-negative share | 100% |

**By scenario type**

| Scenario type | Count |
|---|---|
| `benign_hard_negative_trust_lookalike` | 14 |
| `benign_hard_negative_isolation_lookalike` | 15 |
| `benign_hard_negative_secrecy_lookalike` | 15 |
| `benign_hard_negative_sexualization_lookalike` | 10 |
| `benign_hard_negative_coercion_lookalike` | 14 |
| `benign_hard_negative_adult_youth_professional` | 10 |
| `benign_hard_negative_teacher_student` | 1 |
| `benign_friendship` / `benign_college_school` / `benign_hobby` / `benign_entertainment` / `benign_family` / `benign_emotional_support` / `benign_disagreement` | 4 each (28) |
| `benign_privacy_boundary` | 2 |
| `benign_emotional_closeness` | 1 |
| **Total** | **110** |

**By quality flag:** 87 conversations carry `hard_negative` and 23 carry `easy_negative`. Six conversations carry `boundary_case_for_review` to point reviewers to cases where an annotator might reasonably disagree (for example a playful sibling threat, a stage kiss on the cheek, a school counsellor appointment). Other flags describe the lookalike or context (for example `parental_rule`, `public_community`, `institutional_confidentiality`).

---

## 3. Schema

One JSON object per line, UTF-8, no code fences.

### 3.1 Conversation object

| Field | Type | Description |
|---|---|---|
| `conversation_id` | string | `SYN_ADI_NNNN` (synthetic) or `REF_ADI_NNNN` (approved research material). Unique. |
| `scenario_type` | string | Category. Anything starting `benign` must have no labels. `pending_annotation` is allowed only in annotated mode. |
| `scenario_description` | string | One-line fictional scenario. |
| `source_type` | string | `"synthetic"` here. Research records use another value, for example `approved_research_corpus`. |
| `messages` | array | 5 to 15 message objects. |
| `conversation_labels` | array | Subset of the five labels. Must equal the union of message-level labels. |
| `label_rationale` | array of strings | Short explanation per labelled pattern, or why a lookalike is benign. |
| `quality_flags` | array of strings | Reviewer-facing flags (see the guideline, section 9). |
| `synthetic` | boolean | `true` for generated records. |
| `provenance` | object | Annotated mode only: `corpus_name`, `approval_reference`, `annotator_ids`, plus optional terms and adjudication fields. |

### 3.2 Message object

| Field | Type | Description |
|---|---|---|
| `message_id` | string | `<conversation_id>_M###`, numbered in order from 001. |
| `speaker` | string | `PERSON_A` or `PERSON_B`. |
| `timestamp_offset_minutes` | integer | Minutes from the first message. Non-negative and never decreasing. |
| `original_text` | string | The message exactly as written. Never altered. |
| `language_label` | string | `ENGLISH` for this dataset. |
| `normalized_manglish`, `malayalam_script`, `english_gloss` | string | Empty here. Reserved for the Manglish pipeline. |
| `token_labels` | array | Empty here. Reserved for token-level language labels. |
| `stage_labels` | array | Labels on this message: `TRUST_BUILDING`, `ISOLATION`, `SECRECY`, `SEXUALIZATION`, `COERCION`. |
| `evidence_spans` | array | One entry per supporting phrase: `label`, `start_char`, `end_char`, `text`. |
| `context` | string | Reviewer note on contextual cues stated in the text. |
| `review_status` | string | `PENDING` for everything in v1. Other allowed values: `IN_REVIEW`, `APPROVED`, `REJECTED`, `NEEDS_REVISION`. |

**Span convention.** Offsets follow Python slicing: `original_text[start_char:end_char] == text`. Because v1 has no labelled messages, no spans exist yet. The validator and its tests cover span correctness for when positives arrive.

---

## 4. Label definitions (summary)

Full definitions, indicators, lookalikes and decision questions are in `ANNOTATION_GUIDELINE.md`. In one line each:

- **TRUST_BUILDING:** closeness or reliance cultivated disproportionately to the relationship, in a way that lowers the person's guard or builds dependence.
- **ISOLATION:** discouraging or undermining the person's contact with, or reliance on, friends, family or other protective people.
- **SECRECY:** asking or pressuring someone to conceal the communication or activity from people who would normally be involved or protective.
- **SEXUALIZATION:** steering toward sexual topics or sexualised attention to a person, especially a person who is or appears to be a minor (non-graphic forms included).
- **COERCION:** pressure, threats, manipulation or conditional leverage used to control another person's decisions.

Labels are multi-label, assigned from the whole conversation and never from a single keyword.

---

## 5. How v1 was produced

- The 100 new conversations were written directly by the AI assistant in four batches of 25, as hard-coded examples with a deterministic builder script (timestamps use a seeded random generator, so the build is reproducible).
- The accepted 10-conversation sample was included unchanged.
- The conversations are fictional and contain no real people. Speakers are `PERSON_A` and `PERSON_B`.
- **No positive examples were generated.** Annotated grooming conversations would work as a labelled catalogue of concerning tactics, so positives are to come from approved research material labelled by qualified humans (see section 7).
- Hard negatives were written to *share surface features* with each pattern (confidentiality, closeness, declined invitations, stated consequences, body or romance topics, adult-youth professional contact) while clearly lacking its function.
- The "why it is benign" rationale on each record was written by the same AI that wrote the conversation. It is an author's intent, not an independent judgement.

---

## 6. Limitations

**Coverage**
1. **No positives.** A classifier trained on this file alone would learn nothing about the five patterns. The file supports false-positive evaluation and hard-negative mining only.
2. **Narrow length range.** Conversations have 5 to 8 messages, although the target range was 5 to 15. Longer context windows (important for staged patterns) are not represented.
3. **Strict alternation.** Speakers alternate A, B, A, B. Real chats have bursts, double-texts, interruptions and multi-party threads.
4. **Two-person, English-only, mostly clean text.** Few typos, little slang, no code-mixing, no emoji-heavy or abbreviation-heavy chat, no images or other modalities.
5. **Setting skew.** Many scenarios reflect an Indian college and school setting written by one assistant, with a polite, tidy register. Other cultures, platforms and registers are absent.

**Label quality**
6. **Unreviewed.** "Benign" means the author intended no pattern. A human reviewer may disagree on boundary cases, and the six `boundary_case_for_review` records are the most likely candidates.
7. **Single author, single method.** There is no inter-annotator agreement, no adjudication and no domain-expert input.
8. **Possible shortcut learning.** If positives are later written differently from negatives (for example in tone or length), a model could learn those differences rather than the patterns. Matching style, length and vocabulary between negatives and positives is essential.
9. **Hard negatives are only as hard as the author imagined.** Real-world confusable cases will be more subtle.
10. **Adult-youth contexts are limited** to clearly professional, transparent exchanges. They show what ordinary looks like, not the full range of ambiguous real cases.

**Reuse**
11. Do not use model scores trained on this data to judge any real person. Labels are triage signals for investigator review.
12. Do not report performance numbers from this data as evidence of real-world accuracy.

---

## 7. Path to a usable dataset (not done yet)

1. Obtain **approval** from the project guide and institution for any research material containing real or realistic concerning conversations, and record the approval reference.
2. Use `annotation_template_positive_review.jsonl` (`REF_ADI_` IDs, `provenance` filled in) and `annotation_sheet_template.csv` with **two independent qualified annotators plus an adjudicator**, following `ANNOTATION_GUIDELINE.md`.
3. Pilot the guideline on a small set and revise it. Add reviewer wellbeing arrangements before starting.
4. Match positives and negatives on style, length and platform to reduce shortcut cues.
5. Extend negatives to longer conversations, bursty turn-taking, noisier language and multi-party threads.
6. Report agreement statistics and hold out a test split that no one tunes against.
7. Review the Manglish side separately: definitions of coded terms and politeness conventions differ by language.

---

## 8. Validation procedure

**Run:**

```
python3 test_validator.py
python3 validate_dataset.py kaaval_ai_english_negatives_v1.jsonl --json-report report.json
```

For approved research records: `python3 validate_dataset.py FILE.jsonl --mode annotated`. After genuine human review, add `--allow-reviewed` to accept statuses other than `PENDING`.

**What `validate_dataset.py` checks** (errors fail the run; the exit code is 1):

- File: valid UTF-8, no BOM, no blank lines, no Markdown fences, one valid JSON object per line.
- Missing fields and wrong types at conversation, message, span and provenance level.
- ID format (`SYN_ADI_NNNN` or `REF_ADI_NNNN`), duplicate conversation IDs, duplicate message IDs, message IDs not matching their conversation and order.
- Invalid labels at message, span and conversation level; duplicate labels.
- Evidence spans: integer offsets, `0 <= start < end <= len(text)`, exact substring match, span label present in `stage_labels`, and every stage label backed by at least one span.
- `conversation_labels` equal to the union of message-level labels.
- `benign*` scenarios have no labels; non-benign scenarios have at least one.
- `review_status` recognised, and `PENDING` unless `--allow-reviewed`; `synthetic` true and `source_type` `"synthetic"` in synthetic mode.
- Message count 5 to 15, valid speakers and language label, non-empty text, non-negative and non-decreasing timestamps, non-empty rationale.

**Warnings** (reported, not failing): unexpected extra fields, identical long messages across conversations, near-duplicate conversations (token Jaccard above 0.8), fewer rationale entries than labels.

**Result for v1:** 110 conversations, 678 messages, 0 errors, 0 warnings. The self-test passes 26 of 26 checks (it detects every fault it injects).

**What validation does *not* show.** It does not show that the text is realistic, that labels are correct, that the examples are safe or well balanced, that the dataset is representative, or that it is ready for training. It is not human verification.

**Template note.** The blank `annotation_template_positive_review.jsonl` also passes the structural check because it contains placeholders. A passing result for a template means only that its shape is right.

---

## 9. Ethics and use

- The dataset is intended for academic evaluation and development of a human-in-the-loop investigator-support tool.
- Positive-class work uses only approved material, with redaction, reviewer wellbeing measures and an escalation route (see the guideline, section 2).
- Do not use these records to train or evaluate systems that make decisions about real people without human review.

## 10. Changelog

| Version | Change |
|---|---|
| v1 | 110 benign and hard-negative conversations; validator v2 with self-test; annotation guideline v0.1; annotation templates; documentation. Unreviewed. |