#!/usr/bin/env python3
"""Create signal-analysis evidence; never impersonate a listening review."""
import argparse
import json
from pathlib import Path

from measure_mix_audio import difference, volume


def load(path, default=None):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else default


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def overlap(a, b, c, d):
    return max(0.0, min(b, d) - max(a, c))


def main():
    parser = argparse.ArgumentParser(description="Automated signal checks for narration intervals.")
    parser.add_argument("project_dir")
    parser.add_argument("output")
    args = parser.parse_args()
    root = Path(args.project_dir).resolve()
    output = Path(args.output).resolve()
    project = load(root / "project.json", {}) or {}
    source = Path(project["source_media"])
    narration = root / "narration/narration-master.wav"
    cues = (load(root / "narration/rendered-cues.json", {}) or {}).get("cues", [])
    dialogue = (load(root / "timeline/dialogue-events.json", {}) or {}).get("events", [])
    required = []
    for cue in cues:
        start = float(cue["audible_start"]); end = float(cue["audible_end"])
        near = any(overlap(start, end, float(event["start"]), float(event["end"])) > 0 or
                   min(abs(start - float(event["end"])), abs(end - float(event["start"]))) <= 1
                   for event in dialogue)
        rate = float(str(cue.get("rate", "+0%")).strip("+%"))
        if near or rate > 25:
            required.append(cue)
    reviews = []
    for cue in required:
        start = float(cue["audible_start"])
        seconds = min(2.5, float(cue["measured_duration"]))
        mixed = volume(output, start, seconds)
        narration_difference = difference(output, source, start, seconds, -1.0, False)
        source_residual = difference(output, narration, start, seconds, -1.15, True)
        passed = (mixed["max_volume_db"] <= 0.0 and
                  narration_difference["mean_volume_db"] > -45 and
                  source_residual["mean_volume_db"] > -45)
        reviews.append({"cue_id": cue["id"], "interval": [start, start + seconds],
                        "reviewer": "FFmpeg differential signal analysis",
                        "review_kind": "automated_signal_analysis_not_human_listening",
                        "result": "pass" if passed else "fail",
                        "checks": {"mixed_output": mixed, "output_minus_source": narration_difference,
                                   "output_minus_narration": source_residual,
                                   "narration_detected": narration_difference["mean_volume_db"] > -45,
                                   "source_detected_beneath_narration": source_residual["mean_volume_db"] > -45,
                                   "no_digital_clipping_detected": mixed["max_volume_db"] <= 0.0}})
    all_pass = all(item["result"] == "pass" for item in reviews)
    report = {"schema_version": 1, "analysis_kind": "automated_signal_analysis",
              "human_listening_completed": False,
              "limitation": "This is reproducible signal analysis, not human auditory judgment of diction or artistic balance.",
              "required_item_count": len(required), "reviews": reviews,
              "all_signal_checks_passed": all_pass}
    write(root / "qc/signal-analysis.json", report)
    print(json.dumps({"passed": all_pass, "required_items": len(required)}, ensure_ascii=False))
    raise SystemExit(0 if all_pass else 1)


if __name__ == "__main__":
    main()
