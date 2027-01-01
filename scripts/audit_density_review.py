#!/usr/bin/env python3
"""Validate independent density review and coordinator resolutions."""
import argparse
import hashlib
import json
import sys
from pathlib import Path


FINDING_TYPES = {"under_described", "over_described", "duplicate_meaning", "fragmented_action",
                 "scene_imbalance", "soundtrack_redundancy", "missing_transition",
                 "unjustified_gap", "credit_overload"}
ACTIONS = {"add", "remove", "merge", "rewrite", "keep", "inspect_more"}


def load(path, default=None):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else default


def rows(value, key):
    return value if isinstance(value, list) else value.get(key, []) if isinstance(value, dict) else []


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit(root, required=False):
    root = Path(root); issues = []
    package_path = root / "qc/density-review-package.json"
    review_path = root / "qc/density-editorial-review.json"
    resolution_path = root / "qc/density-review-resolution.json"
    request_path = root / "qc/density-review-request.json"
    package = load(package_path, None); request = load(request_path, None)
    review = load(review_path, None); resolution = load(resolution_path, {}) or {}
    if not isinstance(package, dict) or not isinstance(review, dict):
        if required:
            issues.append({"severity": "error", "type": "missing_independent_density_review"})
        return {"schema_version": 1, "passed": not issues, "issues": issues}
    for name, relative in (package.get("artifact_paths") or {}).items():
        target = root / relative
        expected = (package.get("artifact_hashes") or {}).get(name)
        if not target.is_file() or not expected or digest(target) != expected:
            issues.append({"severity": "error", "type": "density_review_artifact_changed", "artifact": name})
    reviewer = review.get("reviewer") or {}
    if reviewer.get("kind") != "independent_subagent" or not reviewer.get("id"):
        issues.append({"severity": "error", "type": "invalid_density_reviewer"})
    if reviewer.get("id") == package.get("producer_id"):
        issues.append({"severity": "error", "type": "density_review_not_independent"})
    if review.get("package_sha256") != digest(package_path):
        issues.append({"severity": "error", "type": "density_review_package_hash_mismatch"})
    if not isinstance(request, dict) or request.get("package_sha256") != digest(package_path):
        issues.append({"severity": "error", "type": "missing_or_stale_density_review_request"})
    elif review.get("review_request_id") != request.get("review_request_id"):
        issues.append({"severity": "error", "type": "density_review_request_id_mismatch"})
    required_scenes = set(str(value) for value in (request or {}).get("required_scene_ids", []))
    scene_checks = rows(review, "scene_review_coverage")
    scene_by_id = {str(item.get("scene_id")): item for item in scene_checks if item.get("scene_id") is not None}
    missing_scenes = sorted(required_scenes - set(scene_by_id))
    if missing_scenes:
        issues.append({"severity": "error", "type": "density_review_scene_coverage_incomplete",
                       "scene_ids": missing_scenes})
    for scene_id, item in scene_by_id.items():
        missing = [field for field in ("focus", "assessment", "reason", "evidence_checked")
                   if item.get(field) in (None, "", [])]
        if missing or item.get("assessment") not in ("sufficient", "under_described", "over_described", "soundtrack_sufficient"):
            issues.append({"severity": "error", "type": "invalid_density_scene_review",
                           "scene_id": scene_id, "missing": missing})
    distribution = review.get("distribution_review") or {}
    for field in ("ordinary_story_compared_to_action_peaks", "opening_middle_ending_checked",
                  "longest_silent_windows_checked"):
        check = distribution.get(field)
        if not isinstance(check, dict) or check.get("checked") is not True or not check.get("assessment") or not check.get("evidence_checked"):
            issues.append({"severity": "error", "type": "density_distribution_check_incomplete",
                           "check": field})
    required_windows = set(str(value) for value in (request or {}).get("required_silent_window_ids", []))
    longest_check = distribution.get("longest_silent_windows_checked") or {}
    checked_windows = set(str(value) for value in longest_check.get("window_ids", []))
    if required_windows - checked_windows:
        issues.append({"severity": "error", "type": "density_silent_windows_not_reviewed",
                       "window_ids": sorted(required_windows - checked_windows)})
    window_reviews = {str(item.get("window_id")): item for item in rows(review, "silent_window_reviews")
                      if item.get("window_id") is not None}
    for window_id in sorted(required_windows):
        item = window_reviews.get(window_id)
        if (not item or item.get("assessment") not in ("soundtrack_sufficient", "cue_missing", "no_distinct_visual_value") or
                not item.get("reason") or not item.get("evidence_checked")):
            issues.append({"severity": "error", "type": "invalid_density_silent_window_review",
                           "window_id": window_id})
    if review.get("verdict") == "pass" and any(
            item.get("assessment") == "cue_missing" for item in window_reviews.values()):
        issues.append({"severity": "error", "type": "density_review_false_pass"})
    findings = rows(review, "findings"); finding_ids = set()
    for item in findings:
        finding_id = str(item.get("id", "")); finding_ids.add(finding_id)
        missing = [field for field in ("id", "severity", "type", "reason", "recommended_action")
                   if item.get(field) in (None, "", [])]
        if missing:
            issues.append({"severity": "error", "type": "density_review_finding_missing_field",
                           "finding": finding_id, "fields": missing}); continue
        if item.get("severity") not in ("high", "medium", "low") or item.get("type") not in FINDING_TYPES:
            issues.append({"severity": "error", "type": "invalid_density_review_finding", "finding": finding_id})
        if item.get("recommended_action") not in ACTIONS:
            issues.append({"severity": "error", "type": "invalid_density_review_action", "finding": finding_id})
        if not item.get("scene_id") and not item.get("interval"):
            issues.append({"severity": "error", "type": "density_review_finding_without_scope", "finding": finding_id})
        if not any(item.get(field) for field in ("cue_ids", "observation_ids", "evidence_ids")):
            issues.append({"severity": "error", "type": "density_review_finding_without_evidence", "finding": finding_id})
    resolutions = {str(item.get("finding_id")): item for item in rows(resolution, "resolutions")}
    for item in findings:
        if item.get("severity") not in ("high", "medium"):
            continue
        finding_id = str(item.get("id")); resolved = resolutions.get(finding_id)
        if not resolved or resolved.get("decision") not in ("accepted", "rejected", "modified") or not resolved.get("reason"):
            issues.append({"severity": "error", "type": "density_review_finding_unresolved", "finding": finding_id})
        elif resolved.get("decision") in ("accepted", "modified"):
            issues.append({"severity": "error", "type": "density_review_change_requires_fresh_review",
                           "finding": finding_id})
    unknown = sorted(set(resolutions) - finding_ids)
    if unknown:
        issues.append({"severity": "error", "type": "density_review_resolution_unknown_finding", "findings": unknown})
    if review.get("verdict") == "pass" and any(item.get("severity") in ("high", "medium") for item in findings):
        issues.append({"severity": "error", "type": "density_review_false_pass"})
    if review.get("verdict") == "pass" and any(item.get("assessment") in ("under_described", "over_described") for item in scene_checks):
        issues.append({"severity": "error", "type": "density_review_false_pass"})
    return {"schema_version": 1, "passed": not [item for item in issues if item["severity"] == "error"],
            "finding_count": len(findings), "issues": issues}


def main():
    parser = argparse.ArgumentParser(description="Audit independent density editorial review.")
    parser.add_argument("project_dir")
    parser.add_argument("--required", action="store_true")
    parser.add_argument("--report")
    args = parser.parse_args()
    result = audit(Path(args.project_dir).resolve(), args.required)
    rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.report:
        Path(args.report).write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    sys.exit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
