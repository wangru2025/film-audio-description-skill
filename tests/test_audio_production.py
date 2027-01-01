import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path


SKILL = Path(__file__).parents[1]


def module(name):
    path = SKILL / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


MIX = module("mix_audio_description")
MEASURE = module("measure_mix_audio")
FINAL = module("build_final_report")


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


class AudioProductionTests(unittest.TestCase):
    def test_expected_narration_margin_accounts_for_duck_and_narration_gain(self):
        margin = MEASURE.expected_narration_margin_db(-20.0, -20.0, 0.5, 1.0)
        self.assertAlmostEqual(margin, 6.0206, places=3)
        boosted = MEASURE.expected_narration_margin_db(-20.0, -20.0, 0.5, 2.0)
        self.assertAlmostEqual(boosted, 12.0412, places=3)
        with self.assertRaises(ValueError):
            MEASURE.expected_narration_margin_db(-20.0, -20.0, 0.0, 1.0)

    def test_gain_curve_is_unity_outside_narration(self):
        expression = MIX.gain_curve(10, 13, 0.6, 0.3, 0.65)
        self.assertIn("between(t\,10.000000\,13.000000)", expression)
        self.assertTrue(expression.endswith("\,1)"))

    def test_measurement_uses_platform_null_device(self):
        commands = []
        class Result:
            returncode = 0
            stderr = "mean_volume: -20.0 dB\nmax_volume: -1.0 dB"
        original = MEASURE.subprocess.run
        try:
            MEASURE.subprocess.run = lambda command, **kwargs: commands.append(command) or Result()
            MEASURE.volume(Path("sample.wav"), 0, 1)
        finally:
            MEASURE.subprocess.run = original
        self.assertEqual(commands[0][-1], os.devnull)

    def test_listening_waiver_must_match_current_output_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); output = root / "final.mp4"; output.write_bytes(b"current")
            write(root / "project.json", {"final_output": str(output),
                  "workflow_overrides": ["qc/workflow-overrides/listening.json"]})
            import hashlib
            waiver = {"status": "active", "scopes": ["listening_review"],
                      "output_path": str(output), "output_sha256": hashlib.sha256(b"current").hexdigest()}
            write(root / "qc/workflow-overrides/listening.json", waiver)
            project = json.loads((root / "project.json").read_text(encoding="utf-8"))
            self.assertEqual(FINAL.listening_closed(root, project, None)["kind"], "explicit_hash_bound_waiver")
            output.write_bytes(b"changed")
            self.assertIsNone(FINAL.listening_closed(root, project, None))

    def test_mixer_renders_video_and_audio_only_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.mp4"
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                            "-f", "lavfi", "-i", "color=c=black:s=160x90:d=5",
                            "-f", "lavfi", "-i", "sine=frequency=440:duration=5",
                            "-c:v", "libx264", "-c:a", "aac", "-shortest", str(source)], check=True)
            narration = root / "narration/narration-master.wav"
            narration.parent.mkdir(parents=True)
            rate = 48000
            with wave.open(str(narration), "wb") as output:
                output.setparams((1, 2, rate, 0, "NONE", "not compressed"))
                frames = bytearray()
                for index in range(5 * rate):
                    value = 5000 if rate <= index < 2 * rate else 0
                    frames.extend(int(value).to_bytes(2, "little", signed=True))
                output.writeframes(frames)
            write(root / "project.json", {"source_media": str(source), "media_duration": 5,
                  "stage": "narration_generated", "preferences": {"ducking": {"gain": .6,
                  "attack_ms": 100, "release_ms": 100}}})
            write(root / "narration/rendered-cues.json", {"cues": [{"id": "c1",
                  "audible_start": 1, "audible_end": 2}]})
            target = root / "output/final.mp4"
            subprocess.run([sys.executable, str(SKILL / "scripts/mix_audio_description.py"),
                            str(root), str(target)], check=True)
            self.assertTrue(target.is_file())
            envelope = json.loads((root / "qc/duck-envelope.json").read_text(encoding="utf-8"))
            self.assertEqual(envelope["entries"][0]["unity_restored_at"], 2.0)
            self.assertEqual(envelope["outside_narration_gain"], 1.0)
            project = json.loads((root / "project.json").read_text(encoding="utf-8"))
            self.assertEqual(project["stage"], "mixed")
            self.assertFalse(any(target.parent.glob("*.partial.*")))
            project["preferences"]["final_delivery"] = {"kind": "audio", "format": "mp3"}
            write(root / "project.json", project)
            audio_target = root / "output/final.mp3"
            subprocess.run([sys.executable, str(SKILL / "scripts/mix_audio_description.py"),
                            str(root), str(audio_target)], check=True)
            facts = MIX.probe(audio_target)
            stream_types = {item.get("codec_type") for item in facts.get("streams", [])}
            self.assertEqual(stream_types, {"audio"})
            mix_report = json.loads((root / "qc/mix-report.json").read_text(encoding="utf-8"))
            self.assertEqual(mix_report["delivery"]["kind"], "audio")
            self.assertEqual(mix_report["delivery"]["audio_codec"], "libmp3lame")

    def test_delivery_rejects_extension_mismatch_and_unsafe_custom_defaults(self):
        project = {"preferences": {"final_delivery": {"kind": "audio", "format": "mp3"}}}
        with self.assertRaises(SystemExit):
            MIX.delivery_settings(project, Path("final.wav"), "192k")
        custom = {"preferences": {"final_delivery": {"kind": "audio", "format": "xyz"}}}
        with self.assertRaises(SystemExit):
            MIX.delivery_settings(custom, Path("final.xyz"), "192k")


if __name__ == "__main__":
    unittest.main()
