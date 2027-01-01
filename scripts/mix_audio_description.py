#!/usr/bin/env python3
"""Mix a narration master into source media with narration-bounded ducking."""
import argparse
import hashlib
import json
import os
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


def escaped(value):
    return f"{float(value):.6f}"


def gain_curve(start, end, gain, attack, release):
    """FFmpeg expression: unity at/outside bounds, smooth duck only inside them."""
    duration = end - start
    attack = min(max(0.001, attack), duration / 2)
    release = min(max(0.001, release), duration / 2)
    s, e, g = escaped(start), escaped(end), escaped(gain)
    a_end, r_start = escaped(start + attack), escaped(end - release)
    attack_part = f"clip(({a_end}-t)/{escaped(attack)}\,0\,1)"
    release_part = f"clip((t-{r_start})/{escaped(release)}\,0\,1)"
    inside = f"{g}+(1-{g})*max({attack_part}\,{release_part})"
    return f"if(between(t\,{s}\,{e})\,{inside}\,1)"


def build_filter(cues, gain, attack, release, narration_gain):
    chain = "[0:a]"
    for index, cue in enumerate(cues):
        label = f"duck{index}"
        expression = gain_curve(float(cue["audible_start"]), float(cue["audible_end"]),
                                gain, attack, release)
        chain += f"volume='{expression}':eval=frame[{label}];[{label}]"
    chain += "anull[srcduck];"
    chain += f"[1:a]volume={float(narration_gain):.6f}[narr];"
    chain += "[srcduck][narr]amix=inputs=2:duration=first:normalize=0[mixed]"
    return chain


def probe(path):
    result = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                             "format=duration:stream=codec_type", "-of", "json", str(path)],
                            check=True, capture_output=True, text=True, encoding="utf-8")
    return json.loads(result.stdout)


STANDARD_AUDIO = {
    "mp3": ("libmp3lame", ["-b:a", "192k"]),
    "wav": ("pcm_s16le", []),
    "flac": ("flac", []),
    "m4a": ("aac", ["-b:a", "192k"]),
    "ogg": ("libopus", ["-b:a", "160k"]),
}
STANDARD_VIDEO = {"mp4", "mkv", "mov", "webm"}


def delivery_settings(project, output, audio_bitrate):
    configured = ((project.get("preferences") or {}).get("final_delivery") or {})
    extension = output.suffix.lower().lstrip(".")
    kind = str(configured.get("kind") or ("audio" if extension in STANDARD_AUDIO else "video")).lower()
    expected = str(configured.get("format") or extension).lower().lstrip(".")
    if kind not in ("video", "audio"):
        raise SystemExit("preferences.final_delivery.kind must be video or audio")
    if not extension or extension != expected:
        raise SystemExit(f"Output extension .{extension or '<none>'} does not match configured format .{expected}")
    if kind == "audio":
        if extension in STANDARD_AUDIO:
            codec, options = STANDARD_AUDIO[extension]
        else:
            codec = configured.get("audio_codec")
            options = configured.get("audio_options") or []
            if not codec:
                raise SystemExit("Custom audio format requires preferences.final_delivery.audio_codec")
        return {"kind": kind, "format": extension, "audio_codec": codec,
                "maps": ["-map", "[mixed]"], "codecs": ["-c:a", str(codec), *map(str, options)]}
    if extension not in STANDARD_VIDEO and not configured.get("video_codec"):
        raise SystemExit("Custom video format requires preferences.final_delivery.video_codec")
    video_codec = str(configured.get("video_codec") or ("libvpx-vp9" if extension == "webm" else "copy"))
    audio_codec = str(configured.get("audio_codec") or ("libopus" if extension == "webm" else "aac"))
    audio_options = configured.get("audio_options") or ["-b:a", audio_bitrate]
    return {"kind": kind, "format": extension, "audio_codec": audio_codec,
            "video_codec": video_codec, "maps": ["-map", "0:v:0", "-map", "[mixed]"],
            "codecs": ["-c:v", video_codec, "-c:a", audio_codec, *map(str, audio_options)]}


