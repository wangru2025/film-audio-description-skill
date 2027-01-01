#!/usr/bin/env python3
"""Expand compact agent analysis into canonical segment artifacts."""
import argparse
import json
from pathlib import Path

from audit_narration_overlap import translation_exception_valid

def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def intersect(a, b, c, d):
    return max(0, min(b, d) - max(a, c))

def require(value, fields, label):
    missing = [field for field in fields if value.get(field) in (None, "", [])]
    if missing:
        raise SystemExit(f"{label} missing: {', '.join(missing)}")

def overlap_classification(event):
    explicit = event.get("classification")
    if explicit:
        return explicit
    role = str(event.get("speech_role") or event.get("source_kind") or "").lower()
    if role in ("asr_error", "likely_asr_error"):
        return "likely_asr_error"
    if role in ("background_speech", "background_voice", "song_lyrics", "lyrics", "chant"):
        return "background_speech_or_song"
    if role in ("non_speech", "sound_effect", "music"):
        return "non_speech_audio"
    if event.get("protected") is True:
        return "confirmed_protected_dialogue"
    return "confirmed_unprotected_dialogue" if event.get("provenance") not in (None, "raw_asr") else "unresolved"

def main():
    p = argparse.ArgumentParser(description="Validate compact semantic input and write canonical segment JSON.")
    p.add_argument("project_dir")
    p.add_argument("segment_id")
    args = p.parse_args()
    root = Path(args.project_dir).resolve()
    segment = root / "segments" / args.segment_id
    package = load(segment / "work-package.json")
    data = load(segment / "analysis-input.json")
    if data.get("segment_id") != args.segment_id:
        raise SystemExit("analysis-input segment_id mismatch")
    evidence = {item["id"]: item for item in package.get("evidence", [])}
    transcript = package.get("dialogue_context", package.get("transcript_context", []))
    presence = package.get("speech_presence_context", transcript)
    subtitles = package.get("subtitle_context", [])
    dialogue_by_id = {str(item.get("id")): item for item in transcript if item.get("id") is not None}
    subtitle_by_id = {str(item.get("id")): item for item in subtitles if item.get("id") is not None}
    candidate_slots = {str(item.get("id")): item for item in package.get("candidate_slots", [])}
    observations, local = [], {}
    for index, item in enumerate(data.get("observations", []), 1):
        require(item, ("local_id", "evidence_ids", "subject", "action", "location", "confidence"), f"observation {index}")
        if item["local_id"] in local:
            raise SystemExit(f"Duplicate local_id: {item['local_id']}")
        missing = [value for value in item["evidence_ids"] if value not in evidence]
        if missing:
            raise SystemExit(f"Unknown evidence IDs for {item['local_id']}: {missing}")
        frames = sorted(evidence[value]["timestamp"] for value in item["evidence_ids"])
        observation_id = f"{args.segment_id}-obs-{index:04d}"
        local[item["local_id"]] = observation_id
        sound_sufficient = bool(item.get("sound_sufficient", False))
        observation = {"id": observation_id, "start": float(item.get("start", frames[0])), "end": float(item.get("end", frames[-1])), "subject": item["subject"], "action": item["action"], "object": item.get("object"), "location": item["location"], "evidence_frames": frames, "evidence_ids": item["evidence_ids"], "evidence_type": "visual", "sound_sufficient": sound_sufficient, "dialogue_support_only": bool(item.get("dialogue_support_only", True)), "confidence": float(item["confidence"]), "uncertainty": item.get("uncertainty"), "subject_character_ids": item.get("subject_character_ids", [])}
        if sound_sufficient:
            require(item, ("visible_state", "stability_reason", "sound_conveys"), f"no-cue observation {item['local_id']}")
            observation.update({"visible_state": item["visible_state"], "stability_reason": item["stability_reason"], "sound_conveys": item["sound_conveys"], "crosses_visual_event": False})
        observations.append(observation)
    cues = []
    for index, item in enumerate(data.get("cues", []), 1):
        require(item, ("observation_ref", "text", "visual_beat_id", "reason", "added_value", "soundtrack_gap", "atomic_facts"), f"cue {index}")
        if item["observation_ref"] not in local:
            raise SystemExit(f"Unknown observation_ref: {item['observation_ref']}")
        observation = next(value for value in observations if value["id"] == local[item["observation_ref"]])
        if observation["sound_sufficient"]:
            raise SystemExit(f"Cue references sound-sufficient observation: {item['observation_ref']}")
        event = float(item.get("visual_event_time", observation["evidence_frames"][0]))
        start = float(item.get("start", event))
        duration = float(item.get("review_duration", max(2.2, len(str(item["text"])) * 0.24)))
        end = start + duration
        intersections = []
        for i, line in enumerate(presence, 1):
            amount = intersect(start, end, float(line["start"]), float(line["end"]))
            if amount:
                intersections.append({"dialogue_event_id": str(line.get("id", f"speech-{i}")),
                                      "overlap_seconds": round(amount, 3),
                                      "classification_hint": overlap_classification(line),
                                      "protected": line.get("protected") is True,
                                      "source_kind": line.get("source_kind") or line.get("speech_role") or "speech_presence",
                                      "source_ids": line.get("source_ids", [])})
        overlap_ids = [value["dialogue_event_id"] for value in intersections]
        facts = item["atomic_facts"]
        if not any(value.get("role") == "subject" and value.get("priority") == "required" for value in facts) or not any(value.get("role") in ("action", "state") and value.get("priority") == "required" for value in facts):
            raise SystemExit(f"cue {index} atomic_facts must include required subject and action/state")
        slot_ref = item.get("slot_ref"); slot = candidate_slots.get(str(slot_ref)) if slot_ref else None
        if slot_ref and slot is None:
            raise SystemExit(f"cue {index} references unknown slot: {slot_ref}")
        if slot and (start < float(slot["start"]) - .001 or end > float(slot["end"]) + .001):
            raise SystemExit(f"cue {index} does not fit candidate slot {slot_ref}")
        available_slot = {"id": slot_ref, "start": float(slot["start"]), "end": float(slot["end"]),
                          "capacity_seconds": float(slot.get("capacity_seconds", float(slot["end"]) - float(slot["start"]))) } if slot else {"id": None, "start": start, "end": end, "status": "agent_proposed_unverified"}
        review = item.get("overlap_review")
        if intersections and not isinstance(review, dict):
            review = {"classification": "unresolved", "decision": "ask_user", "reason": "speech intersection requires evidence review"}
        placement_attempts = item.get("placement_attempts", [])
        cue_kind = item.get("cue_kind", "visual_description")
        translation_exception = item.get("translated_subtitle_exception")
        translation_ok = False
        if cue_kind == "translated_subtitle_readout":
            probe = {"cue_kind": cue_kind, "text": item["text"], "start": start, "duration": duration,
                     "translated_subtitle_exception": translation_exception}
            translation_ok, reasons = translation_exception_valid(probe, intersections, dialogue_by_id, subtitle_by_id)
            if not translation_ok:
                raise SystemExit(f"cue {index} invalid translated subtitle exception: {', '.join(reasons)}")
            if not isinstance(review, dict) or review.get("classification") != "translated_subtitle_readout" or review.get("decision") != "read_translation":
                raise SystemExit(f"cue {index} translation readout requires translated_subtitle_readout/read_translation review")
        if intersections and not placement_attempts and not translation_ok:
            raise SystemExit(f"cue {index} overlaps speech but has no placement_attempts")
        cues.append({"id": f"{args.segment_id}-cue-{index:03d}", "start": start, "text": item["text"],
                     "observation_ids": [observation["id"]], "evidence_frames": observation["evidence_frames"], "evidence_ids": observation["evidence_ids"],
                     "subject_character_ids": item.get("subject_character_ids", observation.get("subject_character_ids", [])),
                     "visual_beat_id": item["visual_beat_id"], "reason": item["reason"], "added_value": item["added_value"], "soundtrack_gap": item["soundtrack_gap"],
                     "cue_kind": cue_kind, "translated_subtitle_exception": translation_exception,
                     "confidence": float(item.get("confidence", observation["confidence"])),
                     "requires_user_review": bool(item.get("requires_user_review", False) or intersections),
                     "placement_class": "C" if intersections else item.get("placement_class", "B"), "available_slot": available_slot,
                     "computed_dialogue_overlaps": overlap_ids, "dialogue_overlap_candidates": intersections,
                     "dialogue_overlap_status": "resolved_translation_exception" if translation_ok else "detected_unreviewed" if intersections else "none",
                     "overlap_permission": "translation_readout_exception" if translation_ok else "pending_review" if intersections else "none_needed", "overlap_review": review,
                     "placement_decision": item.get("placement_decision", "candidate placement pending coordinator audit"),
                     "visual_event_time": event, "visual_event_type": item.get("visual_event_type", "action"),
                     "temporal_displacement": round(start - event, 3), "atomic_facts": facts,
                     "placement_attempts": placement_attempts, "review_duration": duration, "duration": duration,
                     "voice": None, "rate": None, "uncertainty": item.get("uncertainty")})
    write(segment / "manifest.json", {"schema_version": 1, "segment_id": args.segment_id, "start": package["start"], "end": package["end"], "overlap_before": package.get("overlap_before", 0), "overlap_after": package.get("overlap_after", 0), "analysis_mode": package.get("analysis_mode", "scene_segment"), "formal": True, "status": "drafted", "source_shot_ids": [value.get("id") for value in package.get("shots", [])], "evidence_frame_count": len(evidence)})
    write(segment / "evidence-index-proposal.json", {"schema_version": 1, "segment_id": args.segment_id, "frames": list(evidence.values())})
    write(segment / "observations.json", {"schema_version": 1, "segment_id": args.segment_id, "observations": observations})
    write(segment / "draft-cues.json", {"schema_version": 1, "segment_id": args.segment_id, "cues": cues})
    proposals = data.get("bible_proposals", {})
    write(segment / "bible-proposals.json", {"schema_version": 1, "segment_id": args.segment_id, "characters": proposals.get("characters", []), "locations": proposals.get("locations", []), "objects": proposals.get("objects", []), "story_state": proposals.get("story_state", {})})
    print(json.dumps({"segment": args.segment_id, "observations": len(observations), "cues": len(cues), "dialogue_overlaps": sum(bool(value["computed_dialogue_overlaps"]) for value in cues)}, ensure_ascii=False))

if __name__ == "__main__":
    main()
