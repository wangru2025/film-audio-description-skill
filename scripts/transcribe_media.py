#!/usr/bin/env python3
"""Transcribe media directly to a durable project timeline with Faster-Whisper."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Transcribe project media with durable incremental output.")
    parser.add_argument("project_dir"); parser.add_argument("--source")
    parser.add_argument("--model", default="small"); parser.add_argument("--language", default="zh")
    parser.add_argument("--device", default="cpu"); parser.add_argument("--compute-type", default="int8")
    parser.add_argument("--output")
    args = parser.parse_args(); root = Path(args.project_dir).resolve()
    project = json.loads((root / "project.json").read_text(encoding="utf-8-sig"))
    source = Path(args.source or project.get("source_media", "")).resolve()
    if not source.is_file(): raise SystemExit(f"Source media missing: {source}")
    target = Path(args.output).resolve() if args.output else root / "timeline/transcript.json"
    partial = target.with_suffix(target.suffix + ".partial")
    from faster_whisper import WhisperModel
    model = WhisperModel(args.model, device=args.device, compute_type=args.compute_type)
    segments, info = model.transcribe(str(source), language=args.language, vad_filter=False, word_timestamps=True)
    rows = []
    for index, segment in enumerate(segments, 1):
        item = {"id": f"asr-{index:05d}", "start": round(float(segment.start), 6),
                "end": round(float(segment.end), 6), "text": segment.text.strip(),
                "avg_logprob": getattr(segment, "avg_logprob", None),
                "no_speech_prob": getattr(segment, "no_speech_prob", None),
                "words": [{"start": word.start, "end": word.end, "word": word.word,
                           "probability": word.probability} for word in (segment.words or [])]}
        rows.append(item)
        write(partial, {"schema_version": 1, "status": "running", "source": str(source),
              "model": args.model, "language": info.language, "segments": rows,
              "updated_at": datetime.now(timezone.utc).isoformat()})
        print(json.dumps({"segment": index, "end": item["end"]}, ensure_ascii=False), flush=True)
    result = {"schema_version": 1, "status": "complete", "source": str(source),
              "model": args.model, "language": info.language,
              "language_probability": info.language_probability, "segments": rows}
    write(target, result)
    if partial.exists(): partial.unlink()
    print(json.dumps({"output": str(target), "segments": len(rows), "language": info.language}, ensure_ascii=False))


if __name__ == "__main__": main()
