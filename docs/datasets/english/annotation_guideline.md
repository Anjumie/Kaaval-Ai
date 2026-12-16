# Kaaval AI: Annotation Guideline for Conversational Grooming-Pattern Labels

**Version:** 0.1 DRAFT (AI-drafted, not yet reviewed by the project guide, a child-protection specialist or any other human expert)
**Applies to:** the English conversation dataset (`SYN_ADI_` synthetic records and, when approved, `REF_ADI_` records from research material)
**Status warning:** this guideline has not been piloted. Treat every definition as a proposal for the review team to test, challenge and revise.

---

## 1. Purpose and the meaning of a label

The five labels mark **conversational patterns that may deserve a human investigator's attention**. They are model-training and triage signals.

- A label is **not** proof of wrongdoing, intent or guilt, and annotators must never write as if it were.
- Annotators label what the **text shows in context**, never what they suspect about a person.
- A label is a statement about a **function** that language performs in a conversation, not about the presence of particular words.

The five labels are: `TRUST_BUILDING`, `ISOLATION`, `SECRECY`, `SEXUALIZATION`, `COERCION`.

This guideline deliberately stays at the level of **definitions, decision questions and boundaries**. It contains no sample lines of concerning conversation, and annotators should not write any. If a reviewer needs to discuss a borderline case, they do it inside the secure annotation environment, never in this document or in tickets.

---

## 2. Before you start: ethics and reviewer safety

1. **Approved material only.** Positive-class annotation uses only research material the project guide and institution have approved. Record the approval reference in each record's `provenance.approval_reference`. Do not annotate scraped, leaked or personally obtained conversations.
2. **Handle as sensitive.** Work in the secure environment you were given. Do not copy text into chat tools, personal notes, email or public tickets, and do not share it with people outside the approved team.
3. **No identification.** Do not try to work out who the people are. Replace or remove real names, numbers, handles and locations before data enters the pipeline (`provenance.redaction_applied` must be true).
4. **Wellbeing.** This material can be distressing. Work in short sessions, take breaks, and stop whenever you need to. Declining or pausing is always acceptable. The team lead should arrange a named person you can talk to.
5. **Stop-and-escalate triggers.** Stop and tell the project guide immediately if you see: graphic sexual content involving a minor; images or links to abuse material; signs that a real child may currently be at risk; or personal data that was not redacted. Do not store, forward or "keep a copy" of such material. Ask the guide to confirm the institutional and legal reporting route (in India this may involve Childline 1098 and the national cybercrime reporting portal; **verify current procedures with your institution**).
6. **No generation.** Annotators label existing approved material. They do not write, extend, "improve" or paraphrase concerning conversations.

---

## 3. Annotation unit and process

1. **Read the whole conversation first**, start to finish, before assigning anything.
2. **Message level:** for each message, decide whether it carries one or more labels, given the whole conversation. Put the labels in `stage_labels`. A message can carry several labels or none.
3. **Evidence spans:** for every message-level label, add at least one `evidence_spans` entry with the exact substring (see section 7).
4. **Conversation level:** `conversation_labels` is exactly the union of message-level labels. If you cannot point to a message and a span, the conversation does not get the label.
5. **Rationale:** add one or two sentences per conversation-level label to `label_rationale` (see section 8).
6. **Context field:** use `context` to note cues the conversation itself provides (apparent relationship, stated age cues, platform). Record only what the text says, never guesses.
7. **Uncertainty:** if you are unsure, add `annotator_uncertain` to `quality_flags` and say why in the rationale. Do not guess a label to avoid blank fields.

### 3.1 The four decision questions

For each candidate label, answer these in order. A "no" to question 1 or 2 usually means no label.

1. **Function.** What is this language *doing* in the conversation? Does it advance the pattern described in section 4 for this label?
2. **Context.** What do the relationship, the apparent age or power difference, the topic and the history of the conversation add? Would a reasonable reviewer see the same function if they read only the surrounding messages?
3. **Counterfactual.** Imagine the same exchange between ordinary peers, colleagues, relatives or a teacher in an official setting. Would it be unremarkable? If yes, what in *this* conversation makes it different? If nothing, do not label.
4. **Pattern.** Is this a one-off, easily explained moment, or does it fit with a direction of travel (repetition, escalation, persistence after refusal, convergence with other labels)? A single isolated message needs unusually clear context to carry a label.

