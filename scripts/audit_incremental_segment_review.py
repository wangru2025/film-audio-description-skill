#!/usr/bin/env python3
"""Validate one cumulative long-film segment review against current artifacts."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

CHECKS = ("current_evidence_coverage", "visual_not_plot_summary", "ordinary_story_density",
          "dialogue_safe_placement", "character_identity_and_reveal", "location_object_continuity",
          "cause_effect_with_prior_segments", "duplicate_or_contradictory_prior_cues",
          "observation_and_cue_drift")

def load(path, default=None): return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else default
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def audit(root, segment_id):
    root = Path(root); issues = []
    package_path = root / f"qc/incremental-segment-reviews/{segment_id}-package.json"
    request_path = root / f"qc/incremental-segment-reviews/{segment_id}-request.json"
    report_path = root / f"qc/incremental-segment-reviews/{segment_id}-review.json"
    package = load(package_path); request = load(request_path); report = load(report_path)
    if not all(isinstance(value, dict) for value in (package, request, report)):
        return {"schema_version": 1, "passed": False, "issues": [{"severity": "error", "type": "missing_incremental_segment_review", "segment_id": segment_id}]}
    if request.get("package_sha256") != digest(package_path) or report.get("package_sha256") != digest(package_path):
        issues.append({"severity": "error", "type": "incremental_segment_review_package_hash_mismatch"})
    if report.get("review_request_id") != request.get("review_request_id"):
        issues.append({"severity": "error", "type": "incremental_segment_review_request_id_mismatch"})
    for name, relative in (package.get("artifact_paths") or {}).items():
        path = root / relative; expected = (package.get("artifact_hashes") or {}).get(name)
        if not path.is_file() or not expected or digest(path) != expected:
            issues.append({"severity": "error", "type": "incremental_segment_review_artifact_changed", "artifact": name})
    reviewer = report.get("reviewer") or {}
    if reviewer.get("kind") != "independent_subagent" or not reviewer.get("id"):
        issues.append({"severity": "error", "type": "invalid_incremental_segment_reviewer"})
    if reviewer.get("id") == package.get("producer_id"):
        issues.append({"severity": "error", "type": "incremental_segment_review_not_independent"})
    checks = report.get("checks") or {}
    for name in CHECKS:
        item = checks.get(name)
        if (not isinstance(item, dict) or item.get("checked") is not True or
                item.get("assessment") not in ("pass", "revise") or not item.get("reason") or
                not item.get("evidence_checked")):
            issues.append({"severity": "error", "type": "incremental_segment_review_check_incomplete", "check": name})
    findings = report.get("findings") if isinstance(report.get("findings"), list) else []
    for item in findings:
        if any(item.get(field) in (None, "", []) for field in ("id", "severity", "type", "reason", "recommended_action")):
            issues.append({"severity": "error", "type": "invalid_incremental_segment_finding", "finding": item.get("id")})
        if not item.get("segment_id") and not item.get("interval"):
            issues.append({"severity": "error", "type": "incremental_segment_finding_without_scope", "finding": item.get("id")})
        if not any(item.get(field) for field in ("cue_ids", "observation_ids", "evidence_ids", "bible_record_ids")):
            issues.append({"severity": "error", "type": "incremental_segment_finding_without_evidence", "finding": item.get("id")})
    if report.get("verdict") == "pass" and (
            any(item.get("assessment") == "revise" for item in checks.values() if isinstance(item, dict)) or
            any(item.get("severity") in ("high", "medium") for item in findings)):
        issues.append({"severity": "error", "type": "incremental_segment_review_false_pass"})
    if report.get("verdict") not in ("pass", "revise"):
        issues.append({"severity": "error", "type": "invalid_incremental_segment_verdict"})
    return {"schema_version": 1, "passed": not any(item["severity"] == "error" for item in issues),
            "segment_id": segment_id, "issues": issues}

def main():
    parser = argparse.ArgumentParser(description="Audit a cumulative long-film segment review.")
    parser.add_argument("project_dir"); parser.add_argument("segment_id"); parser.add_argument("--report")
    args = parser.parse_args(); result = audit(Path(args.project_dir).resolve(), args.segment_id)
    rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.report: Path(args.report).write_text(rendered, encoding="utf-8")
    print(rendered, end=""); sys.exit(0 if result["passed"] else 1)

if __name__ == "__main__": main()
