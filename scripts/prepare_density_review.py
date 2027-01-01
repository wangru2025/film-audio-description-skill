#!/usr/bin/env python3
"""Prepare an immutable, read-only package for an independent density reviewer."""
import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from audit_density import audit_density


ARTIFACTS = {
    "merged_draft": "script/merged-draft.json",
    "density_plan": "qc/density-plan.json",
    "scenes": "timeline/scenes.json",
    "speech_presence": "timeline/speech-presence.json",
    "visual_evidence": "timeline/visual-evidence.json",
}


def load(path, default=None):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else default


def rows(value, key):
    return value if isinstance(value, list) else value.get(key, []) if isinstance(value, dict) else []


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def spoken_timeline(root, cues, hashes, paths):
    lines = [{"kind": "narration", "start": cue["start"], "id": cue.get("id"), "text": cue["text"]}
             for cue in cues if cue.get("start") is not None and cue.get("text")]
    # Prefer the curated dialogue timeline. Fall back when it contains only timing.
    for name, relative, key in (("dialogue", "timeline/dialogue-events.json", "events"),
                                ("transcript", "timeline/transcript.json", "segments"),
                                ("subtitles", "timeline/subtitle-events.json", "events")):
        path = root / relative
        if not path.is_file():
            continue
        source = rows(load(path, {}), key)
        if name == "subtitles":
            source = [item for item in source if item.get("kind") in (
                "dialogue", "dialogue_translation", "simultaneous_translation", "translated_dialogue")]
        timed_text = [{"kind": name, "start": item["start"], "id": item.get("id"), "text": item["text"]}
                      for item in source if item.get("text") and item.get("start") is not None]
        if timed_text:
            hashes[name] = digest(path)
            paths[name] = relative
            lines.extend(timed_text)
            break
    return sorted(lines, key=lambda item: float(item["start"]))


