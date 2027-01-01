#!/usr/bin/env python3
"""Audit draft or rendered narration against speech events without treating ASR as truth."""
import argparse
import json
import sys
from pathlib import Path


LEGAL_CLASSIFICATIONS = {
    "confirmed_protected_dialogue", "confirmed_unprotected_dialogue", "likely_asr_error",
    "background_speech_or_song", "non_speech_audio", "translated_subtitle_readout", "unresolved"
}
RESOLVED_STATUSES = {"reviewed_keep", "reviewed_move", "reviewed_rewrite", "reviewed_split", "resolved"}


def load(path, default=None):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else default


def rows(value, key):
    if isinstance(value, list):
        return value
    if isinstance(value, dict) and isinstance(value.get(key), list):
        return value[key]
    return []

def speech_presence_events(dialogue_events, transcript_segments, presence_events=None):
    """Add broad transcript speech coverage when dialogue segmentation is fragmented."""
    result = list(dialogue_events or [])
    for item in presence_events or []:
        start = number(item.get("start")); end = number(item.get("end"))
        if start is None or end is None or end <= start:
            continue
        covered = any(number(event.get("start")) is not None and number(event.get("end")) is not None
                      and number(event["start"]) <= start + .02 and number(event["end"]) >= end - .02
                      for event in result)
        if not covered:
            value = dict(item)
            value.setdefault("source_kind", "speech_presence_union")
            value.setdefault("speech_role", "speech_presence")
            value.setdefault("provenance", "conservative union speech-presence timeline")
            result.append(value)
    next_index = 1
    for item in transcript_segments or []:
        start = number(item.get("start")); end = number(item.get("end"))
        if start is None or end is None or end <= start:
            continue
        covered = False
        for event in result:
            left = number(event.get("start")); right = number(event.get("end"))
            if left is not None and right is not None and left <= start + .02 and right >= end - .02:
                covered = True
                break
        if not covered:
            value = dict(item)
            value.update({"id": str(item.get("id", f"transcript-speech-{next_index:05d}")),
                          "source_kind": "transcript_speech", "speech_role": "speech_presence",
                          "provenance": "transcript speech coverage; classification still requires review",
                          "protected": False})
            result.append(value)
            next_index += 1
    return result


def number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def overlap(a, b, c, d):
    return max(0.0, min(b, d) - max(a, c))


def norm(value):
    return "".join(character.lower() for character in str(value) if character.isalnum() or "\u4e00" <= character <= "\u9fff")


def marked_sound_events(subtitles):
    return [event for event in subtitles or [] if event.get("protected") is True
            and event.get("kind") in ("sound_effect", "music")]


def source_overlap_findings(cue, start, end, dialogue, subtitles, policy, translated_ids=()):
    findings = []
    for event in marked_sound_events(subtitles):
        left, right = number(event.get("start")), number(event.get("end"))
        if left is not None and right is not None and overlap(start, end, left, right):
            findings.append({"severity": "error", "type": "protected_sound_overlap",
                             "cue_id": cue.get("id"), "event_id": event.get("id")})
    if policy != "prohibit":
        return findings
    speech_subtitles = [event for event in subtitles or [] if event.get("kind") in (
        "dialogue", "dialogue_translation", "simultaneous_translation", "translated_dialogue")]
    for event in [*dialogue, *speech_subtitles]:
        verified = event.get("verified") is True or event.get("protected") is True
        verification = event.get("verification")
        if isinstance(verification, dict) and verification.get("status") == "verified":
            verified = True
        linked = set(map(str, event.get("source_dialogue_event_ids") or []))
        if not verified or str(event.get("id")) in translated_ids or (linked and linked.issubset(translated_ids)):
            continue
        if event_classification(event) in ("likely_asr_error", "non_speech_audio", "background_speech_or_song"):
            continue
        left, right = number(event.get("start")), number(event.get("end"))
        if left is not None and right is not None and overlap(start, end, left, right):
            findings.append({"severity": "error", "type": "prohibited_dialogue_overlap",
                             "cue_id": cue.get("id"), "event_id": event.get("id")})
    return findings


