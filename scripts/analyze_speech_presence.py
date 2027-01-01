#!/usr/bin/env python3
"""Run local Silero VAD and write timeline/vad-events.json."""
import argparse
import json
import subprocess
import tempfile
import wave
from pathlib import Path


def read_pcm(path):
    with wave.open(str(path), "rb") as stream:
        if stream.getframerate() != 16000 or stream.getnchannels() != 1 or stream.getsampwidth() != 2:
            raise SystemExit("Analysis WAV must be 16 kHz mono 16-bit PCM")
        frames = stream.readframes(stream.getnframes())
    import torch
    return torch.frombuffer(bytearray(frames), dtype=torch.int16).to(torch.float32) / 32768.0


def merge_events(timestamps, gap=0.12):
    merged = []
    for item in timestamps:
        start = float(item["start"]); end = float(item["end"])
        if end <= start:
            continue
        if not merged or start > merged[-1]["end"] + gap:
            merged.append({"start": start, "end": end})
        else:
            merged[-1]["end"] = max(merged[-1]["end"], end)
    return merged


def extract_audio(source, target, ffmpeg="ffmpeg"):
    result = subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-i", str(source),
                             "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", "-y", str(target)],
                            check=False)
    if result.returncode != 0 or not target.is_file() or target.stat().st_size == 0:
        raise SystemExit("FFmpeg failed to create the 16 kHz mono analysis audio")


def main():
    parser = argparse.ArgumentParser(description="Run local Silero VAD for a film project.")
    parser.add_argument("project_dir")
    parser.add_argument("--source", help="Source media; defaults to project.json source_media")
    parser.add_argument("--audio", help="Existing 16 kHz mono PCM WAV")
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument("--min-speech-ms", type=int, default=180)
    parser.add_argument("--min-silence-ms", type=int, default=140)
    parser.add_argument("--pad-ms", type=int, default=120)
    parser.add_argument("--output")
    args = parser.parse_args()
    from silero_vad import get_speech_timestamps, load_silero_vad
    root = Path(args.project_dir).resolve()
    project = json.loads((root / "project.json").read_text(encoding="utf-8-sig")) if (root / "project.json").is_file() else {}
    source = Path(args.source or project.get("source_media", "")).resolve()
    with tempfile.TemporaryDirectory() as temp:
        audio = Path(args.audio).resolve() if args.audio else Path(temp) / "analysis.wav"
        if not args.audio:
            if not source.is_file():
                raise SystemExit(f"Source media missing: {source}")
            extract_audio(source, audio)
        samples = read_pcm(audio)
        model = load_silero_vad()
        timestamps = get_speech_timestamps(samples, model, threshold=args.threshold, sampling_rate=16000,
                                            min_speech_duration_ms=args.min_speech_ms,
                                            min_silence_duration_ms=args.min_silence_ms,
                                            speech_pad_ms=args.pad_ms, return_seconds=True)
    events = []
    for index, item in enumerate(merge_events(timestamps), 1):
        events.append({"id": f"vad-{index:05d}", "start": round(item["start"], 6), "end": round(item["end"], 6),
                       "speech": True, "source_kind": "vad_speech", "speech_role": "speech_presence",
                       "confidence": None, "provenance": "Silero VAD local inference",
                       "model": "silero-vad", "threshold": args.threshold})
    result = {"schema_version": 1, "events": events,
              "audio": {"sample_rate": 16000, "channels": 1, "source": str(args.audio or source)},
              "parameters": {"threshold": args.threshold, "min_speech_ms": args.min_speech_ms,
                             "min_silence_ms": args.min_silence_ms, "pad_ms": args.pad_ms}}
    target = Path(args.output).resolve() if args.output else root / "timeline/vad-events.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(target), "events": len(events), "model": "silero-vad"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