def main():
    parser = argparse.ArgumentParser(description="Render the final narration mix with source unity outside narration.")
    parser.add_argument("project_dir")
    parser.add_argument("output")
    parser.add_argument("--duck-gain", type=float)
    parser.add_argument("--narration-gain", type=float, default=1.0)
    parser.add_argument("--audio-bitrate", default="192k")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    root = Path(args.project_dir).resolve()
    output = Path(args.output).resolve()
    project_path = root / "project.json"
    project = load(project_path, {}) or {}
    source = Path(project["source_media"]).resolve()
    narration = root / "narration/narration-master.wav"
    rendered_path = root / "narration/rendered-cues.json"
    rendered = load(rendered_path, {}) or {}
    cues = sorted(rendered.get("cues", []), key=lambda cue: float(cue["audible_start"]))
    if not source.is_file() or not narration.is_file() or not cues:
        raise SystemExit("Source media, narration master, and rendered cues are required")
    if output.exists() and not args.force:
        raise SystemExit(f"Refusing to overwrite existing output without --force: {output}")
    duck = (project.get("preferences") or {}).get("ducking") or {}
    gain = args.duck_gain if args.duck_gain is not None else float(duck.get("gain", 0.6))
    if not 0 < gain <= 1 or args.narration_gain <= 0:
        raise SystemExit("--duck-gain must be in (0, 1] and --narration-gain must be positive")
    attack = float(duck.get("attack_ms", 300)) / 1000
    release = float(duck.get("release_ms", 650)) / 1000
    filters = build_filter(cues, gain, attack, release, args.narration_gain)
    delivery = delivery_settings(project, output, args.audio_bitrate)
    output.parent.mkdir(parents=True, exist_ok=True)
    partial = output.with_name(output.stem + ".partial" + output.suffix)
    if partial.exists():
        partial.unlink()
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
               "-i", str(source), "-i", str(narration), "-filter_complex", filters,
               *delivery["maps"], *delivery["codecs"], "-shortest", str(partial)]
    subprocess.run(command, check=True)
    facts = probe(partial)
    stream_types = {stream.get("codec_type") for stream in facts.get("streams", [])}
    required_streams = {"audio", "video"} if delivery["kind"] == "video" else {"audio"}
    if partial.stat().st_size == 0 or not required_streams.issubset(stream_types):
        raise RuntimeError(f"Partial render lacks required {delivery['kind']} streams")
    if delivery["kind"] == "audio" and "video" in stream_types:
        raise RuntimeError("Audio-only render unexpectedly contains video")
    os.replace(partial, output)
    entries = []
    for cue in cues:
        start, end = float(cue["audible_start"]), float(cue["audible_end"])
        entries.append({"cue_id": cue["id"], "duck_start": start,
                        "narration_audible_start": start, "narration_audible_end": end,
                        "duck_end": end, "unity_restored_at": end,
                        "outside_narration_gain": 1.0, "duck_gain": gain})
    envelope = {"schema_version": 2, "attack_ms": attack * 1000,
                "release_ms": release * 1000, "duck_only_during_narration": True,
                "outside_narration_gain": 1.0,
                "envelope_model": "Per-cue time expression; attack and release are contained inside the audible narration interval.",
                "entries": entries, "output_sha256": digest(output)}
    write(root / "qc/duck-envelope.json", envelope)
    report = {"schema_version": 1, "source_sha256": digest(source),
              "narration_sha256": digest(narration), "rendered_cues_sha256": digest(rendered_path),
              "output_sha256": digest(output), "output_path": str(output),
              "delivery": delivery, "duck_gain": gain,
              "narration_gain": args.narration_gain, "ffmpeg_command": command}
    write(root / "qc/mix-report.json", report)
    project["stage"] = "mixed"
    project["final_output"] = str(output)
    project["final_delivery"] = {key: delivery[key] for key in ("kind", "format", "audio_codec") if key in delivery}
    write(project_path, project)
    print(json.dumps({"output": str(output), "cues": len(cues), "output_sha256": report["output_sha256"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
