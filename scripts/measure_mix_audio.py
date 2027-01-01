#!/usr/bin/env python3
"""Measure source unity, narration presence, and source residual in a final mix."""
import argparse
import hashlib
import json
import math
import os
import re
import subprocess
from pathlib import Path


def load(path, default=None):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else default


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def parse_volume(stderr):
    result = {}
    for key in ("mean_volume", "max_volume"):
        match = re.search(rf"{key}:\s*(-?inf|-?\d+(?:\.\d+)?) dB", stderr)
        if not match:
            raise RuntimeError(f"Missing {key} in FFmpeg output")
        result[key + "_db"] = float("-inf") if match.group(1) == "-inf" else float(match.group(1))
    return result


def expected_narration_margin_db(source_mean_db, narration_mean_db, duck_gain, narration_gain=1.0):
    """Estimate narration headroom over the deliberately ducked source bus."""
    if not 0 < duck_gain <= 1 or narration_gain <= 0:
        raise ValueError("gains must be positive and duck_gain must not exceed unity")
    ducked_source_db = source_mean_db + 20 * math.log10(duck_gain)
    adjusted_narration_db = narration_mean_db + 20 * math.log10(narration_gain)
    return adjusted_narration_db - ducked_source_db


def volume(path, start, seconds):
    command = ["ffmpeg", "-hide_banner", "-ss", str(start), "-t", str(seconds), "-i", str(path),
               "-vn", "-af", "volumedetect", "-f", "null", os.devnull]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode:
        raise RuntimeError(result.stderr)
    return parse_volume(result.stderr)


def difference(first, second, start, seconds, second_gain=-1.0, mono_to_stereo=False):
    conversion = f"volume={second_gain}"
    if mono_to_stereo:
        conversion += ",pan=stereo|c0=c0|c1=c0"
    filters = f"[1:a]{conversion}[neg];[0:a][neg]amix=inputs=2:duration=shortest:normalize=0,volumedetect"
    command = ["ffmpeg", "-hide_banner", "-ss", str(start), "-t", str(seconds), "-i", str(first),
               "-ss", str(start), "-t", str(seconds), "-i", str(second),
               "-filter_complex", filters, "-f", "null", os.devnull]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode:
        raise RuntimeError(result.stderr)
    return parse_volume(result.stderr)


