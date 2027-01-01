#!/usr/bin/env python3
"""Build dialogue-aware candidate narration slots for a project timeline."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_speech_presence import build as build_presence, is_fresh
from audit_narration_overlap import marked_sound_events


def load(path, default=None):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else default


def rows(value, key):
    if isinstance(value, list):
        return value
    if isinstance(value, dict) and isinstance(value.get(key), list):
        return value[key]
    return []


def number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def merge(intervals):
    merged = []
    for start, end, event_ids in sorted(intervals):
        if end <= start:
            continue
        if not merged or start > merged[-1][1]:
            merged.append([start, end, set(event_ids)])
        else:
            merged[-1][1] = max(merged[-1][1], end)
            merged[-1][2].update(event_ids)
    return merged


def build_slots(start, end, events, guard_before=0.2, guard_after=0.25, minimum=0.8):
    blocked = []
    for event in events:
        left = number(event.get("start")); right = number(event.get("end"))
        if left is None or right is None or right <= start or left >= end:
            continue
        role = event.get("speech_role") or event.get("source_kind") or "main_dialogue"
        if role in ("likely_asr_error", "non_speech"):
            continue
        blocked.append((max(start, left - guard_before), min(end, right + guard_after), [str(event.get("id"))]))
    blocked = merge(blocked)
    slots = []
    cursor = start
    for left, right, event_ids in blocked:
        if left - cursor >= minimum:
            slots.append((cursor, left, []))
        cursor = max(cursor, right)
    if end - cursor >= minimum:
        slots.append((cursor, end, []))
    return slots, blocked


def main():
    parser = argparse.ArgumentParser(description="Build dialogue-free candidate narration slots.")
    parser.add_argument("project_dir")
    parser.add_argument("--guard-before", type=float, default=0.2)
    parser.add_argument("--guard-after", type=float, default=0.25)
    parser.add_argument("--minimum-seconds", type=float, default=0.8)
    parser.add_argument("--output")
    args = parser.parse_args()
    root = Path(args.project_dir).resolve()
    project = load(root / "project.json", {}) or {}
    scenes = rows(load(root / "timeline/scenes.json", {}) or {}, "scenes")
    presence_path = root / "timeline/speech-presence.json"
    presence_data = load(presence_path, {}) or {}
    presence_status = "verified_artifact" if is_fresh(root, presence_data) else "generated_fallback"
    if presence_status == "generated_fallback":
        presence_data = build_presence(root)
    dialogue = rows(presence_data, "events")
    duration = number(project.get("media_duration")) or number(project.get("duration"))
    if duration is None and scenes:
        duration = max(number(scene.get("end")) or 0 for scene in scenes)
    if duration is None:
        raise SystemExit("Project duration is required")
    subtitles = rows(load(root / "timeline/subtitle-events.json", {}) or {}, "events")
    protected_sounds = marked_sound_events(subtitles)
    occupied = dialogue + [dict(event, speech_role="protected_sound") for event in protected_sounds]
    slots, blocked = build_slots(0.0, duration, occupied, args.guard_before, args.guard_after, args.minimum_seconds)
    output = []
    gap_status = "verified_gap" if presence_status == "verified_artifact" else "candidate_gap_unverified"
    gap_risk = "low" if presence_status == "verified_artifact" else "medium"
    for index, (start, end, _) in enumerate(slots, 1):
        scene_ids = [str(scene.get("id")) for scene in scenes
                     if number(scene.get("start")) is not None and number(scene.get("end")) is not None
                     and number(scene["start"]) < end and number(scene["end"]) > start]
        output.append({"id": f"slot-{index:04d}", "start": round(start, 3), "end": round(end, 3),
                       "capacity_seconds": round(end - start, 3), "scene_ids": scene_ids,
                       "dialogue_status": gap_status, "risk": gap_risk})
    presence_hash = hashlib.sha256(presence_path.read_bytes()).hexdigest() if presence_status == "verified_artifact" else None
    result = {"schema_version": 1, "guard_before": args.guard_before, "guard_after": args.guard_after,
              "minimum_seconds": args.minimum_seconds, "slots": output,
              "speech_presence_status": presence_status, "speech_presence_sha256": presence_hash,
              "speech_presence_source_hashes": presence_data.get("source_hashes", {}),
              "blocked_intervals": [{"start": round(x[0], 3), "end": round(x[1], 3),
                                     "speech_event_ids": sorted(x[2])} for x in blocked]}
    target = Path(args.output).resolve() if args.output else root / "timeline/candidate-slots.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(target), "slots": len(output), "blocked": len(blocked)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
