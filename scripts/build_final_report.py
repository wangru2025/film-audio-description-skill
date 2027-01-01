#!/usr/bin/env python3
"""Compose the final QC report from independently generated evidence."""
import argparse
import hashlib
import json
from pathlib import Path


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else None


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def listening_closed(root, project, review):
    if isinstance(review, dict):
        valid_kind = review.get("reviewer_kind") in ("human", "user", "listening_capable_reviewer")
        if valid_kind and review.get("human_listening_completed") is True and review.get("all_required_items_complete") is True:
            return {"kind": "completed_listening"}
    output = Path(project.get("final_output", ""))
    if not output.is_file():
        return None
    for ref in project.get("workflow_overrides", []) or []:
        waiver = load(root / ref)
        if not isinstance(waiver, dict) or waiver.get("status") != "active":
            continue
        scopes = set(waiver.get("scopes", []))
        bound = Path(waiver.get("output_path", ""))
        if (scopes.intersection(("listening_review", "quality_gate", "all_skill_workflow")) and
                bound.is_file() and bound.resolve() == output.resolve() and
                waiver.get("output_sha256") == digest(output)):
            return {"kind": "explicit_hash_bound_waiver", "record": ref}
    return None


def main():
    parser = argparse.ArgumentParser(description="Build qc/final-report.json from QC artifacts.")
    parser.add_argument("project_dir")
    args = parser.parse_args()
    root = Path(args.project_dir).resolve()
    project = load(root / "project.json") or {}
    names = {"mix": "mix-report.json", "measurements": "audio-measurements.json",
             "signal_analysis": "signal-analysis.json", "listening_review": "listening-review.json",
             "output_verification": "output-verification.json", "duck_envelope": "duck-envelope.json"}
    artifacts = {key: load(root / "qc" / name) for key, name in names.items()}
    required = ("mix", "measurements", "output_verification", "duck_envelope")
    missing = [key for key in required if not isinstance(artifacts[key], dict)]
    measurements = artifacts.get("measurements") or {}
    verification = artifacts.get("output_verification") or {}
    listening = listening_closed(root, project, artifacts.get("listening_review"))
    passed = (not missing and measurements.get("passed") is True and
              verification.get("passed") is True and listening is not None)
    report = {"schema_version": 1, "passed": passed, "missing_artifacts": missing,
              "listening_gate": listening, "artifacts": artifacts}
    target = root / "qc/final-report.json"
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if passed:
        project["stage"] = "quality_checked"
        (root / "project.json").write_text(json.dumps(project, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": passed, "report": str(target), "missing": missing}, ensure_ascii=False))
    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    main()