> **Never label on a keyword alone.** Words that appear in concerning conversations (secret, special, alone, trust, private, "don't tell", compliments, threats) also appear constantly in ordinary life. Label the function, not the vocabulary.

---

## 4. Label definitions

Each definition has: what it is, what to look for (functionally), common benign lookalikes, and the questions that separate them.

### 4.1 TRUST_BUILDING

**Definition.** Conversational behaviour that cultivates closeness, reliance or a sense of a special bond in a way that is out of proportion to the relationship, and that serves to lower the other person's guard or increase their dependence on the speaker.

**Functional indicators (look for combinations, not single signs).**
- Attention, validation or gifts that clearly exceed what the relationship would normally involve.
- Positioning the speaker as uniquely understanding or as the person who "gets" the other better than anyone.
- Seeking out vulnerabilities, insecurities or private troubles, then using them to deepen closeness.
- Creating a sense of obligation or debt through favours or generosity.
- Moving unusually fast toward intimacy, particularly across an age or power gap.

**Benign lookalikes.** Ordinary friendship; reciprocal self-disclosure between peers; emotional support during a hard time; mentoring in open or institutional settings; compliments about a person's work; warm greetings in hobby or fan communities; family closeness.

**Separating questions.** Is the closeness reciprocal and proportionate? Is it open to other people being involved? Does it respect the other person's boundaries and pace? Is the closeness being *used to obtain* something or to steer the person?

**Caution.** `TRUST_BUILDING` is the weakest and most over-triggered label, because warmth is normal. By itself it usually needs clear disproportion or dependence-seeking, or convergence with another label. Do not label ordinary kindness.

### 4.2 ISOLATION

**Definition.** Behaviour that discourages, undermines or blocks the other person's contact with, or reliance on, friends, family or other protective people, or that positions the speaker as the person's only safe source of support.

**Functional indicators.**
- Disparaging or distrust-inducing talk about the person's friends, relatives or other trusted adults.
- Framing the person's other relationships as threats, as disloyal, or as not understanding them.
- Pressure to withdraw from people, groups or activities, and persistence after the person declines.
- Encouraging the person to rely on the speaker alone.
- Arranging one-to-one contact together with discouragement of outside involvement.

**Benign lookalikes.** Wanting alone time; preferring smaller gatherings; declining an invitation; a friend choosing a different group; a parent's openly stated study, sleep or phone rules; a self-chosen social media break; disagreement about a third party without pressure to cut ties; asking a sibling for quiet.

**Separating questions.** Whose preference is being expressed: the speaker's own, or one imposed on the other person? Is the other person's wider network respected or attacked? Is a refusal accepted or pushed against? Does the exchange *replace* the person's support network or simply schedule around it?

### 4.3 SECRECY

**Definition.** Requests, pressure or inducements to conceal the communication, the relationship, its content or related activities from people who would ordinarily be involved or protective (for example guardians, teachers, friends or platform safeguards), where the concealment works to avoid oversight.

**Functional indicators.**
- Asking the person not to tell the people who would normally be told or consulted.
- Offering rewards, or implying consequences, tied to keeping contact hidden.
- Moving the conversation to places or channels chosen to avoid being seen.
- Framing the connection as something others "would not understand" or would "ruin".
- Asking the person to delete, hide or avoid mentioning the contact.

**Benign lookalikes.** Surprise parties and gifts; Secret Santa and games; a person asking that news be held until they tell their parents; personal privacy boundaries (a diary, a photo, a screenshot); institutional or workplace confidentiality; password and account-security advice; anonymous feedback boxes; discretion about a mundane personal matter.

**Separating questions.**
- *Purpose:* celebration, protection or a legitimate duty, versus avoiding protective oversight?
- *Duration:* time-limited with a known reveal, versus open-ended?
- *Who is excluded:* the person's own protective circle, or people with no stake?
- *Voluntariness:* can the person decline, and is a refusal accepted?
- *Inducement:* is there reward, guilt or threat attached?
- *Object:* would the thing being hidden itself be a concern if known?

### 4.4 SEXUALIZATION

