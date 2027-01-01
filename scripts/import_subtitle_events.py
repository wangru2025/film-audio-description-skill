#!/usr/bin/env python3
"""Import a reviewed SRT as structured subtitle events linked to source dialogue."""
import argparse
import json
import re
from pathlib import Path


def seconds(value):
    match = re.fullmatch(r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})", value.strip())
    if not match:
        raise ValueError(value)
    return int(match[1]) * 3600 + int(match[2]) * 60 + int(match[3]) + int(match[4]) / 1000


def parse_srt(path):
    text = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    events = []
    for block in re.split(r"\n{2,}", text.strip()):
        lines = block.splitlines()
        if len(lines) < 3 or " --> " not in lines[1]:
            continue
        left, right = lines[1].split(" --> ", 1)
        events.append({"start": seconds(left), "end": seconds(right), "text": "\n".join(lines[2:]).strip()})
    return events


def load(path, default=None):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else default


def rows(value, key):
    return value if isinstance(value, list) else value.get(key, []) if isinstance(value, dict) else []


def intersect(a, b, c, d):
    return max(0.0, min(b, d) - max(a, c))


def main():
    parser = argparse.ArgumentParser(description="Import Chinese dialogue-translation subtitles into the project timeline.")
    parser.add_argument("project_dir")
    parser.add_argument("srt")
    parser.add_argument("--source-language", required=True)
    parser.add_argument("--source-kind", choices=("foreign", "dialect", "regional_dialect", "not_target_comprehensible"), default="foreign")
    parser.add_argument("--target-language", default="zh-CN")
    parser.add_argument("--kind", choices=("dialogue_translation", "simultaneous_translation", "translated_dialogue"), default="dialogue_translation")
    parser.add_argument("--verified", action="store_true", help="Set only after sampled timing/text/translation checks are complete.")
    parser.add_argument("--no-chinese-dub", action="store_true", help="Confirm that no usable Chinese dub/voice translation already conveys these lines.")
    parser.add_argument("--output")
    args = parser.parse_args()
    root = Path(args.project_dir).resolve(); srt = Path(args.srt).resolve()
    dialogue = rows(load(root / "timeline/dialogue-events.json", {}) or {}, "events")
    events = []
    for index, item in enumerate(parse_srt(srt), 1):
        source_ids = [str(event.get("id")) for event in dialogue
                      if intersect(item["start"], item["end"], float(event["start"]), float(event["end"])) > 0]
        events.append({"id": f"subtitle-{index:05d}", "start": item["start"], "end": item["end"],
                       "text": item["text"], "language": args.target_language, "source_language": args.source_language,
                       "kind": args.kind, "source_dialogue_event_ids": source_ids,
                       "verified": args.verified, "provenance": {"path": str(srt), "type": "user_or_embedded_srt"},
                       "verification": {"status": "verified" if args.verified else "pending",
                                        "required_checks": ["timing", "text", "translation_meaning", "source_dialogue_link"]}})
    result = {"schema_version": 1, "events": events}
    target = Path(args.output).resolve() if args.output else root / "timeline/subtitle-events.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    linked_ids = {value for event in events for value in event["source_dialogue_event_ids"]}
    if linked_ids:
        dialogue_path = root / "timeline/dialogue-events.json"
        dialogue_data = load(dialogue_path, {}) or {}; dialogue_rows = rows(dialogue_data, "events")
        for event in dialogue_rows:
            if str(event.get("id")) in linked_ids:
                event.update({"language": args.source_language, "language_kind": args.source_kind,
                              "translation_required": True, "chinese_dub_present": not args.no_chinese_dub})
        schema_version = dialogue_data.get("schema_version", 1) if isinstance(dialogue_data, dict) else 1
        dialogue_path.write_text(json.dumps({"schema_version": schema_version, "events": dialogue_rows}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(target), "events": len(events), "verified": args.verified,
                      "no_chinese_dub": args.no_chinese_dub, "linked_dialogue_events": len(linked_ids)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
