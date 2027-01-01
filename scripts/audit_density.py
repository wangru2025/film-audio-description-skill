#!/usr/bin/env python3
"""Audit scene-level narration density, duplicate beats, and incremental value."""
import argparse
import difflib
import json
import re
import sys
from pathlib import Path


DEFAULT_REASON = "补充声轨未明确传达的可见信息"


def load(path, default=None):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else default


def rows(value, key):
    return value if isinstance(value, list) else value.get(key, []) if isinstance(value, dict) else []


def number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def norm(value):
    return "".join(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", str(value))).lower()


def similarity(left, right):
    left = norm(left); right = norm(right)
    return difflib.SequenceMatcher(None, left, right).ratio() if left and right else 0.0

def fact_coverage(claim, evidence):
    claim = norm(claim); evidence = norm(evidence)
    if not claim or not evidence: return 0.0
    if claim in evidence: return 1.0
    units = {claim[index:index + 2] for index in range(max(1, len(claim) - 1))}
    return sum(unit in evidence for unit in units) / max(1, len(units))


def interval(cue):
    start = number(cue.get("start"))
    duration = number(cue.get("measured_duration", cue.get("duration", cue.get("review_duration"))))
    return (start, start + duration) if start is not None and duration is not None else (None, None)


def union_seconds(intervals, start, end):
    clipped = sorted((max(start, left), min(end, right)) for left, right in intervals
                     if left is not None and right is not None and right > start and left < end)
    merged = []
    for left, right in clipped:
        if not merged or left > merged[-1][1]:
            merged.append([left, right])
        else:
            merged[-1][1] = max(merged[-1][1], right)
    return sum(right - left for left, right in merged)

def uncovered_gaps(intervals, start, end):
    clipped = sorted((max(start, left), min(end, right)) for left, right in intervals
                     if left is not None and right is not None and right > start and left < end)
    merged = []
    for left, right in clipped:
        if not merged or left > merged[-1][1]:
            merged.append([left, right])
        else:
            merged[-1][1] = max(merged[-1][1], right)
    gaps = []
    cursor = start
    for left, right in merged:
        if left > cursor:
            gaps.append((cursor, left))
        cursor = max(cursor, right)
    if cursor < end:
        gaps.append((cursor, end))
    return gaps

def rolling_distribution(cues, duration, window=90.0, step=30.0):
    values = []
    cursor = 0.0
    cue_intervals = [interval(cue) for cue in cues if cue.get("cue_kind") != "translated_subtitle_readout"]
    while cursor < duration:
        end = min(duration, cursor + window)
        spoken = union_seconds(cue_intervals, cursor, end)
        values.append({"start": round(cursor, 3), "end": round(end, 3),
                       "spoken_seconds": round(spoken, 3),
                       "spoken_ratio": round(spoken / max(.001, end - cursor), 3)})
        cursor += step
    return values


def audit_density(root, cues=None, require_reviewed_plan=False):
    root = Path(root)
    scenes = rows(load(root / "timeline/scenes.json", {}) or {}, "scenes")
    plan_path = root / "qc/density-plan.json"
    plan_data = load(plan_path, None)
    if cues is None:
        cues = rows(load(root / "script/merged-draft.json", {}) or {}, "cues")
    issues = []
    if not isinstance(plan_data, dict):
        return {"schema_version": 1, "passed": not require_reviewed_plan,
                "issues": ([{"severity": "error", "type": "missing_density_plan"}] if require_reviewed_plan else []),
                "scene_stats": []}
    plans = {str(item.get("scene_id")): item for item in rows(plan_data, "scenes")}
    observations = {}
    for path in sorted((root / "segments").glob("segment-*/observations.json")):
        for item in rows(load(path, {}) or {}, "observations"):
            observations[str(item.get("id"))] = item
    visual_ids = {str(item.get("id")) for item in rows(load(root / "timeline/visual-evidence.json", {}) or {}, "frames")}
    scene_stats = []
    for scene in scenes:
        scene_id = str(scene.get("id")); start = number(scene.get("start")); end = number(scene.get("end"))
        if start is None or end is None or end <= start:
            continue
        plan = plans.get(scene_id)
        if not plan:
            issues.append({"severity": "error", "type": "density_plan_missing_scene", "scene_id": scene_id})
            continue
        if require_reviewed_plan and plan.get("status") != "reviewed":
            issues.append({"severity": "error", "type": "density_plan_not_reviewed", "scene_id": scene_id})
        ordinary_review = plan.get("ordinary_story_value_review") or {}
        ordinary_status = ordinary_review.get("status")
        ordinary_scene = plan.get("profile") not in ("visual_action", "titles_and_credits")
        legal_status = ("cue_required", "soundtrack_sufficient", "no_distinct_visual_value") if ordinary_scene else ("not_applicable", "cue_required", "soundtrack_sufficient", "no_distinct_visual_value")
        if require_reviewed_plan and (ordinary_status not in legal_status or not ordinary_review.get("reason") or
                                     not (ordinary_review.get("observation_ids") or ordinary_review.get("evidence_ids"))):
            issues.append({"severity": "error", "type": "ordinary_story_value_review_incomplete",
                           "scene_id": scene_id})
        review_observation_ids = [str(value) for value in ordinary_review.get("observation_ids", [])]
        review_evidence_ids = [str(value) for value in ordinary_review.get("evidence_ids", [])]
        missing_observations = [value for value in review_observation_ids if value not in observations]
        missing_evidence = [value for value in review_evidence_ids if value not in visual_ids]
        if require_reviewed_plan and (missing_observations or missing_evidence):
            issues.append({"severity": "error", "type": "ordinary_story_value_evidence_unresolved",
                           "scene_id": scene_id, "missing_observation_ids": missing_observations,
                           "missing_evidence_ids": missing_evidence})
        if require_reviewed_plan and ordinary_status == "soundtrack_sufficient":
            cited = [observations[value] for value in review_observation_ids if value in observations]
            invalid = [str(item.get("id")) for item in cited
                       if item.get("sound_sufficient") is not True or not item.get("sound_conveys")]
            out_of_scene = [str(item.get("id")) for item in cited
                            if number(item.get("start")) is None or number(item.get("end")) is None or
                            number(item.get("end")) <= start or number(item.get("start")) >= end]
            cited_evidence = {str(value) for item in cited for value in item.get("evidence_ids", [])}
            unrelated_evidence = [value for value in review_evidence_ids if value not in cited_evidence]
            soundtrack_conveys = ordinary_review.get("soundtrack_conveys")
            remaining = ordinary_review.get("remaining_visible_information")
            remaining_value = ordinary_review.get("remaining_visual_value")
            observed_sound = [norm(item.get("sound_conveys")) for item in cited if item.get("sound_conveys")]
            unrelated_sound_claims = []
            if isinstance(soundtrack_conveys, list):
                for claim in soundtrack_conveys:
                    claim_norm = norm(claim)
                    if claim_norm and not any(claim_norm in value or value in claim_norm or
                                              fact_coverage(claim_norm, value) >= .7 or similarity(claim_norm, value) >= .62
                                              for value in observed_sound):
                        unrelated_sound_claims.append(str(claim))
            generic_remaining = norm(remaining) in {"无重要信息", "无需口述", "没有视觉信息",
                                                    "无额外信息", "声轨充分", "无"}
            if (not cited or invalid or out_of_scene or unrelated_evidence or
                    not isinstance(soundtrack_conveys, list) or not soundtrack_conveys or
                    any(not str(value).strip() for value in soundtrack_conveys) or unrelated_sound_claims or
                    not str(remaining or "").strip() or generic_remaining or
                    remaining_value not in ("no_accessibility_value", "cue_required")):
                issues.append({"severity": "error", "type": "soundtrack_sufficient_claim_unproven",
                               "scene_id": scene_id, "invalid_observation_ids": invalid,
                               "out_of_scene_observation_ids": out_of_scene,
                               "unrelated_evidence_ids": unrelated_evidence,
                               "unrelated_soundtrack_claims": unrelated_sound_claims})
            elif remaining_value == "cue_required":
                issues.append({"severity": "error", "type": "soundtrack_sufficient_contradicts_remaining_visual_value",
                               "scene_id": scene_id})
        if require_reviewed_plan and ordinary_status == "no_distinct_visual_value":
            if (not str(ordinary_review.get("remaining_visible_information") or "").strip() or
                    ordinary_review.get("remaining_visual_value") != "no_accessibility_value"):
                issues.append({"severity": "error", "type": "no_distinct_visual_value_claim_unproven",
                               "scene_id": scene_id})
        target_cues = plan.get("target_cues") or {}; target_ratio = plan.get("target_spoken_ratio") or {}
        cue_min = number(target_cues.get("min")); cue_max = number(target_cues.get("max"))
        ratio_min = number(target_ratio.get("min")); ratio_max = number(target_ratio.get("max"))
        if None in (cue_min, cue_max, ratio_min, ratio_max) or cue_min < 0 or cue_max < cue_min or ratio_min < 0 or ratio_max < ratio_min:
            issues.append({"severity": "error", "type": "invalid_density_targets", "scene_id": scene_id})
            continue
        all_scene_cues = [cue for cue in cues if interval(cue)[0] is not None and interval(cue)[0] < end and interval(cue)[1] > start]
        scene_cues = [cue for cue in all_scene_cues if cue.get("cue_kind") != "translated_subtitle_readout"]
        translation_cues = [cue for cue in all_scene_cues if cue.get("cue_kind") == "translated_subtitle_readout"]
        spoken = union_seconds([interval(cue) for cue in scene_cues], start, end)
        gaps = uncovered_gaps([interval(cue) for cue in scene_cues], start, end)
        max_gap = max((right - left for left, right in gaps), default=0.0)
        allowed_gap = number(plan.get("max_unexplained_gap_seconds"))
        if allowed_gap is None or allowed_gap <= 0:
            issues.append({"severity": "error", "type": "density_plan_missing_max_gap", "scene_id": scene_id})
        elif max_gap > allowed_gap + 0.01 and not plan.get("gap_justification"):
            issues.append({"severity": "error", "type": "unexplained_narration_gap", "scene_id": scene_id,
                           "gap_start": round(max(gaps, key=lambda item: item[1] - item[0])[0], 3),
                           "gap_end": round(max(gaps, key=lambda item: item[1] - item[0])[1], 3),
                           "gap_seconds": round(max_gap, 3), "maximum": allowed_gap})
        ratio = spoken / (end - start)
        if len(scene_cues) > cue_max and not plan.get("density_override_reason"):
            issues.append({"severity": "error", "type": "scene_cue_budget_exceeded", "scene_id": scene_id,
                           "actual": len(scene_cues), "maximum": cue_max})
        if ratio > ratio_max + 0.01 and not plan.get("density_override_reason"):
            issues.append({"severity": "error", "type": "scene_spoken_ratio_exceeded", "scene_id": scene_id,
                           "actual": round(ratio, 3), "maximum": ratio_max})
        if len(scene_cues) < cue_min or ratio + 0.01 < ratio_min:
            issues.append({"severity": "warning", "type": "scene_below_density_target", "scene_id": scene_id,
                           "cue_count": len(scene_cues), "spoken_ratio": round(ratio, 3)})
        if require_reviewed_plan and ordinary_status == "cue_required" and not scene_cues:
            issues.append({"severity": "error", "type": "ordinary_story_required_cue_missing",
                           "scene_id": scene_id})
        beats = {str(cue.get("visual_beat_id")) for cue in scene_cues if cue.get("visual_beat_id")}
        required_beats = plan.get("required_visual_beats") or []
        if require_reviewed_plan and ordinary_status == "cue_required" and not required_beats:
            issues.append({"severity": "error", "type": "required_visual_beats_missing", "scene_id": scene_id})
        for beat in required_beats:
            beat_id = str(beat.get("id") if isinstance(beat, dict) else beat)
            if beat_id not in beats and not (isinstance(beat, dict) and beat.get("omission_reason")):
                issues.append({"severity": "error", "type": "required_visual_beat_uncovered", "scene_id": scene_id, "visual_beat_id": beat_id})
            if isinstance(beat, dict) and beat_id in beats and "spoken_alternatives" in beat:
                alternatives = beat["spoken_alternatives"]
                texts = [norm(cue.get("text", "")) for cue in scene_cues if str(cue.get("visual_beat_id")) == beat_id]
                if not isinstance(alternatives, list) or not any(
                        isinstance(form, str) and norm(form) and any(norm(form) in text for text in texts)
                        for form in alternatives):
                    issues.append({"severity": "error", "type": "required_visual_beat_missing_from_text",
                                   "scene_id": scene_id, "visual_beat_id": beat_id})
        scene_stats.append({"scene_id": scene_id, "profile": plan.get("profile"), "cue_count": len(scene_cues),
                            "translation_readout_count": len(translation_cues),
                            "spoken_seconds": round(spoken, 3), "spoken_ratio": round(ratio, 3),
                            "maximum_uncovered_gap_seconds": round(max_gap, 3),
                            "target_cues": target_cues, "target_spoken_ratio": target_ratio})
    beat_map = {}; observation_map = {}
    for cue in cues:
        cue_id = str(cue.get("id"))
        for field in ("visual_beat_id", "reason", "added_value", "soundtrack_gap"):
            if cue.get(field) in (None, "", []):
                issues.append({"severity": "error", "type": "cue_missing_density_field", "cue": cue_id, "field": field})
        if cue.get("reason") == DEFAULT_REASON:
            issues.append({"severity": "error", "type": "generic_cue_reason", "cue": cue_id})
        beat = str(cue.get("visual_beat_id")) if cue.get("visual_beat_id") else None
        if beat:
            if beat in beat_map:
                issues.append({"severity": "error", "type": "duplicate_visual_beat", "visual_beat_id": beat,
                               "cues": [beat_map[beat], cue_id]})
            else:
                beat_map[beat] = cue_id
        for observation_id in cue.get("observation_ids", []):
            observation_map.setdefault(str(observation_id), []).append(cue)
    for observation_id, linked in observation_map.items():
        if len(linked) > 1:
            beats = {str(cue.get("visual_beat_id")) for cue in linked}
            severity = "error" if len(beats) < len(linked) else "warning"
            issues.append({"severity": severity, "type": "observation_reused_by_multiple_cues",
                           "observation_id": observation_id, "cues": [cue.get("id") for cue in linked]})
    ordered = sorted(cues, key=lambda cue: number(cue.get("start")) or 0)
    for left, right in zip(ordered, ordered[1:]):
        if (number(right.get("start")) or 0) - (number(left.get("start")) or 0) <= 45:
            score = similarity(left.get("text"), right.get("text"))
            if score >= 0.76:
                issues.append({"severity": "warning", "type": "adjacent_cue_semantic_repetition",
                               "cues": [left.get("id"), right.get("id")], "score": round(score, 3)})
    duration = max((number(scene.get("end")) or 0 for scene in scenes), default=0)
    rolling = rolling_distribution(cues, duration) if duration > 0 else []
    ratios = sorted(value["spoken_ratio"] for value in rolling)
    median = ratios[len(ratios) // 2] if ratios else 0
    for value in rolling:
        if value["spoken_ratio"] > max(.35, median * 2.5 + .02):
            issues.append({"severity": "warning", "type": "rolling_density_cluster", **value,
                           "median_spoken_ratio": median})
    thirds = []
    if duration > 0:
        visual_cues = [cue for cue in cues if cue.get("cue_kind") != "translated_subtitle_readout"]
        for index in range(3):
            start = duration * index / 3; end = duration * (index + 1) / 3
            spoken = union_seconds([interval(cue) for cue in visual_cues], start, end)
            thirds.append({"third": index + 1, "start": round(start, 3), "end": round(end, 3),
                           "spoken_seconds": round(spoken, 3), "spoken_ratio": round(spoken / (end - start), 3)})
        nonzero = [value["spoken_ratio"] for value in thirds if value["spoken_ratio"] > .005]
        if len(cues) >= 12 and len(nonzero) >= 2 and max(nonzero) > min(nonzero) * 3.0:
            ordinary_unresolved = []
            for scene in scenes:
                scene_id = str(scene.get("id")); plan = plans.get(scene_id) or {}
                if plan.get("profile") in ("visual_action", "titles_and_credits"): continue
                review = plan.get("ordinary_story_value_review") or {}
                if review.get("status") not in ("cue_required", "soundtrack_sufficient", "no_distinct_visual_value"):
                    ordinary_unresolved.append(scene_id)
            severity = "error" if require_reviewed_plan and ordinary_unresolved else "warning"
            issues.append({"severity": severity, "type": "film_third_density_imbalance", "thirds": thirds})
    errors = [item for item in issues if item["severity"] == "error"]
    return {"schema_version": 1, "passed": not errors, "issues": issues, "scene_stats": scene_stats,
            "rolling_90_second_stats": rolling, "film_thirds": thirds}


def main():
    parser = argparse.ArgumentParser(description="Audit narration density against the scene plan.")
    parser.add_argument("project_dir")
    parser.add_argument("--cues")
    parser.add_argument("--require-reviewed-plan", action="store_true")
    parser.add_argument("--report")
    args = parser.parse_args()
    root = Path(args.project_dir).resolve()
    cues = rows(load(Path(args.cues), {}) or {}, "cues") if args.cues else None
    report = audit_density(root, cues, args.require_reviewed_plan)
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.report:
        target = Path(args.report); target.parent.mkdir(parents=True, exist_ok=True); target.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    sys.exit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