def main():
    parser = argparse.ArgumentParser(description="Measure narration mix audio.")
    parser.add_argument("project_dir")
    parser.add_argument("output")
    parser.add_argument("--tolerance-db", type=float, default=1.0)
    parser.add_argument("--minimum-narration-margin-db", type=float, default=3.0)
    args = parser.parse_args()
    root = Path(args.project_dir).resolve()
    output = Path(args.output).resolve()
    project = load(root / "project.json", {}) or {}
    source = Path(project["source_media"])
    narration = root / "narration/narration-master.wav"
    rendered = load(root / "narration/rendered-cues.json", {}) or {}
    mix_report = load(root / "qc/mix-report.json", {}) or {}
    duck_gain = float(mix_report.get("duck_gain", ((project.get("preferences") or {}).get("ducking") or {}).get("gain", 0.6)))
    narration_gain = float(mix_report.get("narration_gain", 1.0))
    cues = {cue["id"]: cue for cue in rendered.get("cues", [])}
    cue_intervals = sorted((float(cue["audible_start"]), float(cue["audible_end"]))
                           for cue in cues.values())
    media_duration = float(project.get("media_duration"))
    non_narration = []
    sample_seconds = 2.0
    for target in [media_duration * value for value in (0.03, 0.2, 0.45, 0.7, 0.94)]:
        candidates = [target]
        for offset in range(1, 61):
            candidates.extend((target - offset, target + offset))
        for start in candidates:
            if start < 0 or start + sample_seconds > media_duration:
                continue
            if all(end + 1.0 <= start or left - 1.0 >= start + sample_seconds
                   for left, end in cue_intervals):
                non_narration.append((round(start, 3), sample_seconds))
                break
    if len(non_narration) < 5:
        raise RuntimeError("Unable to select five narration-free measurement intervals")
    non_samples = []
    for start, seconds in non_narration:
        source_level = volume(source, start, seconds)
        output_level = volume(output, start, seconds)
        delta = output_level["mean_volume_db"] - source_level["mean_volume_db"]
        non_samples.append({"interval": [start, start + seconds], "source": source_level,
                            "output": output_level, "mean_delta_db": round(delta, 3),
                            "within_tolerance": abs(delta) <= args.tolerance_db})
    ordered_cues = sorted(cues.values(), key=lambda cue: float(cue["audible_start"]))
    # Check every cue. Sampling can miss the one cue masked by a loud musical/effect peak.
    sample_ids = [cue["id"] for cue in ordered_cues]
    narration_samples = []
    source_samples = []
    clarity_samples = []
    for cue_id in sample_ids:
        cue = cues[cue_id]
        start = float(cue["audible_start"])
        seconds = min(2.5, float(cue["measured_duration"]))
        narration_difference = difference(output, source, start, seconds, -1.0, False)
        source_residual = difference(output, narration, start, seconds, -1.15, True)
        source_bus = volume(source, start, seconds)
        narration_bus = volume(narration, start, seconds)
        margin = expected_narration_margin_db(source_bus["mean_volume_db"],
                                              narration_bus["mean_volume_db"],
                                              duck_gain, narration_gain)
        narration_samples.append({"cue_id": cue_id, "interval": [start, start + seconds],
                                  "output_minus_source": narration_difference,
                                  "narration_detected": narration_difference["mean_volume_db"] > -45})
        source_samples.append({"cue_id": cue_id, "interval": [start, start + seconds],
                               "output_minus_narration": source_residual,
                               "source_detected": source_residual["mean_volume_db"] > -45})
        clarity_samples.append({"cue_id": cue_id, "interval": [start, start + seconds],
                                "source_bus": source_bus, "narration_bus": narration_bus,
                                "duck_gain": duck_gain, "narration_gain": narration_gain,
                                "expected_narration_margin_db": round(margin, 3),
                                "minimum_margin_db": args.minimum_narration_margin_db,
                                "margin_sufficient": margin >= args.minimum_narration_margin_db})
    passed = all(item["within_tolerance"] for item in non_samples) and \
             all(item["narration_detected"] for item in narration_samples) and \
             all(item["source_detected"] for item in source_samples) and \
             all(item["margin_sufficient"] for item in clarity_samples)
    report = {"schema_version": 1, "passed": passed, "source_sha256": digest(source),
              "output_sha256": digest(output), "narration_sha256": digest(narration),
              "source_path": str(source), "output_path": str(output),
              "method": "FFmpeg volumedetect on five non-narration intervals; output-minus-source, output-minus-narration, and expected narration clarity margin on every narration cue.",
              "tolerance_db": args.tolerance_db, "non_narration_samples": non_samples,
              "narration_presence_samples": narration_samples,
              "source_under_narration_samples": source_samples,
              "minimum_narration_margin_db": args.minimum_narration_margin_db,
              "narration_clarity_samples": clarity_samples}
    write(root / "qc/audio-measurements.json", report)
    envelope_path = root / "qc/duck-envelope.json"
    envelope = load(envelope_path, {}) or {}
    envelope["non_narration_unity_verified"] = all(item["within_tolerance"] for item in non_samples)
    envelope["verification_method"] = "qc/audio-measurements.json non_narration_samples"
    envelope["output_sha256"] = report["output_sha256"]
    write(envelope_path, envelope)
    print(json.dumps({"passed": passed, "non_narration_samples": len(non_samples),
                      "narration_samples": len(narration_samples)}, ensure_ascii=False))
    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    main()
