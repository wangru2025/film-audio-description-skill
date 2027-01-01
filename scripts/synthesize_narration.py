#!/usr/bin/env python3
"""Synthesize, trim, measure, and register narration cues for a project."""
import argparse
import asyncio
import json
import subprocess
from pathlib import Path

def load(path, default=None):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else default


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def rows(value, key):
    return value if isinstance(value, list) else value.get(key, []) if isinstance(value, dict) else []


def duration(path):
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        check=True, capture_output=True, text=True, encoding="utf-8",
    )
    return float(json.loads(result.stdout)["format"]["duration"])


def allowed_seconds(cue):
    slot = cue.get("available_slot") or {}
    if slot.get("id") and slot.get("start") is not None and slot.get("end") is not None:
        return float(slot["end"]) - float(cue["start"])
    return float(cue.get("review_duration", cue.get("duration", 0)))


async def synthesize_batch(items, voice, rate, output_dir, concurrency, force):
    try:
        import edge_tts
    except ImportError as exc:
        raise SystemExit(
            "Edge TTS is not installed. Run: python -m pip install -r requirements-local.txt"
        ) from exc
    semaphore = asyncio.Semaphore(concurrency)

    async def synthesize(item):
        cue = item["cue"]
        target = output_dir / f"{cue['id']}.rate{rate}.mp3"
        if target.is_file() and target.stat().st_size > 0 and not force:
            return target
        async with semaphore:
            last_error = None
            for attempt in range(3):
                try:
                    await edge_tts.Communicate(cue["text"], voice=voice, rate=f"+{rate}%").save(str(target))
                    if target.is_file() and target.stat().st_size > 0:
                        print(f"tts {cue['id']} +{rate}%", flush=True)
                        return target
                except Exception as error:  # network/provider errors are retried
                    last_error = error
                    await asyncio.sleep(1.5 * (attempt + 1))
            raise RuntimeError(f"TTS failed for {cue['id']}: {last_error}")

    return await asyncio.gather(*(synthesize(item) for item in items))


def trim_to_wav(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(source),
         "-af", "silenceremove=start_periods=1:start_duration=0.02:start_threshold=-50dB,"
                  "areverse,silenceremove=start_periods=1:start_duration=0.02:start_threshold=-50dB,areverse",
         "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le", str(target)],
        check=True,
    )


async def run(args):
    root = Path(args.project_dir).resolve()
    merged = load(root / "script/merged-draft.json", {}) or {}
    cues = rows(merged, "cues")
    if not cues:
        raise SystemExit("No cues in script/merged-draft.json")
    output_dir = root / "narration/cues"
    output_dir.mkdir(parents=True, exist_ok=True)
    pending = [{"cue": cue, "allowed": allowed_seconds(cue)} for cue in cues]
    accepted = {}
    attempts = []
    for rate in args.rates:
        if not pending:
            break
        media = await synthesize_batch(pending, args.voice, rate, output_dir, args.concurrency, args.force)
        retry = []
        for item, source in zip(pending, media):
            cue = item["cue"]
            wav = output_dir / f"{cue['id']}.rate{rate}.wav"
            trim_to_wav(source, wav)
            measured = duration(wav)
            attempts.append({"cue_id": cue["id"], "rate": f"+{rate}%", "duration": measured,
                             "allowed": item["allowed"], "accepted": measured <= item["allowed"] + args.tolerance})
            if measured <= item["allowed"] + args.tolerance:
                accepted[cue["id"]] = {"wav": wav, "duration": measured, "rate": rate}
            else:
                retry.append(item)
        pending = retry
    if pending:
        write(root / "qc/synthesis-report.json", {"schema_version": 1, "passed": False,
              "voice": args.voice, "attempts": attempts,
              "errors": [{"cue_id": item["cue"]["id"], "type": "does_not_fit_after_maximum_rate",
                          "allowed": item["allowed"]} for item in pending]})
        raise SystemExit("One or more cues do not fit after the maximum configured rate")
    rendered = []
    for cue in cues:
        item = dict(cue)
        result = accepted[cue["id"]]
        item.update({"audio_path": result["wav"].relative_to(root).as_posix(),
                     "measured_duration": round(result["duration"], 6),
                     "duration": round(result["duration"], 6),
                     "audible_start": float(cue["start"]),
                     "audible_end": round(float(cue["start"]) + result["duration"], 6),
                     "voice": args.voice, "rate": f"+{result['rate']}%"})
        rendered.append(item)
    for directory in sorted((root / "segments").glob("segment-*")):
        path = directory / "draft-cues.json"
        data = load(path, {}) or {}
        updated = {cue["id"]: cue for cue in rendered}
        data["cues"] = [updated.get(cue.get("id"), cue) for cue in rows(data, "cues")]
        write(path, data)
    write(root / "narration/rendered-cues.json", {"schema_version": 1,
          "script_version": merged.get("script_version"), "voice": args.voice, "cues": rendered})
    report = {"schema_version": 1, "passed": True, "voice": args.voice, "cue_count": len(rendered),
              "attempts": attempts, "rate_counts": {f"+{rate}%": sum(1 for cue in rendered if cue["rate"] == f"+{rate}%")
                                                       for rate in args.rates}}
    write(root / "qc/synthesis-report.json", report)
    project_path = root / "project.json"
    project = load(project_path, {}) or {}
    project["stage"] = "narration_generated"
    write(project_path, project)
    print(json.dumps({"cues": len(rendered), "voice": args.voice, "rate_counts": report["rate_counts"]}, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description="Synthesize and measure narration cues.")
    parser.add_argument("project_dir")
    parser.add_argument("--voice", default="zh-CN-XiaoyiNeural")
    parser.add_argument("--rates", type=int, nargs="+", default=[20, 30, 40])
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--tolerance", type=float, default=0.05)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
