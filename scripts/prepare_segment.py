#!/usr/bin/env python3
"""Prepare a segment package so agents analyze instead of coding."""
import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_speech_presence import build as build_presence, is_fresh
from audit_incremental_segment_review import audit as audit_incremental_review

def load(path, default=None):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else default

def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()

def rows(value, key):
    return value if isinstance(value, list) else value.get(key, []) if isinstance(value, dict) else []

def number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None

def overlaps(value, start, end):
    left = number(value.get("start")); right = number(value.get("end", left))
    return left is not None and right is not None and left < end and right > start

def rate_value(value):
    try:
        if isinstance(value, str) and "/" in value:
            numerator, denominator = value.split("/", 1)
            return float(numerator) / float(denominator)
        return float(value)
    except (TypeError, ValueError, ZeroDivisionError):
        return None

def video_stream_facts(probe):
    for stream in rows(probe or {}, "streams"):
        if stream.get("type", stream.get("codec_type")) != "video":
            continue
        duration = number(stream.get("duration_seconds", stream.get("duration")))
        fps = rate_value(stream.get("rate", stream.get("avg_frame_rate", stream.get("r_frame_rate"))))
        return (duration if duration is not None and duration > 0 else None), fps
    return None, None

def probe_matches_source(probe, source):
    declared = probe.get("source_path") if isinstance(probe, dict) else None
    if not declared:
        return True
    try:
        return Path(declared).resolve() == source.resolve()
    except (OSError, RuntimeError):
        return False

def active_override_scopes(root, project):
    scopes = set()
    for relative in project.get("workflow_overrides", []) or []:
        record = load(root / relative, {}) or {}
        if record.get("status") == "active": scopes.update(str(value) for value in record.get("scopes", []))
    return scopes

def require_prior_incremental_reviews(root, project, segment_id, start):
    duration = number(project.get("media_duration", project.get("duration")))
    if duration is None:
        duration = max((number(item.get("end")) or 0 for item in rows(load(root / "timeline/scenes.json", {}) or {}, "scenes")), default=0) or None
    limit = number((((project.get("preferences") or {}).get("analysis") or {}).get("short_work_single_segment_max_minutes"))) or 30.0
    if duration is None or duration <= limit * 60 + 2: return
    scopes = active_override_scopes(root, project)
    if scopes.intersection(("incremental_segment_review", "all_skill_workflow")): return
    prior = []
    for directory in sorted((root / "segments").glob("segment-*")):
        if directory.name == segment_id: continue
        manifest = load(directory / "manifest.json", {}) or {}
        if manifest.get("formal") is False or manifest.get("status") == "archived": continue
        if manifest.get("end") is not None and float(manifest["end"]) <= start + .05:
            prior.append(directory.name)
    failures = []
    for prior_id in prior:
        report = audit_incremental_review(root, prior_id)
        if not report.get("passed"): failures.append({"segment_id": prior_id, "issues": report.get("issues", [])})
    if failures:
        raise SystemExit("Prior long-film segments require accepted cumulative review before creating the next segment: " + json.dumps(failures, ensure_ascii=False))

def schedule_evidence_times(times, video_duration=None, fps=None):
    guard = max(0.05, (1.0 / fps + 0.01) if fps and fps > 0 else 0.05)
    safe_last = max(0.0, video_duration - guard) if video_duration is not None else None
    scheduled = {}
    for requested in sorted(times):
        actual = min(requested, safe_last) if safe_last is not None else requested
        actual = round(max(0.0, actual), 6)
        requested = round(requested, 6)
        if actual not in scheduled or requested > scheduled[actual]:
            scheduled[actual] = requested
    return [{"timestamp": actual, "requested_timestamp": requested}
            for actual, requested in sorted(scheduled.items())], safe_last