def translation_exception_valid(cue, intersections, event_by_id, subtitle_by_id):
    exception = cue.get("translated_subtitle_exception") or {}
    if cue.get("cue_kind") != "translated_subtitle_readout":
        return False, ["cue_kind"]
    missing = [field for field in ("source_dialogue_event_ids", "subtitle_source_ids", "source_language",
                                    "target_language", "no_chinese_dub", "subtitle_verified")
               if exception.get(field) in (None, "", [])]
    source_ids = [str(value) for value in exception.get("source_dialogue_event_ids", [])]
    subtitle_ids = [str(value) for value in exception.get("subtitle_source_ids", [])]
    actual_ids = {str(value["dialogue_event_id"]) for value in intersections}
    for value in intersections:
        actual_ids.update(str(source_id) for source_id in value.get("source_ids", []))
    if not set(source_ids).issubset(actual_ids):
        missing.append("source_dialogue_event_ids_mismatch")
    source_events = [event_by_id.get(value) for value in source_ids]
    if any(event is None for event in source_events):
        missing.append("source_dialogue_event_missing")
    else:
        for event in source_events:
            language = str(event.get("language") or event.get("source_language") or "").lower()
            language_kind = str(event.get("language_kind") or "").lower()
            if language.startswith("zh") and language_kind not in ("dialect", "regional_dialect", "not_target_comprehensible"):
                missing.append("source_is_target_chinese")
            if event.get("chinese_dub_present") is True:
                missing.append("chinese_dub_present")
    subtitle_events = [subtitle_by_id.get(value) for value in subtitle_ids]
    if any(event is None for event in subtitle_events):
        missing.append("subtitle_event_missing")
    else:
        translated_text = "".join(str(event.get("text", "")) for event in subtitle_events)
        if norm(translated_text) != norm(cue.get("text", "")):
            missing.append("cue_text_not_exact_subtitle_translation")
        for event in subtitle_events:
            cue_start, cue_end = cue_interval(cue, rendered=False)
            if cue_start is not None and cue_end is not None and overlap(cue_start, cue_end, number(event.get("start")) or 0, number(event.get("end")) or 0) <= 0:
                missing.append("cue_does_not_overlap_subtitle_interval")
            if event.get("verified") is not True and (event.get("verification") or {}).get("status") != "verified":
                missing.append("subtitle_not_verified")
            language = str(event.get("language") or event.get("target_language") or "").lower()
            if not language.startswith("zh"):
                missing.append("subtitle_not_chinese")
            if event.get("kind") not in ("dialogue_translation", "simultaneous_translation", "translated_dialogue"):
                missing.append("subtitle_not_dialogue_translation")
            linked = {str(value) for value in event.get("source_dialogue_event_ids", [])}
            if not linked.intersection(source_ids):
                missing.append("subtitle_not_linked_to_source_dialogue")
    if exception.get("no_chinese_dub") is not True:
        missing.append("no_chinese_dub")
    if exception.get("subtitle_verified") is not True:
        missing.append("subtitle_verified")
    if not str(exception.get("target_language", "")).lower().startswith("zh"):
        missing.append("target_language")
    return not missing, sorted(set(missing))


def event_classification(event):
    explicit = event.get("classification")
    if explicit in LEGAL_CLASSIFICATIONS:
        return explicit
    role = str(event.get("speech_role") or event.get("source_kind") or "").lower()
    if role in ("asr_error", "likely_asr_error"):
        return "likely_asr_error"
    if role in ("background_speech", "background_voice", "song_lyrics", "lyrics", "chant"):
        return "background_speech_or_song"
    if role in ("non_speech", "sound_effect", "music"):
        return "non_speech_audio"
    if role in ("speech_presence", "transcript_speech", "unverified_asr"):
        return "unresolved"
    if event.get("protected") is True:
        return "confirmed_protected_dialogue"
    verified = event.get("verified") is True or bool(event.get("verification")) or event.get("provenance") not in (None, "raw_asr")
    return "confirmed_unprotected_dialogue" if verified else "unresolved"


def cue_interval(cue, rendered):
    if rendered:
        start = number(cue.get("audible_start")); end = number(cue.get("audible_end"))
        return start, end
    start = number(cue.get("start"))
    duration = number(cue.get("measured_duration", cue.get("duration", cue.get("review_duration"))))
    return start, start + duration if start is not None and duration is not None else None


