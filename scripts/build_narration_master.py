#!/usr/bin/env python3
"""Build a full-duration narration master and narration-gated duck envelope."""
import argparse
import json
import wave
from pathlib import Path


def load(path, default=None):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else default


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def silence(stream, frames, block_frames=48000):
    block = b"\x00\x00" * min(block_frames, max(0, frames))
    while frames > 0:
        count = min(frames, block_frames)
        stream.writeframesraw(block[:count * 2])
        frames -= count


def main():
    parser = argparse.ArgumentParser(description="Build narration master and duck envelope.")
    parser.add_argument("project_dir")
    parser.add_argument("--sample-rate", type=int, default=48000)
    args = parser.parse_args()
    root = Path(args.project_dir).resolve()
    project = load(root / "project.json", {}) or {}
    rendered = load(root / "narration/rendered-cues.json", {}) or {}
    cues = sorted(rendered.get("cues", []), key=lambda cue: float(cue["audible_start"]))
    duration = float(project.get("media_duration"))
    target = root / "narration/narration-master.wav"
    cursor = 0
    with wave.open(str(target), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(args.sample_rate)
        for cue in cues:
            start = round(float(cue["audible_start"]) * args.sample_rate)
            if start < cursor:
                raise SystemExit(f"Narration overlap before {cue['id']}")
            silence(output, start - cursor)
            audio = root / cue["audio_path"]
            with wave.open(str(audio), "rb") as source:
                if (source.getnchannels(), source.getsampwidth(), source.getframerate()) != (1, 2, args.sample_rate):
                    raise SystemExit(f"Unexpected cue format: {audio}")
                frames = source.getnframes()
                output.writeframesraw(source.readframes(frames))
            cursor = start + frames
        total = round(duration * args.sample_rate)
        if cursor > total:
            raise SystemExit("Narration extends beyond source duration")
        silence(output, total - cursor)
    duck = project.get("preferences", {}).get("ducking", {})
    attack = float(duck.get("attack_ms", 300)) / 1000
    entries = []
    for cue in cues:
        audible_start = float(cue["audible_start"])
        audible_end = float(cue["audible_end"])
        entries.append({"cue_id": cue["id"], "duck_start": audible_start,
                        "narration_audible_start": audible_start, "narration_audible_end": audible_end,
                        "duck_end": audible_end,
                        "unity_restored_at": audible_end,
                        "outside_narration_gain": 1.0,
                        "attack_behavior": "planned ramp contained inside narration; actual envelope is recorded by the mixer"})
    write(root / "qc/duck-envelope.json", {"schema_version": 1, "status": "planned_not_rendered",
          "attack_ms": attack * 1000, "duck_only_during_narration": True,
          "envelope_model": "Planning artifact only; mix_audio_description.py records the actual render envelope.",
          "entries": entries})
    print(json.dumps({"output": str(target), "duration": duration, "cues": len(cues)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
