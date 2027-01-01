#!/usr/bin/env python3
"""Optional speaker-turn analysis using local pyannote.audio when installed."""
import argparse
import json
import wave
from pathlib import Path


def load_waveform(path):
    import torch
    with wave.open(str(path), "rb") as stream:
        if stream.getframerate() != 16000 or stream.getnchannels() != 1 or stream.getsampwidth() != 2:
            raise SystemExit("Speaker analysis audio must be 16 kHz mono 16-bit PCM")
        payload = stream.readframes(stream.getnframes())
    waveform = torch.frombuffer(bytearray(payload), dtype=torch.int16).to(torch.float32) / 32768.0
    return {"waveform": waveform.unsqueeze(0), "sample_rate": 16000}


def main():
    parser = argparse.ArgumentParser(description="Run optional local pyannote speaker diarization.")
    parser.add_argument("project_dir")
    parser.add_argument("--audio", help="Audio file; defaults to media/analysis.wav")
    parser.add_argument("--model", default="pyannote/speaker-diarization-community-1")
    parser.add_argument("--output")
    args = parser.parse_args()
    try:
        import torch
        from pyannote.audio import Pipeline
    except ImportError as exc:
        raise SystemExit("pyannote.audio is not installed. Install the optional backend and authorize the Hugging Face model before running speaker analysis.") from exc
    root = Path(args.project_dir).resolve()
    audio = Path(args.audio).resolve() if args.audio else root / "media/analysis.wav"
    if not audio.is_file():
        raise SystemExit(f"Audio missing: {audio}")
    try:
        pipeline = Pipeline.from_pretrained(args.model)
    except Exception as exc:
        if exc.__class__.__name__ in ("GatedRepoError", "RepositoryNotFoundError") or "gated repo" in str(exc).lower():
            raise SystemExit(
                f"Hugging Face login is configured, but the account cannot download {args.model}. "
                "Open that model page, accept/request its access conditions, then run this command again."
            ) from exc
        raise
    if torch.cuda.is_available():
        pipeline.to(torch.device("cuda"))
    # Passing decoded PCM avoids pyannote/torchcodec dependence on a matching FFmpeg DLL.
    diarization = pipeline(load_waveform(audio))
    events = []
    for index, (turn, _, speaker) in enumerate(diarization.itertracks(yield_label=True), 1):
        events.append({"id": f"turn-{index:05d}", "start": round(float(turn.start), 6),
                       "end": round(float(turn.end), 6), "speaker_id": str(speaker),
                       "overlap": False, "source_kind": "pyannote_diarization",
                       "speech_role": "speaker_turn", "protected": False,
                       "provenance": args.model})
    result = {"schema_version": 1, "model": args.model, "audio": str(audio), "events": events,
              "identity_policy": "anonymous_speaker_ids_only; bind to characters with film-local evidence"}
    target = Path(args.output).resolve() if args.output else root / "timeline/speaker-turns.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(target), "events": len(events), "model": args.model}, ensure_ascii=False))


if __name__ == "__main__":
    main()
