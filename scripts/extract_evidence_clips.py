#!/usr/bin/env python3
"""Extract short deterministic evidence clips around observations."""
import argparse
import json
import subprocess
from pathlib import Path


def load(path, default=None):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else default


def rows(value, key):
    return value if isinstance(value, list) else value.get(key, []) if isinstance(value, dict) else []


def number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def main():
    parser = argparse.ArgumentParser(description="Extract short video evidence clips for selected observations.")
    parser.add_argument("project_dir")
    parser.add_argument("segment_id")
    parser.add_argument("--observation", action="append", default=[])
    parser.add_argument("--padding", type=float, default=1.0)
    parser.add_argument("--max-seconds", type=float, default=8.0)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    root = Path(args.project_dir).resolve(); segment = root / "segments" / args.segment_id
    project = load(root / "project.json", {}) or {}; source = Path(project.get("source_media", ""))
    observations = rows(load(segment / "observations.json", {}) or {}, "observations")
    selected = [item for item in observations if not args.observation or str(item.get("id")) in set(args.observation)]
    if not selected:
        raise SystemExit("No matching observations")
    target_dir = segment / "clips"; target_dir.mkdir(parents=True, exist_ok=True)
    outputs = []
    for item in selected:
        start = number(item.get("start")); end = number(item.get("end"))
        if start is None or end is None or end <= start:
            continue
        clip_start = max(0.0, start - args.padding); duration = min(args.max_seconds, end - start + 2 * args.padding)
        target = target_dir / f"{item['id']}.mp4"
        if target.exists() and not args.force:
            outputs.append({"observation_id": item["id"], "path": target.relative_to(root).as_posix(), "start": clip_start, "duration": duration})
            continue
        result = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", f"{clip_start:.6f}",
                                 "-i", str(source), "-t", f"{duration:.6f}", "-an", "-c:v", "libx264",
                                 "-preset", "veryfast", "-crf", "24", "-movflags", "+faststart", "-y", str(target)], check=False)
        if result.returncode != 0 or not target.is_file() or target.stat().st_size == 0:
            raise SystemExit(f"Failed to extract clip for {item['id']}")
        outputs.append({"observation_id": item["id"], "path": target.relative_to(root).as_posix(), "start": clip_start, "duration": duration})
    index = {"schema_version": 1, "segment_id": args.segment_id, "clips": outputs,
             "evidence_mode": "short_video_clip", "source_media": str(source)}
    (segment / "clip-index.json").write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"segment": args.segment_id, "clips": len(outputs), "index": str(segment / 'clip-index.json')}, ensure_ascii=False))


if __name__ == "__main__":
    main()
