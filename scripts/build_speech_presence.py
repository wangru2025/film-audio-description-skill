#!/usr/bin/env python3
"""Build a conservative union timeline of every available speech indication."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


SOURCE_FILES = {
    "dialogue": "timeline/dialogue-events.json",
    "transcript": "timeline/transcript.json",
    "vad": "timeline/vad-events.json",
    "speaker_turns": "timeline/speaker-turns.json",
    "subtitles": "timeline/subtitle-events.json",
}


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


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_hashes(root):
    return {name: digest(root / relative) for name, relative in SOURCE_FILES.items()
            if (root / relative).is_file()}


def source_events(root):
    events = []
    dialogue = rows(load(root / SOURCE_FILES["dialogue"], {}) or {}, "events")
    for index, item in enumerate(dialogue, 1):
        value = dict(item)
        value.update({"presence_source": "dialogue", "source_event_id": str(item.get("id", f"dialogue-{index:05d}"))})
        events.append(value)
    transcript = rows(load(root / SOURCE_FILES["transcript"], {}) or {}, "segments")
    for index, item in enumerate(transcript, 1):
        value = dict(item)
        value.update({"presence_source": "transcript", "source_event_id": str(item.get("id", f"transcript-{index:05d}")),
                      "source_kind": "transcript_speech", "speech_role": "speech_presence"})
        events.append(value)
    vad = rows(load(root / SOURCE_FILES["vad"], {}) or {}, "events")
    for index, item in enumerate(vad, 1):
        if item.get("speech") is False or item.get("kind") in ("non_speech", "silence"):
            continue
        value = dict(item)
        value.update({"presence_source": "vad", "source_event_id": str(item.get("id", f"vad-{index:05d}")),
                      "source_kind": "vad_speech", "speech_role": "speech_presence"})
        events.append(value)
    turns = rows(load(root / SOURCE_FILES["speaker_turns"], {}) or {}, "events")
    for index, item in enumerate(turns, 1):
        value = dict(item)
        value.update({"presence_source": "speaker_turns", "source_event_id": str(item.get("id", f"turn-{index:05d}")),
                      "source_kind": "speaker_turn", "speech_role": "speech_presence"})
        events.append(value)
    subtitles = rows(load(root / SOURCE_FILES["subtitles"], {}) or {}, "events")
    for index, item in enumerate(subtitles, 1):
        if item.get("kind") not in ("dialogue", "dialogue_translation", "simultaneous_translation", "translated_dialogue"):
            continue
        value = dict(item)
        value.update({"presence_source": "subtitles", "source_event_id": str(item.get("id", f"subtitle-{index:05d}")),
                      "source_kind": "subtitle_speech", "speech_role": "speech_presence"})
        events.append(value)
    return events


def merge_presence(events, tolerance=0.03):
    normalized = []
    for item in events:
        start = number(item.get("start")); end = number(item.get("end"))
        if start is None or end is None or end <= start:
            continue
        normalized.append((start, end, item))
    normalized.sort(key=lambda value: (value[0], value[1]))
    merged = []
    for start, end, item in normalized:
        if not merged or start > merged[-1]["end"] + tolerance:
            merged.append({"start": start, "end": end, "items": [item]})
        else:
            merged[-1]["end"] = max(merged[-1]["end"], end)
            merged[-1]["items"].append(item)
    output = []
    for index, value in enumerate(merged, 1):
        items = value["items"]
        source_ids = [str(item.get("source_event_id")) for item in items]
        source_kinds = sorted({str(item.get("presence_source")) for item in items})
        protected_ids = [str(item.get("source_event_id")) for item in items if item.get("protected") is True]
        output.append({"id": f"speech-{index:05d}", "start": round(value["start"], 6),
                       "end": round(value["end"], 6), "source_ids": source_ids,
                       "source_kinds": source_kinds, "protected": bool(protected_ids),
                       "protected_source_ids": protected_ids,
                       "classification": "confirmed_protected_dialogue" if protected_ids else "unresolved",
                       "status": "occupied_until_verified", "texts": [str(item.get("text")) for item in items if item.get("text")]})
    return output


def build(root):
    root = Path(root)
    hashes = source_hashes(root)
    events = merge_presence(source_events(root))
    return {"schema_version": 1, "generated_at": datetime.now(timezone.utc).isoformat(),
            "source_hashes": hashes, "policy": "union_of_available_speech_sources",
            "events": events, "source_kinds_present": sorted(hashes)}


def is_fresh(root, data):
    return isinstance(data, dict) and data.get("source_hashes") == source_hashes(Path(root)) and bool(rows(data, "events"))


def main():
    parser = argparse.ArgumentParser(description="Build conservative speech-presence union timeline.")
    parser.add_argument("project_dir")
    parser.add_argument("--output")
    args = parser.parse_args()
    root = Path(args.project_dir).resolve()
    result = build(root)
    if not result["events"]:
        raise SystemExit("No speech sources found; provide transcript, dialogue events, VAD, or dialogue subtitles")
    target = Path(args.output).resolve() if args.output else root / "timeline/speech-presence.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(target), "events": len(result["events"]),
                      "sources": result["source_kinds_present"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