def audit(cues, events, rendered=False, subtitles=None, transcript_segments=None, presence_events=None, dialogue_policy=None):
    findings = []
    dialogue_events = list(events or [])
    occupied_events = list(presence_events or []) if presence_events else speech_presence_events(dialogue_events, transcript_segments)
    event_by_id = {str(event.get("id")): event for event in dialogue_events + occupied_events if event.get("id") is not None}
    subtitle_by_id = {str(event.get("id")): event for event in (subtitles or []) if event.get("id") is not None}
    for cue in sorted(cues, key=lambda value: number(value.get("start")) or 0):
        cue_id = str(cue.get("id")); start, end = cue_interval(cue, rendered)
        if start is None or end is None or end <= start:
            findings.append({"cue_id": cue_id, "severity": "error", "type": "missing_cue_interval"})
            continue
        intersections = []
        for event in occupied_events:
            left = number(event.get("start")); right = number(event.get("end"))
            if left is None or right is None:
                continue
            amount = overlap(start, end, left, right)
            if amount:
                intersections.append({"dialogue_event_id": str(event.get("id")),
                                      "overlap_seconds": round(amount, 3),
                                      "classification": event_classification(event),
                                      "protected": event.get("protected") is True,
                                      "source_kind": event.get("source_kind") or event.get("speech_role") or "unknown",
                                      "source_ids": event.get("source_ids", []),
                                      "confidence": event.get("confidence")})
        declared = [str(value) for value in cue.get("computed_dialogue_overlaps", [])]
        actual_ids = [value["dialogue_event_id"] for value in intersections]
        review = cue.get("overlap_review") or {}
        status = cue.get("dialogue_overlap_status", "none" if not intersections else "detected_unreviewed")
        translated_ids = set()
        translation_valid = False
        translation_errors = []
        if review.get("classification") == "translated_subtitle_readout":
            translation_valid, translation_errors = translation_exception_valid(cue, intersections, event_by_id, subtitle_by_id)
            if translation_valid and review.get("decision") == "read_translation":
                translated_ids.update(str(i) for i in cue["translated_subtitle_exception"]["source_dialogue_event_ids"])
        findings.extend(source_overlap_findings(cue, start, end, dialogue_events, subtitles, dialogue_policy, translated_ids))
        if dialogue_policy == "prohibit" and intersections and review.get("classification") in (
                "confirmed_protected_dialogue", "confirmed_unprotected_dialogue"):
            findings.append({"severity": "error", "type": "prohibited_dialogue_overlap", "cue_id": cue_id,
                             "reason": "review confirms foreground speech in the narration interval"})
        if set(declared) != set(actual_ids):
            findings.append({"cue_id": cue_id, "severity": "error", "type": "dialogue_overlap_declaration_mismatch",
                             "declared": declared, "actual": actual_ids})
        if not intersections:
            if status not in ("none", "resolved"):
                findings.append({"cue_id": cue_id, "severity": "warning", "type": "stale_overlap_status", "status": status})
            continue
        classes = {item["classification"] for item in intersections}
        classification = review.get("classification")
        if classification not in LEGAL_CLASSIFICATIONS:
            findings.append({"cue_id": cue_id, "severity": "error", "type": "overlap_unclassified",
                             "event_classifications": sorted(classes), "intersections": intersections})
            continue
        if classification == "translated_subtitle_readout":
            if not translation_valid:
                findings.append({"cue_id": cue_id, "severity": "error", "type": "invalid_translated_subtitle_exception",
                                 "reasons": translation_errors})
            elif review.get("decision") != "read_translation":
                findings.append({"cue_id": cue_id, "severity": "error", "type": "translation_exception_wrong_decision"})
            if translation_valid:
                continue
        if not review.get("reason") or not review.get("decision"):
            findings.append({"cue_id": cue_id, "severity": "error", "type": "overlap_review_incomplete"})
        if not review.get("evidence_sources_checked"):
            findings.append({"cue_id": cue_id, "severity": "error", "type": "overlap_review_without_evidence_sources"})
        if classification in ("likely_asr_error", "background_speech_or_song") and not review.get("verification_result"):
            findings.append({"cue_id": cue_id, "severity": "error", "type": "soft_overlap_classification_without_verification"})
        if classification == "confirmed_protected_dialogue" and not cue.get("protected_overlap_approval"):
            findings.append({"cue_id": cue_id, "severity": "warning", "type": "protected_overlap_requires_exact_approval",
                             "intersections": intersections})
        if classification in ("confirmed_protected_dialogue", "confirmed_unprotected_dialogue", "background_speech_or_song") \
                and review.get("decision") == "keep" and not cue.get("placement_attempts"):
            findings.append({"cue_id": cue_id, "severity": "error", "type": "kept_overlap_without_placement_attempts"})
        if classification == "unresolved" or status == "detected_unreviewed":
            findings.append({"cue_id": cue_id, "severity": "error", "type": "overlap_not_resolved", "status": status})
        unknown = [value for value in declared if value not in event_by_id]
        if unknown:
            findings.append({"cue_id": cue_id, "severity": "warning", "type": "overlap_event_missing_from_verified_timeline",
                             "dialogue_event_ids": unknown})
    errors = [item for item in findings if item["severity"] == "error"]
    return {"schema_version": 1, "mode": "rendered" if rendered else "draft", "passed": not errors,
            "cue_count": len(cues), "finding_count": len(findings), "findings": findings}


def main():
    parser = argparse.ArgumentParser(description="Audit narration overlap with dialogue/ASR/subtitle events.")
    parser.add_argument("project_dir")
    parser.add_argument("--cues", help="Cue JSON; defaults to script/merged-draft.json")
    parser.add_argument("--rendered", action="store_true")
    parser.add_argument("--report")
    args = parser.parse_args()
    root = Path(args.project_dir).resolve()
    cue_path = Path(args.cues).resolve() if args.cues else root / "script/merged-draft.json"
    cue_data = load(cue_path, {}) or {}
    cues = rows(cue_data, "cues")
    events = rows(load(root / "timeline/dialogue-events.json", {}) or {}, "events")
    transcript = rows(load(root / "timeline/transcript.json", {}) or {}, "segments")
    presence = rows(load(root / "timeline/speech-presence.json", {}) or {}, "events")
    subtitles = rows(load(root / "timeline/subtitle-events.json", {}) or {}, "events")
    project = load(root / "project.json", {}) or {}
    report = audit(cues, events, args.rendered, subtitles, transcript, presence,
                   dialogue_policy=(project.get("preferences") or {}).get("dialogue_overlap"))
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.report:
        target = Path(args.report); target.parent.mkdir(parents=True, exist_ok=True); target.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    sys.exit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
