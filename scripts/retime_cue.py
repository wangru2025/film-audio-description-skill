#!/usr/bin/env python3
"""Synchronize one cue's timing across canonical, segment, rendered, and SRT artifacts."""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def update(path, cue_id, start):
    if not path.is_file():
        return False
    data = load(path); cues = data if isinstance(data, list) else data.get("cues", [])
    matches = [cue for cue in cues if str(cue.get("id")) == cue_id]
    if not matches:
        return False
    if len(matches) != 1:
        raise SystemExit(f"Duplicate cue ID in {path}: {cue_id}")
    cue = matches[0]; old = float(cue["start"]); cue["start"] = start
    if cue.get("visual_event_time") is not None:
        cue["temporal_displacement"] = round(start - float(cue["visual_event_time"]), 6)
    if cue.get("audible_start") is not None or cue.get("measured_duration") is not None:
        duration = float(cue.get("measured_duration", cue.get("duration", 0)))
        cue["audible_start"] = start; cue["audible_end"] = round(start + duration, 6)
    cues.sort(key=lambda item: (float(item.get("start", 0)), str(item.get("id", ""))))
    write(path, data)
    return {"path": str(path), "old_start": old, "new_start": start}


def main():
    parser = argparse.ArgumentParser(description="Retime a cue and synchronize all canonical copies.")
    parser.add_argument("project_dir"); parser.add_argument("cue_id"); parser.add_argument("new_start", type=float)
    args = parser.parse_args(); root = Path(args.project_dir).resolve()
    paths = [root / "script/merged-draft.json", root / "narration/rendered-cues.json"]
    paths.extend(sorted((root / "segments").glob("segment-*/draft-cues.json")))
    changed = [value for path in paths if (value := update(path, args.cue_id, args.new_start))]
    if not changed or not any(Path(item["path"]) == root / "script/merged-draft.json" for item in changed):
        raise SystemExit(f"Cue not found in canonical merged draft: {args.cue_id}")
    project = load(root / "project.json")
    merged = root / "script/merged-draft.json"
    review = root / "script/review.srt"; review_map = root / "script/review-map.json"
    subprocess.run([sys.executable, str(Path(__file__).with_name("render_review_srt.py")), str(merged),
                    str(review), str(review_map), "--script-version", str(project.get("script_version", 0))], check=True)
    project["stage"] = "script_drafted"
    project["approved_script_version"] = None
    project["review_waived_script_version"] = None
    history = root / "qc/stale-after-retime"; history.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    stale_paths = [root / "script/approved.json", root / "script/review-waiver.json",
                   root / "qc/density-review-package.json", root / "qc/density-review-request.json",
                   root / "qc/density-review-submission-template.json", root / "qc/density-editorial-review.json",
                   root / "qc/density-review-resolution.json"]
    archived = []
    for path in stale_paths:
        if path.is_file():
            target = history / f"{stamp}-{path.name}"; path.replace(target); archived.append(target.relative_to(root).as_posix())
    write(root / "project.json", project)
    print(json.dumps({"cue_id": args.cue_id, "new_start": args.new_start, "updated": changed,
                      "archived_stale_artifacts": archived,
                      "invalidated": ["script approval/waiver binding", "density review package", "title omission hashes"]},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
