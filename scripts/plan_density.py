#!/usr/bin/env python3
"""Create a scene-level density-plan scaffold for editorial review."""
import argparse
import json
import math
from pathlib import Path


def load(path, default=None):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else default


def rows(value, key):
    return value if isinstance(value, list) else value.get(key, []) if isinstance(value, dict) else []


def number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def intersection(a, b, c, d):
    return max(0.0, min(b, d) - max(a, c))


def profile(scene, dialogue_ratio):
    label = str(scene.get("label", ""))
    if any(word in label for word in ("片头", "片尾", "字幕", "演职员", "版权")):
        return "titles_and_credits"
    if dialogue_ratio >= 0.55:
        return "dialogue_driven"
    if any(word in label for word in ("追逐", "战斗", "救援", "逃", "动作", "变形", "启动")):
        return "visual_action"
    if any(word in label for word in ("抵达", "出发", "转场", "上空", "城市", "基地")):
        return "establishing_or_transition"
    return "mixed_narrative"


def limits(kind, duration, density):
    detail = {"concise": 0.75, "medium_detailed": 1.0, "detailed": 1.25}.get(density, 1.0)
    if kind == "dialogue_driven":
        return 0, max(1, math.ceil(duration / 45 * detail)), 0.0, min(0.16 * detail, 0.25)
    if kind == "visual_action":
        return 0, max(2, math.ceil(duration / 13 * detail)), 0.04, min(0.30 * detail, 0.42)
    if kind == "titles_and_credits":
        return 0, max(1, math.ceil(duration / 10 * detail)), 0.0, min(0.55 * detail, 0.75)
    if kind == "establishing_or_transition":
        return 0, max(1, math.ceil(duration / 24 * detail)), 0.0, min(0.22 * detail, 0.32)
    return 0, max(1, math.ceil(duration / 28 * detail)), 0.0, min(0.20 * detail, 0.30)


def main():
    parser = argparse.ArgumentParser(description="Create a scene density-plan scaffold.")
    parser.add_argument("project_dir")
    parser.add_argument("--output")
    args = parser.parse_args()
    root = Path(args.project_dir).resolve()
    project = load(root / "project.json", {}) or {}
    scenes = rows(load(root / "timeline/scenes.json", {}) or {}, "scenes")
    dialogue = rows(load(root / "timeline/dialogue-events.json", {}) or {}, "events")
    density = (project.get("preferences") or {}).get("description_density", "medium_detailed")
    plans = []
    for scene in scenes:
        start = number(scene.get("start")); end = number(scene.get("end"))
        if start is None or end is None or end <= start:
            continue
        duration = end - start
        spoken = sum(intersection(start, end, number(event.get("start")) or 0, number(event.get("end")) or 0)
                     for event in dialogue)
        dialogue_ratio = min(1.0, spoken / duration)
        kind = profile(scene, dialogue_ratio)
        cue_min, cue_max, ratio_min, ratio_max = limits(kind, duration, density)
        plans.append({"scene_id": str(scene.get("id")), "start": start, "end": end, "label": scene.get("label"),
                      "profile": kind, "dialogue_ratio": round(dialogue_ratio, 3),
                      "target_cues": {"min": cue_min, "max": cue_max},
                      "target_spoken_ratio": {"min": ratio_min, "max": round(ratio_max, 3)},
                      "max_unexplained_gap_seconds": min(90.0, max(25.0, duration * 0.65)),
                      "required_visual_beats": [], "covered_by_existing_cue_ids": [],
                      "ordinary_story_value_review": {"status": "needs_review",
                          "reason": "", "observation_ids": [], "evidence_ids": [],
                          "soundtrack_conveys": [], "remaining_visible_information": "",
                          "remaining_visual_value": "needs_review"},
                      "rationale": "Before drafting a cue_required scene, populate required_visual_beats with concrete changes and stable IDs. For a critical name or direction, spoken_alternatives can list equivalent phrases to check in actual cue text.",
                      "status": "needs_editor_review"})
    result = {"schema_version": 1, "description_density": density,
              "instructions": "Review each scene before drafting. Add required visual beats and complete ordinary_story_value_review as cue_required, soundtrack_sufficient, no_distinct_visual_value, or not_applicable. soundtrack_sufficient must cite sound_sufficient no-cue observations, list what the soundtrack conveys, state what visible information remains, and classify its remaining visual value; then change status to reviewed.",
              "scenes": plans}
    target = Path(args.output).resolve() if args.output else root / "qc/density-plan.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(target), "scenes": len(plans)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
