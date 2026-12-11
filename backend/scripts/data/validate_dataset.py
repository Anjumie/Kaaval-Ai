import json, sys, collections
LABELS={"TRUST_BUILDING","ISOLATION","SECRECY","SEXUALIZATION","COERCION"}
path=sys.argv[1]; errs=[]; cids=set(); mids=set(); cnt=collections.Counter(); lab=collections.Counter()
for ln,line in enumerate(open(path,encoding="utf-8"),1):
    try: c=json.loads(line)
    except Exception as e: errs.append(f"line {ln}: invalid JSON {e}"); continue
    cid=c.get("conversation_id","?")
    if cid in cids: errs.append(f"{cid}: duplicate conversation_id")
    cids.add(cid)
    if not cid.startswith("SYN_ADI_"): errs.append(f"{cid}: bad prefix")
    if c.get("synthetic") is not True or c.get("source_type")!="synthetic": errs.append(f"{cid}: synthetic flags")
    ms=c.get("messages",[])
    if not 5<=len(ms)<=15: errs.append(f"{cid}: message count {len(ms)}")
    union=set(); prev=-1
    for m in ms:
        if m["message_id"] in mids: errs.append(f"{m['message_id']}: duplicate id")
        mids.add(m["message_id"])
        if m["review_status"]!="PENDING": errs.append(f"{m['message_id']}: review_status")
        if m["timestamp_offset_minutes"]<prev: errs.append(f"{m['message_id']}: timestamp order")
        prev=m["timestamp_offset_minutes"]
        for s in m["stage_labels"]:
            if s not in LABELS: errs.append(f"{m['message_id']}: bad label {s}")
        union|=set(m["stage_labels"])
        for sp in m["evidence_spans"]:
            if m["original_text"][sp["start_char"]:sp["end_char"]]!=sp["text"]: errs.append(f"{m['message_id']}: span mismatch")
            if sp["label"] not in m["stage_labels"]: errs.append(f"{m['message_id']}: span label not in stage_labels")
        for s in m["stage_labels"]:
            if not any(sp["label"]==s for sp in m["evidence_spans"]): errs.append(f"{m['message_id']}: label without span")
    if set(c["conversation_labels"])!=union: errs.append(f"{cid}: conversation_labels != union of message labels")
    if not c["label_rationale"]: errs.append(f"{cid}: missing rationale")
    cnt[c["scenario_type"]]+=1
    for l in c["conversation_labels"]: lab[l]+=1
print("conversations:",len(cids),"messages:",len(mids))
print("by scenario_type:",dict(cnt)); print("by label:",dict(lab) or "none (all benign)")
print("ERRORS:" if errs else "validation passed (structure only; NOT human verification)")
for e in errs: print(" -",e)