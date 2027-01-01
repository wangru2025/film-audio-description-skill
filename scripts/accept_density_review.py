#!/usr/bin/env python3
"""Validate and atomically accept an independent density-review submission."""
import argparse
import json
import os
import sys
from pathlib import Path

from audit_density_review import audit


def main():
    parser = argparse.ArgumentParser(description="Accept a density-review submission after deterministic validation.")
    parser.add_argument("project_dir")
    parser.add_argument("submission")
    args = parser.parse_args()
    root = Path(args.project_dir).resolve()
    submission = Path(args.submission).resolve()
    try:
        submission.relative_to(root)
    except ValueError:
        raise SystemExit("Submission must be inside the project directory")
    if not submission.is_file():
        raise SystemExit(f"Submission missing: {submission}")
    target = root / "qc/density-editorial-review.json"
    backup = None
    if target.is_file():
        backup = target.with_suffix(".json.accept-backup")
        if backup.exists():
            backup.unlink()
        os.replace(target, backup)
    try:
        os.replace(submission, target)
        result = audit(root, required=True)
        if not result["passed"]:
            raise RuntimeError(json.dumps(result, ensure_ascii=False))
        if backup and backup.exists():
            backup.unlink()
    except Exception as exc:
        if target.exists():
            os.replace(target, submission)
        if backup and backup.exists():
            os.replace(backup, target)
        raise SystemExit(f"Density review rejected: {exc}") from exc
    print(json.dumps({"accepted": target.relative_to(root).as_posix(),
                      "reviewer": json.loads(target.read_text(encoding="utf-8-sig"))["reviewer"]},
                     ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