def extract_frame(ffmpeg, source, target, timestamp, floor=0.0):
    for fallback in (0.0, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0):
        actual = max(floor, timestamp - fallback)
        if target.exists():
            target.unlink()
        result = subprocess.run(
            [ffmpeg, "-hide_banner", "-loglevel", "error", "-ss", f"{actual:.6f}",
             "-i", str(source), "-frames:v", "1", "-q:v", "3", "-y", str(target)],
            check=False,
        )
        if result.returncode == 0 and target.is_file() and target.stat().st_size > 0:
            return round(actual, 6)
    return None

def local_candidate_slots(start, end, dialogue, minimum=0.8, guard_before=0.2, guard_after=0.25,
                          dialogue_status="candidate_gap_unverified", risk="medium"):
    blocked = []
    for event in dialogue:
        left = number(event.get("start")); right = number(event.get("end"))
        role = str(event.get("speech_role") or event.get("source_kind") or "main_dialogue").lower()
        if left is None or right is None or right <= start or left >= end or role in ("likely_asr_error", "asr_error", "non_speech"):
            continue
        blocked.append((max(start, left - guard_before), min(end, right + guard_after)))
    merged = []
    for left, right in sorted(blocked):
        if not merged or left > merged[-1][1]:
            merged.append([left, right])
        else:
            merged[-1][1] = max(merged[-1][1], right)
    slots = []; cursor = start
    for left, right in merged:
        if left - cursor >= minimum:
            slots.append({"start": cursor, "end": left})
        cursor = max(cursor, right)
    if end - cursor >= minimum:
        slots.append({"start": cursor, "end": end})
    return [{"id": f"local-slot-{index:04d}", "start": round(value["start"], 3),
             "end": round(value["end"], 3), "capacity_seconds": round(value["end"] - value["start"], 3),
             "dialogue_status": dialogue_status, "risk": risk}
            for index, value in enumerate(slots, 1)]

