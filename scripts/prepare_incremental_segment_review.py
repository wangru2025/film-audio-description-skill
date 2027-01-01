#!/usr/bin/env python3
"""Prepare a cumulative review package after a long-film segment is finalized."""
import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from audit_incremental_segment_review import CHECKS
from audit_incremental_segment_review import audit as audit_prior_review

def load(path, default=None): return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else default
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def write(path, value): path.parent.mkdir(parents=True, exist_ok=True); path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def main():
    parser = argparse.ArgumentParser(description="Prepare cumulative current-plus-prior review for a long-film segment.")
    parser.add_argument("project_dir"); parser.add_argument("segment_id"); parser.add_argument("--producer-id", required=True)
    args = parser.parse_args(); root = Path(args.project_dir).resolve(); segment = root / "segments" / args.segment_id
    current_manifest = load(segment / "manifest.json")
    if not isinstance(current_manifest, dict) or current_manifest.get("status") != "drafted":
        raise SystemExit("Current segment must be finalized and drafted before incremental review")
    current_start = float(current_manifest["start"]); artifacts = {}; paths = {}
    required = {"current_manifest": segment / "manifest.json", "current_observations": segment / "observations.json",
                "current_cues": segment / "draft-cues.json", "current_evidence": segment / "evidence-index-proposal.json",
                "current_bible_proposals": segment / "bible-proposals.json"}
    prior = []
    for directory in sorted((root / "segments").glob("segment-*")):
        manifest = load(directory / "manifest.json", {}) or {}
        if directory == segment or manifest.get("formal") is False or manifest.get("status") == "archived": continue
        if manifest.get("end") is not None and float(manifest["end"]) <= current_start + .05:
            prior.append(directory.name)
            for filename in ("manifest.json", "observations.json", "draft-cues.json"):
                required[f"prior:{directory.name}:{filename}"] = directory / filename
            prior_result = audit_prior_review(root, directory.name)
            prior_review = root / f"qc/incremental-segment-reviews/{directory.name}-review.json"
            if not prior_result.get("passed"):
                raise SystemExit(f"Prior segment lacks a current accepted cumulative review: {directory.name}")
            required[f"prior_review:{directory.name}"] = prior_review
    for name, path in required.items():
        if not path.is_file(): raise SystemExit(f"Required incremental-review artifact missing: {path}")
        artifacts[name] = digest(path); paths[name] = path.relative_to(root).as_posix()
    def segment_stats(directory):
        obs = (load(directory / "observations.json", {}) or {}).get("observations", [])
        cues = (load(directory / "draft-cues.json", {}) or {}).get("cues", [])
        manifest = load(directory / "manifest.json", {}) or {}; minutes = max(.001, (float(manifest["end"]) - float(manifest["start"])) / 60)
        return {"segment_id": directory.name, "observations_per_minute": round(len(obs) / minutes, 3),
                "cue_count": len(cues), "average_cue_characters": round(sum(len(str(c.get("text", ""))) for c in cues) / max(1, len(cues)), 3)}
    package = {"schema_version": 1, "review_type": "incremental_cumulative_segment",
               "created_at": datetime.now(timezone.utc).isoformat(), "producer_id": args.producer_id,
               "current_segment_id": args.segment_id, "prior_segment_ids": prior,
               "artifact_hashes": artifacts, "artifact_paths": paths,
               "current_segment": {"manifest": current_manifest,
                   "observations": (load(segment / "observations.json", {}) or {}).get("observations", []),
                   "cues": (load(segment / "draft-cues.json", {}) or {}).get("cues", []),
                   "bible_proposals": load(segment / "bible-proposals.json", {})},
               "prior_accepted_cues": [cue for sid in prior for cue in (load(root / f"segments/{sid}/draft-cues.json", {}) or {}).get("cues", [])],
               "current_bible": {name: load(root / f"bible/{name}.json", {}) for name in ("characters", "locations", "objects", "story-state")},
               "density_plan_snapshot": load(root / "qc/density-plan.json", {}),
               "reviewer_instructions": ["Compare spoken cue.text and time-linked dialogue with the visual observations. If a relationship or direction is missing, quote the actual line and identify the missing fact. Count concrete visual detail that helps follow the scene. Treat notes as evidence about the image only. Report textual or signal checks accurately; do not claim to have listened."],
               "segment_drift_stats": [segment_stats(root / "segments" / sid) for sid in prior] + [segment_stats(segment)]}
    base = root / "qc/incremental-segment-reviews"; package_path = base / f"{args.segment_id}-package.json"
    report_path = base / f"{args.segment_id}-review.json"
    if report_path.is_file():
        history = base / "history"; history.mkdir(parents=True, exist_ok=True)
        os.replace(report_path, history / f"{args.segment_id}-review-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')}.json")
    write(package_path, package); package_hash = digest(package_path)
    request_id = f"incremental-{args.segment_id}-{package_hash[:12]}-{uuid4().hex[:8]}"
    request = {"schema_version": 1, "review_request_id": request_id, "package_sha256": package_hash,
               "current_segment_id": args.segment_id, "prior_segment_ids": prior, "required_checks": list(CHECKS)}
    write(base / f"{args.segment_id}-request.json", request)
    template = {"schema_version": 1, "package_sha256": package_hash, "review_request_id": request_id,
                "reviewer": {"kind": "independent_subagent", "id": "FILL_REVIEWER_ID"},
                "verdict": "FILL_pass_OR_revise",
                "checks": {name: {"checked": False, "assessment": "FILL_pass_OR_revise",
                                      "reason": "FILL", "evidence_checked": []} for name in CHECKS},
                "findings": [],
                "finding_schema": {"id": "incremental-001", "severity": "high|medium|low",
                    "type": "evidence_gap|plot_summary|ordinary_story_collapse|dialogue_overlap|identity_reveal|continuity|cause_effect|duplicate_or_contradiction|drift",
                    "segment_id": args.segment_id, "interval": [current_manifest["start"], current_manifest["end"]],
                    "cue_ids": [], "observation_ids": [], "evidence_ids": [], "bible_record_ids": [],
                    "reason": "specific problem", "recommended_action": "add|remove|merge|rewrite|inspect_more|update_bible"}}
    template_path = base / f"{args.segment_id}-submission-template.json"; write(template_path, template)
    print(json.dumps({"package": str(package_path), "request_id": request_id, "template": str(template_path),
                      "current_segment": args.segment_id, "prior_segments": prior}, ensure_ascii=False))

if __name__ == "__main__": main()
