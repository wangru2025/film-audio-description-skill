#!/usr/bin/env python3
"""Atomically accept a validated cumulative long-film segment review."""
import argparse
import json
import os
from pathlib import Path

from audit_incremental_segment_review import audit

def main():
    parser = argparse.ArgumentParser(description="Accept an incremental segment-review submission.")
    parser.add_argument("project_dir"); parser.add_argument("segment_id"); parser.add_argument("submission")
    args = parser.parse_args(); root = Path(args.project_dir).resolve(); submission = Path(args.submission).resolve()
    try: submission.relative_to(root)
    except ValueError: raise SystemExit("Submission must be inside the project")
    if not submission.is_file(): raise SystemExit(f"Submission missing: {submission}")
    target = root / f"qc/incremental-segment-reviews/{args.segment_id}-review.json"; target.parent.mkdir(parents=True, exist_ok=True)
    backup = target.with_suffix(".json.accept-backup") if target.is_file() else None
    if backup:
        if backup.exists(): backup.unlink()
        os.replace(target, backup)
    try:
        os.replace(submission, target); result = audit(root, args.segment_id)
        if not result["passed"]: raise RuntimeError(json.dumps(result, ensure_ascii=False))
        if json.loads(target.read_text(encoding="utf-8-sig")).get("verdict") != "pass":
            raise RuntimeError("Review verdict is revise; resolve findings before accepting the segment")
        if backup and backup.exists(): backup.unlink()
    except Exception as exc:
        if target.exists(): os.replace(target, submission)
        if backup and backup.exists(): os.replace(backup, target)
        raise SystemExit(f"Incremental segment review rejected: {exc}") from exc
    print(json.dumps({"accepted": target.relative_to(root).as_posix(), "segment_id": args.segment_id}, ensure_ascii=False))

if __name__ == "__main__": main()
