import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

SKILL = Path(__file__).parents[1]
PREPARE_SPEC = importlib.util.spec_from_file_location("prepare_segment", SKILL / "scripts/prepare_segment.py")
PREPARE = importlib.util.module_from_spec(PREPARE_SPEC)
PREPARE_SPEC.loader.exec_module(PREPARE)

def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")

class SegmentToolTests(unittest.TestCase):
    def test_prepare_clamps_container_end_to_safe_video_frame(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); media = root / "movie.mp4"; media.write_bytes(b"movie")
            write(root / "project.json", {"source_media": str(media), "preferences": {}})
            write(root / "media/probe.json", {"duration_seconds": 10.0, "streams": [
                  {"type": "video", "duration_seconds": 9.9, "rate": "25/1"},
                  {"type": "audio", "duration_seconds": 10.0}]})
            write(root / "timeline/scenes.json", {"scenes": [{"id": "s1", "start": 0, "end": 10}]})
            for name, value in (("characters", []), ("locations", []), ("objects", []), ("story-state", {})):
                write(root / f"bible/{name}.json", value)
            evidence = root / "segments/segment-001/evidence"; evidence.mkdir(parents=True)
            for index, millis in enumerate((0, 5000, 9850), 1):
                (evidence / f"frame-{index:04d}-{millis:010d}ms.jpg").write_bytes(f"frame-{index}".encode())
            subprocess.run([sys.executable, str(SKILL / "scripts/prepare_segment.py"), str(root), "segment-001",
                            "--start", "0", "--end", "10", "--max-gap", "20", "--reuse-evidence"], check=True)
            package = json.loads((root / "segments/segment-001/work-package.json").read_text(encoding="utf-8"))
            self.assertAlmostEqual(package["safe_video_last_timestamp"], 9.85, places=3)
            self.assertAlmostEqual(package["evidence"][-1]["timestamp"], 9.85, places=3)
            self.assertAlmostEqual(package["evidence"][-1]["requested_timestamp"], 9.95, places=3)
            self.assertEqual(package["evidence_timing_adjustments"][0]["evidence_id"], "segment-001-ev-0003")
            self.assertEqual(package["evidence_timing_adjustments"][0]["reason"], "video_duration_clamp")
            self.assertEqual(package["analysis_mode"], "whole_film_short_work")

    def test_extract_frame_retries_backward_when_first_seek_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "frame.jpg"; attempts = []
            def fake_run(command, check=False):
                timestamp = float(command[command.index("-ss") + 1]); attempts.append(timestamp)
                if len(attempts) == 2:
                    target.write_bytes(b"jpeg")
                    return SimpleNamespace(returncode=0)
                return SimpleNamespace(returncode=1)
            with mock.patch.object(PREPARE.subprocess, "run", side_effect=fake_run):
                actual = PREPARE.extract_frame("ffmpeg", Path("movie.mp4"), target, 10.0, floor=9.0)
            self.assertEqual(attempts[:2], [10.0, 9.95])
            self.assertEqual(actual, 9.95)

    def test_prepare_packages_existing_evidence_and_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); media = root / "movie.mp4"; media.write_bytes(b"movie")
            write(root / "project.json", {"source_media": str(media), "preferences": {"density": "medium"}})
            write(root / "timeline/scenes.json", {"scenes": [{"id": "s1", "start": 0, "end": 10}]})
            write(root / "timeline/transcript.json", {"segments": [{"id": 1, "start": 3, "end": 4, "text": "对白"}]})
            for name, value in (("characters", []), ("locations", []), ("objects", []), ("story-state", {})):
                write(root / f"bible/{name}.json", value)
            evidence = root / "segments/segment-001/evidence"
            evidence.mkdir(parents=True)
            # start, midpoint, and near-end timestamps chosen by the packager
            for index, millis in enumerate((0, 5000, 9950), 1):
                (evidence / f"frame-{index:04d}-{millis:010d}ms.jpg").write_bytes(f"frame-{index}".encode())
            subprocess.run([sys.executable, str(SKILL / "scripts/prepare_segment.py"), str(root), "segment-001",
                "--start", "0", "--end", "10", "--max-gap", "20", "--reuse-evidence"], check=True)
            package = json.loads((root / "segments/segment-001/work-package.json").read_text(encoding="utf-8"))
            self.assertEqual(package["shots"][0]["id"], "s1")
            self.assertEqual(package["transcript_context"][0]["text"], "对白")
            self.assertEqual(len(package["evidence"]), 3)
            self.assertEqual(package["dialogue_source"], "raw_asr_fallback")
            self.assertTrue(package["candidate_slots"])
            self.assertIn("existing_cues", package)
            self.assertTrue((root / "segments/segment-001/analysis-input.json").is_file())

    def test_force_refresh_preserves_existing_evidence_ids_when_adding_timestamp(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); media = root / "movie.mp4"; media.write_bytes(b"movie")
            write(root / "project.json", {"source_media": str(media), "preferences": {}})
            write(root / "timeline/scenes.json", {"scenes": [{"id": "s1", "start": 0, "end": 10}]})
            for name, value in (("characters", []), ("locations", []), ("objects", []), ("story-state", {})):
                write(root / f"bible/{name}.json", value)
            segment = root / "segments/segment-001"; evidence = segment / "evidence"; evidence.mkdir(parents=True)
            old = [{"id": "segment-001-ev-0001", "timestamp": 0, "path": "segments/segment-001/evidence/frame-0001-0000000000ms.jpg"},
                   {"id": "segment-001-ev-0002", "timestamp": 5, "path": "segments/segment-001/evidence/frame-0002-0000005000ms.jpg"},
                   {"id": "segment-001-ev-0003", "timestamp": 9.95, "path": "segments/segment-001/evidence/frame-0003-0000009950ms.jpg"}]
            for item in old: (root / item["path"]).write_bytes(item["id"].encode())
            write(segment / "work-package.json", {"evidence": old})
            def fake_extract(ffmpeg, source, target, timestamp, floor=0):
                target.write_bytes(str(timestamp).encode()); return timestamp
            with mock.patch.object(PREPARE, "extract_frame", side_effect=fake_extract):
                with mock.patch.object(sys, "argv", ["prepare_segment.py", str(root), "segment-001",
                     "--start", "0", "--end", "10", "--max-gap", "20", "--timestamp", "2.5", "--force"]):
                    PREPARE.main()
            package = json.loads((segment / "work-package.json").read_text(encoding="utf-8"))
            by_time = {round(float(item.get("requested_timestamp", item["timestamp"])), 2): item["id"] for item in package["evidence"]}
            self.assertEqual(by_time[0.0], "segment-001-ev-0001")
            self.assertEqual(by_time[5.0], "segment-001-ev-0002")
            self.assertEqual(by_time[9.95], "segment-001-ev-0003")
            self.assertEqual(by_time[2.5], "segment-001-ev-0004")

    def test_finalize_expands_compact_analysis_and_computes_overlap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); segment = root / "segments/segment-001"
            write(segment / "work-package.json", {"segment_id": "segment-001", "start": 0, "end": 60,
                "overlap_before": 0, "overlap_after": 20, "shots": [{"id": "s1"}],
                "evidence": [{"id": "ev-1", "timestamp": 10, "path": "x.jpg", "sha256": "x", "source_media_id": "m"}],
                "transcript_context": [{"id": 7, "start": 11, "end": 13, "text": "对白"}]})
            write(segment / "analysis-input.json", {"segment_id": "segment-001", "observations": [{
                "local_id": "o1", "evidence_ids": ["ev-1"], "subject": "女人", "action": "关门",
                "location": "走廊", "confidence": .9, "subject_character_ids": ["c1"]}],
                "cues": [{"observation_ref": "o1", "text": "女人关门。", "start": 10, "review_duration": 3,
                          "visual_beat_id": "beat-door-closes", "reason": "对白未说明女人亲手关门",
                          "added_value": "明确关门者和动作", "soundtrack_gap": "只有关门声，无法判断执行者",
                          "atomic_facts": [{"role": "subject", "text": "女人", "priority": "required"},
                                           {"role": "action", "text": "关门", "priority": "required"}],
                          "placement_attempts": [{"kind": "move", "result": "no nearby verified gap"}]}],
                "bible_proposals": {"characters": [], "locations": [], "objects": [], "story_state": {}}})
            subprocess.run([sys.executable, str(SKILL / "scripts/finalize_segment.py"), str(root), "segment-001"], check=True)
            cues = json.loads((segment / "draft-cues.json").read_text(encoding="utf-8"))["cues"]
            self.assertEqual(cues[0]["computed_dialogue_overlaps"], ["7"])
            self.assertEqual(cues[0]["dialogue_overlap_status"], "detected_unreviewed")
            self.assertEqual(cues[0]["overlap_permission"], "pending_review")
            self.assertTrue(cues[0]["requires_user_review"])
            for name in ("manifest.json", "observations.json", "draft-cues.json", "evidence-index-proposal.json", "bible-proposals.json"):
                self.assertTrue((segment / name).is_file(), name)

if __name__ == "__main__":
    unittest.main()