def main():
    parser = argparse.ArgumentParser(description="Prepare an independent density editorial-review package.")
    parser.add_argument("project_dir")
    parser.add_argument("--producer-id", required=True)
    parser.add_argument("--output")
    args = parser.parse_args()
    root = Path(args.project_dir).resolve()
    hashes = {}; paths = {}
    for name, relative in ARTIFACTS.items():
        target = root / relative
        if name in ("speech_presence",) and not target.is_file():
            continue
        if not target.is_file():
            raise SystemExit(f"Required review artifact missing: {relative}")
        hashes[name] = digest(target); paths[name] = relative
    observations = []
    for path in sorted((root / "segments").glob("segment-*/observations.json")):
        data = load(path, {}) or {}
        observations.extend(rows(data, "observations"))
        hashes[f"observations:{path.parent.name}"] = digest(path)
        paths[f"observations:{path.parent.name}"] = path.relative_to(root).as_posix()
    density_diagnostics = audit_density(root)
    silent_windows = []
    for index, value in enumerate(density_diagnostics.get("rolling_90_second_stats", []), 1):
        if float(value.get("spoken_ratio", 0)) <= .005:
            silent_windows.append({"id": f"silent-window-{index:03d}", **value})
    cues = rows(load(root / "script/merged-draft.json", {}) or {}, "cues")
    spoken = spoken_timeline(root, cues, hashes, paths)
    package = {"schema_version": 1, "review_type": "independent_density_editorial",
               "created_at": datetime.now(timezone.utc).isoformat(), "producer_id": args.producer_id,
               "script_version": (load(root / "project.json", {}) or {}).get("script_version"),
               "artifact_hashes": hashes, "artifact_paths": paths,
               "scenes": rows(load(root / "timeline/scenes.json", {}) or {}, "scenes"),
               "density_plan": rows(load(root / "qc/density-plan.json", {}) or {}, "scenes"),
               "spoken_timeline": spoken, "cues": cues,
               "observations": observations,
               "distribution_diagnostics": {
                   key: value for key, value in density_diagnostics.items()
                   if key in ("scene_stats", "rolling_90_second_stats", "film_thirds", "issues")
               }, "silent_windows_requiring_editorial_review": silent_windows,
               "reviewer_instructions": [
                   "You are an independent density editor, not the producing writer. Do not edit canonical project artifacts.",
                   "Read the actual spoken cue.text in sequence against timed dialogue or subtitles. Then compare with the visual observations. For a disputed fact quote the words conveying it, or report it missing. Do not credit added_value, observation.action, a beat ID or the scene label as spoken words. Check who is acting, location and direction, and whether a second cue repeats the first. State which evidence was unavailable; this is a text comparison, never a listening pass.",
                   "Review under-description, over-description, semantic repetition, fragmented actions, scene imbalance, soundtrack redundancy, missing transitions, unjustified gaps, and credit overload.",
                   "Check ordinary story development as carefully as action peaks and credits. Inspect rolling 60-120 second passages and the first/middle/final thirds.",
                   "Every finding cites scene/interval and cue, observation, or evidence IDs. Do not recommend additions solely to satisfy a quota.",
                   "Review every scene, including ordinary story development with little action. A pass requires the complete scene_review_coverage and distribution_review checklist from qc/density-review-request.json.",
                   "Fill the pre-bound template and write qc/density-review-submission.json only. Do not calculate hashes or overwrite qc/density-editorial-review.json; the coordinator accepts the submission with accept_density_review.py."
               ],
               "report_schema": {"schema_version": 2, "package_sha256": "copy from request",
                   "review_request_id": "copy from request",
                   "reviewer": {"kind": "independent_subagent", "id": "must differ from producer_id"},
                   "verdict": "pass|revise",
                   "scene_review_coverage": "one completed entry per required scene",
                   "distribution_review": "complete all requested distribution checks",
                   "findings": [{"id": "density-001",
                   "severity": "high|medium|low", "type": sorted(["under_described", "over_described",
                   "duplicate_meaning", "fragmented_action", "scene_imbalance", "soundtrack_redundancy",
                   "missing_transition", "unjustified_gap", "credit_overload"]),
                   "scene_id": "scene id or provide interval", "interval": [0, 0], "cue_ids": [],
                   "observation_ids": [], "evidence_ids": [], "reason": "specific editorial reason",
                   "recommended_action": "add|remove|merge|rewrite|keep|inspect_more"}]}}
    target = Path(args.output).resolve() if args.output else root / "qc/density-review-package.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(package, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    package_hash = digest(target)
    review_path = root / "qc/density-editorial-review.json"
    if review_path.is_file():
        old = load(review_path, {}) or {}
        history = root / "qc/density-review-history"
        history.mkdir(parents=True, exist_ok=True)
        suffix = str(old.get("package_sha256") or digest(review_path))[:12]
        archived = history / f"review-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')}-{suffix}.json"
        os.replace(review_path, archived)
    resolution_path = root / "qc/density-review-resolution.json"
    if resolution_path.is_file():
        history = root / "qc/density-review-history"; history.mkdir(parents=True, exist_ok=True)
        archived = history / f"resolution-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')}-{package_hash[:12]}.json"
        os.replace(resolution_path, archived)
    request = {"schema_version": 1, "review_request_id": f"density-{package_hash[:12]}-{uuid4().hex[:8]}",
               "package_path": target.relative_to(root).as_posix(),
               "package_sha256": package_hash, "report_path": "qc/density-editorial-review.json",
               "required_scene_ids": [str(scene.get("id")) for scene in package["scenes"]],
               "required_silent_window_ids": [value["id"] for value in silent_windows],
               "required_checklist": {
                   "scene_review_coverage": "one entry per required_scene_id with focus, assessment, reason, and evidence_checked",
                   "distribution_review": ["ordinary_story_compared_to_action_peaks",
                                               "opening_middle_ending_checked",
                                               "longest_silent_windows_checked"]
               }}
    request_path = root / "qc/density-review-request.json"
    request_path.write_text(json.dumps(request, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    template = {"schema_version": 2, "package_sha256": package_hash,
                "review_request_id": request["review_request_id"],
                "reviewer": {"kind": "independent_subagent", "id": "FILL_REVIEWER_ID"},
                "verdict": "FILL_pass_OR_revise",
                "scene_review_coverage": [
                    {"scene_id": str(scene.get("scene_id", scene.get("id"))),
                     "focus": "ordinary_story" if str(scene.get("profile", "")) not in ("visual_action", "titles_and_credits") else str(scene.get("profile", "scene")),
                     "assessment": "FILL_sufficient_under_described_over_described_OR_soundtrack_sufficient",
                     "reason": "FILL", "evidence_checked": []}
                    for scene in package["density_plan"]
                ],
                "distribution_review": {
                    name: {"checked": False, "assessment": "FILL", "evidence_checked": []}
                    for name in ("ordinary_story_compared_to_action_peaks",
                                 "opening_middle_ending_checked", "longest_silent_windows_checked")
                },
                "silent_window_reviews": [
                    {"window_id": value["id"], "interval": [value["start"], value["end"]],
                     "assessment": "FILL_soundtrack_sufficient_cue_missing_OR_no_distinct_visual_value",
                     "reason": "FILL", "evidence_checked": []}
                    for value in silent_windows
                ],
                "findings": []}
    template["distribution_review"]["longest_silent_windows_checked"]["window_ids"] = [
        value["id"] for value in silent_windows]
    template_path = root / "qc/density-review-submission-template.json"
    template_path.write_text(json.dumps(template, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(target), "package_sha256": package_hash,
                      "review_request": str(request_path), "review_request_id": request["review_request_id"],
                      "submission_template": str(template_path),
                      "cues": len(package["cues"]), "observations": len(observations)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