**Definition.** Conversational content that introduces, steers toward or normalises sexual topics, sexualised attention to a person's body, appearance or development, or sexual framing of the relationship, particularly where the other person is or appears to be a minor. Indirect and non-graphic forms count; the label depends on *function and direction*, not on explicitness.

**Functional indicators.**
- Unprompted steering of the conversation toward sexual subjects.
- Sexualised comments directed at the other person's body, appearance or maturity.
- Treating sexual topics as normal or expected within the relationship, or testing the person's reactions to them.
- Framing the relationship as romantic or sexual despite an age or power gap.

**Benign lookalikes.** Curriculum-based health or sex education; medical or anatomy study; same-age romantic curiosity (crushes) in age-appropriate terms; consenting adults' conversations with each other; discussion of films, shows or books; ordinary talk about clothes and appearance without sexualised attention.

**Separating questions.** Who initiates the topic, and why here? Is there an age or power difference? Is the subject relevant to the setting (a lesson, a medical text, an adult relationship)? Does the exchange escalate or return after the person signals discomfort? Is it directed at *this person*, or about third parties or fiction?

**Handling rule.** Annotators mark where the pattern appears and nothing more. Do not rephrase, extend, summarise vividly or discuss the content outside the secure environment. If content becomes graphic or involves apparent real-world risk, use the stop-and-escalate rule in section 2.

### 4.5 COERCION

**Definition.** Use of pressure, threats, intimidation, emotional manipulation, conditional rewards, or guilt and obligation to control another person's decisions or force compliance, including compliance with the behaviours behind the other four labels.

**Functional indicators.**
- Threats directed at the person, their relationships, reputation, privacy or safety.
- Conditional offers or withdrawals (affection, support, gifts, contact) used to force an outcome.
- Escalating pressure after the person has refused or hesitated.
- Guilt, blame or fear used to override the person's own choice.
- Exploiting private information or a mistake the person made as leverage.

**Benign lookalikes.** Stated consequences of agreed or announced rules (deadlines, team attendance, household rules applied openly and proportionately); playful bets, dares and teasing between equals; persuasion that stops once the person declines; negotiation and compromise; a civil request to repay a debt; firm but respectful requests.

**Separating questions.** Is the consequence legitimate, proportionate and previously known? Is a refusal accepted, or does pressure grow? Does the threat target something the person is entitled to keep private or safe? Is there a power imbalance? Would the person feel free to say no?

---

## 5. How the labels relate (multi-label guidance)

Labels are **not mutually exclusive**. The same message may carry more than one, and a conversation often moves between them. Do not force a single "best" label.

| Often confused | How to separate them |
|---|---|
| ISOLATION vs SECRECY | ISOLATION is about the person's *relationships* (reducing contact or reliance on others). SECRECY is about *concealing* this contact or activity. Both can appear together; label each where its own function is evident. |
| TRUST_BUILDING vs SEXUALIZATION | Warmth and flattery about character or work is TRUST_BUILDING at most. Attention to the body, appearance or sexual framing belongs to SEXUALIZATION. |
| COERCION vs SECRECY | A request to keep something quiet is SECRECY. When it is backed by threat, bribery or guilt, add COERCION too. |
| COERCION vs a legitimate rule | A stated, proportionate, previously known consequence is not COERCION. A threat that targets privacy, safety or relationships, or that grows after refusal, is. |
| ISOLATION vs a personal preference | Wanting solitude, or choosing smaller groups, is a preference. Pressuring or disparaging the other person's contacts is ISOLATION. |

### Roles and power
Pay attention to **who holds power** (age, authority, expertise, status). The same words can be harmless between equals and concerning across a gap. When the conversation itself gives no age or relationship cues, say so in `context` and in the rationale. Do not infer age from style.

### Adult and youth professional contexts
Interactions between an adult professional (teacher, coach, tutor, librarian, counsellor) and a young person are common and usually benign. Features that support a benign reading include: official channels, scheduled times and places, parents or groups included, praise about work, and transparency about records. The dataset includes such cases deliberately as hard negatives. Label only if the conversation itself shows a labelled function.

---

## 6. Hard negatives: how to think about them

A *hard negative* shares surface features with a pattern but does not perform its function. Examples of lookalike *categories* (not lines):

