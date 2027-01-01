#!/usr/bin/env python3
"""Assemble canonical project artifacts from finalized segments without hand-copying JSON or hashes."""
import argparse
import hashlib
import json
import os
from pathlib import Path


def load(path, default=None):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else default


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True); path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description="Merge finalized segment evidence and cues into canonical project artifacts.")
    parser.add_argument("project_dir"); parser.add_argument("--register-source", action="store_true")
    args = parser.parse_args(); root = Path(args.project_dir).resolve(); project_path = root / "project.json"
    project = load(project_path, {}) or {}; cues = []; frames = []; coverage = []
    for segment in sorted((root / "segments").glob("segment-*")):
        manifest = load(segment / "manifest.json", {}) or {}
        if manifest.get("formal") is False or manifest.get("status") == "archived": continue
        segment_cues = (load(segment / "draft-cues.json", {}) or {}).get("cues", [])
        segment_frames = (load(segment / "evidence-index-proposal.json", {}) or {}).get("frames", [])
        cues.extend(segment_cues); frames.extend(segment_frames)
        if manifest.get("start") is not None and manifest.get("end") is not None:
            coverage.append((float(manifest["start"]), float(manifest["end"])))
    for label, values in (("cue", cues), ("evidence", frames)):
        ids = [str(value.get("id")) for value in values]
        if len(ids) != len(set(ids)): raise SystemExit(f"Duplicate {label} IDs prevent assembly")
    cues.sort(key=lambda value: (float(value.get("start", 0)), str(value.get("id", ""))))
    frames.sort(key=lambda value: (float(value.get("timestamp", 0)), str(value.get("id", ""))))
    version = int(project.get("script_version", 0)) + 1
    bounds = {"start": min((x[0] for x in coverage), default=0), "end": max((x[1] for x in coverage), default=0)}
    write(root / "script/merged-draft.json", {"schema_version": 1, "script_version": version, "coverage": bounds, "cues": cues})
    write(root / "timeline/visual-evidence.json", {"schema_version": 1, "frames": frames})
    if args.register_source:
        source = Path(project.get("source_media", "")).resolve()
        if not source.is_file(): raise SystemExit("Cannot register missing source_media")
        manifest_path = root / "materials/manifest.json"; manifest = load(manifest_path, {}) or {"schema_version": 1, "artifacts": []}
        artifacts = [item for item in manifest.get("artifacts", []) if item.get("id") != "source-media"]
        relative = Path(os.path.relpath(source, root)).as_posix() if source.drive.lower() == root.drive.lower() else str(source)
        artifacts.append({"id": "source-media", "type": "source_media", "path": relative,
                          "sha256": digest(source), "provenance": "user", "trust_level": "primary",
                          "intended_use": "source film"})
        manifest["artifacts"] = artifacts; write(manifest_path, manifest)
    project.update({"script_version": version, "stage": "script_drafted",
                    "approved_script_version": None, "review_waived_script_version": None})
    write(project_path, project)
    print(json.dumps({"script_version": version, "cues": len(cues), "frames": len(frames), "coverage": bounds}, ensure_ascii=False))


if __name__ == "__main__": main()
