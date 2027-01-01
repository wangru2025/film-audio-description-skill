#!/usr/bin/env python3
"""Record an explicit user override of skill workflow defaults."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


SCOPES = (
    "batch_review_pause", "final_script_review", "pre_synthesis_approval",
    "density_plan_gate", "independent_density_review", "incremental_segment_review", "overlap_gate",
    "listening_review", "quality_gate", "all_skill_workflow"
)


def load(path, default=None):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else default


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description="Record an explicit user instruction overriding skill workflow defaults.")
    parser.add_argument("project_dir")
    parser.add_argument("--scope", action="append", choices=SCOPES, required=True)
    parser.add_argument("--user-message-ref", required=True)
    parser.add_argument("--verbatim", required=True)
    parser.add_argument("--reason", default="User explicitly overrode the skill default.")
    parser.add_argument("--bind-current-script", action="store_true")
    parser.add_argument("--bind-current-output", action="store_true",
                        help="Bind a listening/QC waiver to project.final_output and its SHA-256.")
    parser.add_argument("--confirm-all-skill-workflow", action="store_true",
                        help="Required when scope includes all_skill_workflow; confirms the user explicitly waived every skill-level gate.")
    args = parser.parse_args()
    root = Path(args.project_dir).resolve(); project_path = root / "project.json"
    project = load(project_path, {}) or {}
    scopes = sorted(set(args.scope))
    if "all_skill_workflow" in scopes and not args.confirm_all_skill_workflow:
        raise SystemExit("all_skill_workflow requires --confirm-all-skill-workflow and an explicit user instruction waiving every skill gate")
    now = datetime.now(timezone.utc)
    record = {"schema_version": 1, "scopes": scopes, "waived_at": now.isoformat(),
              "user_message_ref": args.user_message_ref, "verbatim_user_instruction": args.verbatim,
              "reason": args.reason, "status": "active"}
    if args.bind_current_script:
        merged = root / "script/merged-draft.json"
        if not merged.is_file():
            raise SystemExit("--bind-current-script requires script/merged-draft.json")
        record.update({"script_version": project.get("script_version"), "script_sha256": digest(merged)})
        review = root / "script/review.srt"
        if review.is_file():
            record["review_srt_sha256"] = digest(review)
        project["review_waived_script_version"] = project.get("script_version")
        if any(scope in scopes for scope in ("final_script_review", "pre_synthesis_approval", "all_skill_workflow")):
            project["stage"] = "script_review_waived"
    if args.bind_current_output:
        if not any(scope in scopes for scope in ("listening_review", "quality_gate", "all_skill_workflow")):
            raise SystemExit("--bind-current-output requires listening_review, quality_gate, or all_skill_workflow scope")
        output = Path(project.get("final_output", ""))
        if not output.is_file():
            raise SystemExit("--bind-current-output requires an existing project.final_output")
        record.update({"output_path": str(output.resolve()), "output_sha256": digest(output)})
    elif project.get("stage") == "awaiting_user_review" and any(scope in scopes for scope in ("batch_review_pause", "all_skill_workflow")):
        project["stage"] = "script_drafted"
    target = root / "qc/workflow-overrides" / f"override-{now.strftime('%Y%m%dT%H%M%S.%fZ')}-{uuid4().hex[:8]}.json"
    write(target, record)
    references = project.setdefault("workflow_overrides", [])
    relative = target.relative_to(root).as_posix()
    if relative not in references:
        references.append(relative)
    write(project_path, project)
    print(json.dumps({"override": relative, "scopes": scopes, "stage": project.get("stage")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