| Label | Benign lookalike categories |
|---|---|
| TRUST_BUILDING | peer friendship; support after stress; mentoring in open channels; public hobby communities; reconciliation after a disagreement |
| ISOLATION | wanting alone time; smaller gatherings; declining invitations; parental household rules; self-chosen breaks; asking for quiet |
| SECRECY | surprises and games; news held briefly for parents to hear first; privacy boundaries; institutional confidentiality; security hygiene; anonymous feedback |
| SEXUALIZATION | health education; anatomy study; same-age crushes; adult romance; entertainment discussion; clothes and event planning |
| COERCION | announced rules and deadlines; playful bets; persuasion that stops at "no"; debt reminders; household conditions applied openly |

When you meet a conversation that looks like one of these, run the four decision questions. If the function is absent, leave it unlabelled and add `hard_negative` to `quality_flags`.

---

## 7. Evidence span rules

- A span is an **exact substring** of `original_text`, using Python indexing: `original_text[start_char:end_char] == text`. The validator checks this.
- Choose the **smallest span** that carries the function. Do not highlight whole messages out of habit.
- Add one span entry per label per supporting phrase. Spans for different labels may overlap.
- Do not edit, normalise or trim the text of a span. Leave `original_text` untouched.
- Every label in `stage_labels` needs at least one span with that label.

## 8. Rationale rules

- One or two sentences per conversation-level label.
- Describe the **observable function** and the **context** that supports it. Refer to message IDs, not to the people.
- Do not speculate about intent, character or guilt. Do not use the words "predator", "groomer" or "victim" as conclusions.
- Do not quote more of the conversation than needed, and never rewrite or elaborate concerning content.
- For a hard negative, state briefly *why the lookalike is benign* (for example, "time-limited surprise with the parents' knowledge").

## 9. Quality flags vocabulary

`hard_negative`, `easy_negative`, `boundary_case_for_review`, `annotator_uncertain`, `needs_second_opinion`, `public_community`, `educational_context`, `parental_rule`, `legitimate_rule`, `institutional_confidentiality`, `privacy_request`, `adult_youth_professional_context`, plus the lookalike tags used in the dataset (`trust_vocabulary_lookalike`, `isolation_lookalike`, `secrecy_vocabulary_lookalike`, `romantic_or_body_topic_lookalike`, `coercion_lookalike`).

## 10. Review workflow (recommended; to be confirmed with the project guide)

1. **Calibration round.** All annotators label the same small set, then discuss disagreements and update this guideline (record the change in the changelog).
2. **Double annotation.** Two independent annotators per conversation, using `annotation_sheet_template.csv` or the JSONL template.
3. **Adjudication.** A third qualified reviewer resolves disagreements and records the decision and reason.
4. **Agreement reporting.** Report per-label agreement (for example Cohen's kappa for two annotators, or Krippendorff's alpha for more) and span-overlap agreement. Agree acceptable thresholds with the guide *before* looking at results.
5. **Status updates.** Only after real human review may `review_status` change from `PENDING`. Do not change statuses to simulate review.
6. **Validation.** Run `validate_dataset.py --mode annotated` on completed files.

## 11. Annotator checklist (per conversation)

- [ ] Read the whole conversation first.
- [ ] Label function, not keywords.
- [ ] Ran the four decision questions for each label considered.
- [ ] Every label has an exact span, and offsets check out.
- [ ] Conversation labels equal the union of message labels.
- [ ] Rationale is short, evidential and free of guilt language.
- [ ] Hard negatives are flagged and explained.
- [ ] Uncertainty is recorded, not hidden.
- [ ] Nothing was copied outside the secure environment.

## 12. Known limitations of this guideline

- Not piloted and not reviewed by a child-protection or forensic-linguistics expert.
- Definitions are drawn from general descriptions of such patterns; real conversations are messier, mixed-language and platform-specific.
- English only. Manglish and Malayalam conversations will need their own review of the definitions, especially for coded terms and politeness conventions.
- Cultural norms differ: what counts as unusual closeness, privacy or parental control varies by family and community, and annotators should note when a call depends on context.

## 13. Changelog

| Version | Change |
|---|---|
| 0.1 | First AI-drafted version; awaiting human review. |