def main():
    p = argparse.ArgumentParser(description="Create a ready-to-analyze segment package with hashed evidence frames.")
    p.add_argument("project_dir")
    p.add_argument("segment_id")
    p.add_argument("--start", type=float, required=True)
    p.add_argument("--end", type=float, required=True)
    p.add_argument("--overlap", type=float, default=20.0)
    p.add_argument("--max-gap", type=float, default=20.0)
    p.add_argument("--timestamp", type=float, action="append", default=[])
    p.add_argument("--reuse-evidence", action="store_true", help="Package already-extracted segment evidence without invoking FFmpeg.")
    p.add_argument("--force", action="store_true")
    args = p.parse_args()
    root = Path(args.project_dir).resolve()
    segment = root / "segments" / args.segment_id
    if args.end <= args.start:
        raise SystemExit("--end must be greater than --start")
    project = load(root / "project.json", {}) or {}
    require_prior_incremental_reviews(root, project, args.segment_id, args.start)
    source = Path(project.get("source_media", ""))
    if not source.is_file():
        raise SystemExit(f"Source media missing: {source}")
    scenes = rows(load(root / "timeline/scenes.json", {}), "scenes")
    selected = [s for s in scenes if float(s.get("start", -1)) < args.end and float(s.get("end", -1)) > args.start]
    if not selected:
        raise SystemExit("No scene/shot records overlap the requested range")
    probe = load(root / "media/probe.json", {}) or {}
    if not probe_matches_source(probe, source):
        probe = {}
    video_duration, video_fps = video_stream_facts(probe)
    project_duration = number(project.get("media_duration", project.get("duration"))) or video_duration
    short_limit = number((((project.get("preferences") or {}).get("analysis") or {}).get("short_work_single_segment_max_minutes"))) or 30.0
    whole_film_tolerance = max(2.0, min(10.0, project_duration * .005)) if project_duration is not None else 2.0
    analysis_mode = "whole_film_short_work" if project_duration is not None and project_duration <= short_limit * 60 + 2 and args.start <= whole_film_tolerance and args.end >= project_duration - whole_film_tolerance else "scene_segment"
    ffmpeg = str((probe.get("tooling") or {}).get("ffmpeg") or "ffmpeg") if isinstance(probe, dict) else "ffmpeg"
    if ffmpeg != "ffmpeg" and not Path(ffmpeg).is_file():
        ffmpeg = "ffmpeg"
    times = []
    for shot in selected:
        left = max(args.start, float(shot["start"]))
        right = min(args.end, float(shot["end"]))
        times.append((left + right) / 2)
    cursor = args.start
    while cursor < args.end:
        times.append(cursor)
        cursor += args.max_gap
    times.extend(args.timestamp)
    times.append(max(args.start, args.end - 0.05))
    times = sorted({round(t, 6) for t in times if args.start <= t < args.end})
    scheduled_times, safe_video_last = schedule_evidence_times(times, video_duration, video_fps)
    segment.mkdir(parents=True, exist_ok=True)
    evidence_dir = segment / "evidence"
    evidence_dir.mkdir(exist_ok=True)
    package_path = segment / "work-package.json"
    input_path = segment / "analysis-input.json"
    previous_package = load(package_path, {}) if package_path.exists() else {}
    previous_evidence = rows(previous_package or {}, "evidence")
    previous_by_requested = {}
    for item in previous_evidence:
        key = round(float(item.get("requested_timestamp", item.get("timestamp", -1))), 6)
        previous_by_requested[key] = item
    next_evidence_number = max(
        [int(str(item.get("id", "")).rsplit("-", 1)[-1]) for item in previous_evidence
         if str(item.get("id", "")).rsplit("-", 1)[-1].isdigit()] or [0]
    ) + 1
    if package_path.exists() and not args.force:
        raise SystemExit(f"Package exists; use --force to refresh: {package_path}")
    evidence = []
    timing_adjustments = []
    for index, scheduled in enumerate(scheduled_times, 1):
        timestamp = scheduled["timestamp"]
        scheduled_timestamp = timestamp
        requested_timestamp = scheduled["requested_timestamp"]
        previous = previous_by_requested.get(round(requested_timestamp, 6))
        if previous:
            evidence_id = str(previous["id"])
            evidence_number = int(evidence_id.rsplit("-", 1)[-1])
        else:
            evidence_id = f"{args.segment_id}-ev-{next_evidence_number:04d}"
            evidence_number = next_evidence_number
            next_evidence_number += 1
        name = f"frame-{evidence_number:04d}-{round(timestamp * 1000):010d}ms.jpg"
        target = evidence_dir / name
        legacy_target = root / str(previous.get("path")) if previous and previous.get("path") else evidence_dir / f"frame-{evidence_number:04d}-{round(requested_timestamp * 1000):010d}ms.jpg"
        if args.reuse_evidence and (not target.is_file() or target.stat().st_size == 0) and legacy_target.is_file() and legacy_target.stat().st_size > 0:
            target = legacy_target
        if previous and (not target.is_file() or target.stat().st_size == 0) and args.reuse_evidence:
            raise SystemExit(f"Previously indexed reusable evidence missing: {target}")
        if not target.is_file() or target.stat().st_size == 0:
            floor = min(args.start, timestamp)
            extracted_timestamp = extract_frame(ffmpeg, source, target, timestamp, floor=floor)
            if extracted_timestamp is None:
                raise SystemExit(f"Unable to extract evidence frame near {requested_timestamp:.6f}s")
            timestamp = extracted_timestamp
            actual_target = evidence_dir / f"frame-{evidence_number:04d}-{round(timestamp * 1000):010d}ms.jpg"
            if actual_target != target:
                target.replace(actual_target)
                target = actual_target
        shot = next((s for s in selected if float(s["start"]) <= timestamp < float(s["end"])), None)
        item = {"id": evidence_id, "timestamp": timestamp, "path": target.relative_to(root).as_posix(),
                "sha256": digest(target), "source_media_id": "source-media",
                "source_shot_id": shot.get("id") if shot else None}
        if timestamp != requested_timestamp:
            item["requested_timestamp"] = requested_timestamp
            timing_adjustments.append({"evidence_id": evidence_id, "requested_timestamp": requested_timestamp,
                                       "scheduled_timestamp": scheduled_timestamp,
                                       "actual_timestamp": timestamp,
                                       "reason": "ffmpeg_backtrack" if timestamp != scheduled_timestamp else "video_duration_clamp"})
        evidence.append(item)
    dialogue = rows(load(root / "timeline/dialogue-events.json", {}), "events")
    if dialogue:
        speech = [x for x in dialogue if overlaps(x, args.start - args.overlap, args.end + args.overlap)]
        dialogue_source = "verified_dialogue_events"
    else:
        transcript = rows(load(root / "timeline/transcript.json", {}), "segments")
        speech = []
        for index, item in enumerate(transcript, 1):
            if overlaps(item, args.start - args.overlap, args.end + args.overlap):
                value = dict(item); value.setdefault("id", f"raw-asr-{index:04d}")
                value.update({"source_kind": "raw_asr", "speech_role": "unverified_asr", "confidence": value.get("confidence")})
                speech.append(value)
        dialogue_source = "raw_asr_fallback"
    transcript_for_speech = rows(load(root / "timeline/transcript.json", {}), "segments")
    for index, item in enumerate(transcript_for_speech, 1):
        if not overlaps(item, args.start - args.overlap, args.end + args.overlap):
            continue
        start = number(item.get("start")); end = number(item.get("end"))
        covered = any(number(event.get("start")) is not None and number(event.get("end")) is not None
                      and number(event["start"]) <= start + .02 and number(event["end"]) >= end - .02
                      for event in speech)
        if not covered:
            value = dict(item); value["id"] = f"transcript-speech-{index:05d}"
            value.update({"source_kind": "transcript_speech", "speech_role": "speech_presence"})
            speech.append(value)
    if speech and dialogue_source == "verified_dialogue_events":
        dialogue_source = "verified_dialogue_plus_transcript_speech"
    presence_data = load(root / "timeline/speech-presence.json", {}) or {}
    presence_status = "verified_artifact" if is_fresh(root, presence_data) else "generated_fallback"
    if presence_status == "generated_fallback":
        presence_data = build_presence(root)
    presence_context = [event for event in rows(presence_data, "events")
                        if overlaps(event, args.start - args.overlap, args.end + args.overlap)]
    speaker_turns = [event for event in rows(load(root / "timeline/speaker-turns.json", {}) or {}, "events")
                     if overlaps(event, args.start - args.overlap, args.end + args.overlap)]
    candidate_data = load(root / "timeline/candidate-slots.json", {}) or {}
    presence_path = root / "timeline/speech-presence.json"
    presence_hash = digest(presence_path) if presence_status == "verified_artifact" else None
    candidates_current = presence_status == "verified_artifact" and candidate_data.get("speech_presence_sha256") == presence_hash
    candidate_slots = [slot for slot in rows(candidate_data, "slots") if overlaps(slot, args.start, args.end)] if candidates_current else []
    if not candidate_slots:
        candidate_slots = local_candidate_slots(
            args.start, args.end, presence_context,
            dialogue_status="verified_gap" if presence_status == "verified_artifact" else "candidate_gap_unverified",
            risk="low" if presence_status == "verified_artifact" else "medium")
    merged = load(root / "script/merged-draft.json", {}) or {}
    existing_cues = [cue for cue in rows(merged, "cues") if overlaps(cue, args.start - args.overlap, args.end + args.overlap)]
    subtitle_events = [event for event in rows(load(root / "timeline/subtitle-events.json", {}) or {}, "events")
                       if overlaps(event, args.start - args.overlap, args.end + args.overlap)]
    density = load(root / "qc/density-plan.json", {}) or {}
    scene_plans = [plan for plan in rows(density, "scenes") if str(plan.get("scene_id")) in {str(x.get("id")) for x in selected}]
    bible = {name: load(root / f"bible/{name}.json", [] if name != "story-state" else {}) for name in ("characters", "locations", "objects", "story-state")}
    package = {"schema_version": 2, "segment_id": args.segment_id, "start": args.start, "end": args.end, "overlap_before": args.overlap, "overlap_after": args.overlap, "source_media": str(source), "shots": selected,
               "analysis_mode": analysis_mode,
               "video_stream_duration": video_duration, "video_stream_fps": video_fps,
               "safe_video_last_timestamp": safe_video_last, "evidence_timing_adjustments": timing_adjustments,
               "dialogue_context": speech, "dialogue_source": dialogue_source, "transcript_context": speech,
               "speech_presence_context": presence_context, "speech_presence_status": presence_status,
               "speech_presence_source_hashes": presence_data.get("source_hashes", {}),
               "speaker_turn_context": speaker_turns,
               "subtitle_context": subtitle_events, "candidate_slots": candidate_slots,
               "existing_cues": existing_cues, "density_scene_plans": scene_plans,
               "bible_snapshot": bible, "preferences": project.get("preferences", {}), "evidence": evidence,
               "agent_instructions": [
                   "Inspect evidence and request denser extraction through prepare_segment.py when needed.",
                   "Edit analysis-input.json only; do not create scripts or canonical artifact files.",
                   "Describe visible evidence, not plot knowledge or dialogue restatement.",
                   "Before looking for slots, identify concrete changes in place, time, people, direction, objects and revealing visual details. Follow the reviewed required_visual_beats. In the spoken text make clear what changed; a nearby generic action cannot substitute. Merge repeated stages of the same action. When a tight slot loses the point, replace a lower-value cue or try an adjacent verified slot within reveal order before recording the loss.",
                   "Use frames for visible facts and timestamped dialogue, subtitles and signal records for sound claims. A speech-free slot does not establish silence or the absence of a salient effect. Label unavailable acoustic evidence unknown. Never report model listening or use a picture alone to assert a sound occurred.",
                   "Treat ASR intersections as warnings, not truth and not permission. Classify each overlap before keeping it.",
                   "Verified Chinese translation subtitles for foreign-language or dialect dialogue may be read verbatim over the full source line when no Chinese dub is present; mark cue_kind translated_subtitle_readout and cite both subtitle and dialogue event IDs.",
                   "Increasing density means filling uncovered, soundtrack-insufficient visual beats within the scene plan; it does not mean one cue per shot or per time interval.",
                   "Compare every proposed cue with existing_cues. Do not restate an accepted cue or split one visual beat into several cues.",
                   "Each cue requires visual_beat_id, reason, added_value, soundtrack_gap, atomic_facts, and a verified slot_ref when a candidate slot fits."
               ]}
    write(package_path, package)
    if not input_path.exists() or input_path.stat().st_size == 0:
        write(input_path, {"schema_version": 2, "segment_id": args.segment_id, "observations": [], "cues": [],
                           "density_assessment": {"scene_decisions": []},
                           "bible_proposals": {"characters": [], "locations": [], "objects": [], "story_state": {}}, "agent_notes": []})
    print(json.dumps({"segment": args.segment_id, "shots": len(selected), "evidence_frames": len(evidence),
                      "evidence_timing_adjustments": len(timing_adjustments),
                      "dialogue_events": len(speech), "speech_presence_events": len(presence_context),
                      "speaker_turns": len(speaker_turns),
                      "candidate_slots": len(candidate_slots),
                      "subtitle_events": len(subtitle_events), "existing_cues": len(existing_cues),
                      "analysis_input": str(input_path)}, ensure_ascii=False))

if __name__ == "__main__":
    main()
