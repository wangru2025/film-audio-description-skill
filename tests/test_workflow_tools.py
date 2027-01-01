import json
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).parents[1]
def write(path, value): path.parent.mkdir(parents=True, exist_ok=True); path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
def module(name):
    path = SKILL / "scripts" / f"{name}.py"; spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec); spec.loader.exec_module(value); return value
PREPARE_SEGMENT = module("prepare_segment")
INCREMENTAL = module("audit_incremental_segment_review")

class WorkflowToolTests(unittest.TestCase):
    def test_retime_cue_synchronizes_all_copies_and_srt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); cue = {"id": "c1", "start": 10, "text": "人物抬手。",
                "duration": 2, "measured_duration": 1.5, "audible_start": 10, "audible_end": 11.5,
                "visual_event_time": 11, "temporal_displacement": -1}
            write(root / "project.json", {"script_version": 3, "stage": "script_review_waived",
                  "review_waived_script_version": 3, "approved_script_version": 3})
            write(root / "script/merged-draft.json", {"cues": [cue]})
            write(root / "segments/segment-001/draft-cues.json", {"cues": [cue]})
            write(root / "narration/rendered-cues.json", {"cues": [cue]})
            subprocess.run([sys.executable, str(SKILL / "scripts/retime_cue.py"), str(root), "c1", "12"], check=True)
            for relative in ("script/merged-draft.json", "segments/segment-001/draft-cues.json", "narration/rendered-cues.json"):
                actual = json.loads((root / relative).read_text(encoding="utf-8"))["cues"][0]
                self.assertEqual(actual["start"], 12); self.assertEqual(actual["temporal_displacement"], 1)
            rendered = json.loads((root / "narration/rendered-cues.json").read_text(encoding="utf-8"))["cues"][0]
            self.assertEqual(rendered["audible_end"], 13.5)
            self.assertIn("00:00:12,000", (root / "script/review.srt").read_text(encoding="utf-8-sig"))
            project = json.loads((root / "project.json").read_text(encoding="utf-8"))
            self.assertEqual(project["stage"], "script_drafted")
            self.assertIsNone(project["approved_script_version"]); self.assertIsNone(project["review_waived_script_version"])

    def test_long_film_next_segment_waits_for_current_cumulative_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); segment = root / "segments/segment-001"
            project = {"media_duration": 3600, "preferences": {"analysis": {"short_work_single_segment_max_minutes": 30}},
                       "workflow_overrides": []}
            write(root / "project.json", project)
            write(segment / "manifest.json", {"segment_id": "segment-001", "start": 0, "end": 600,
                  "status": "drafted", "formal": True})
            write(segment / "observations.json", {"observations": [{"id": "o1", "start": 0, "end": 600}]})
            write(segment / "draft-cues.json", {"cues": [{"id": "c1", "start": 100, "text": "人物进入房间。"}]})
            write(segment / "evidence-index-proposal.json", {"frames": [{"id": "e1"}]})
            write(segment / "bible-proposals.json", {"characters": [], "locations": [], "objects": [], "story_state": {}})
            write(root / "qc/density-plan.json", {"scenes": []})
            for name, value in (("characters", []), ("locations", []), ("objects", []), ("story-state", {})):
                write(root / f"bible/{name}.json", value)
            with self.assertRaises(SystemExit):
                PREPARE_SEGMENT.require_prior_incremental_reviews(root, project, "segment-002", 600)
            subprocess.run([sys.executable, str(SKILL / "scripts/prepare_incremental_segment_review.py"),
                            str(root), "segment-001", "--producer-id", "writer"], check=True)
            base = root / "qc/incremental-segment-reviews"
            submission = json.loads((base / "segment-001-submission-template.json").read_text(encoding="utf-8"))
            submission["reviewer"]["id"] = "reviewer"; submission["verdict"] = "pass"
            for check in submission["checks"].values():
                check.update({"checked": True, "assessment": "pass", "reason": "核对当前段和前文状态后通过",
                              "evidence_checked": ["segment-001:observations/cues"]})
            submission_path = base / "segment-001-submission.json"; write(submission_path, submission)
            subprocess.run([sys.executable, str(SKILL / "scripts/accept_incremental_segment_review.py"), str(root),
                            "segment-001", str(submission_path)], check=True)
            self.assertTrue(INCREMENTAL.audit(root, "segment-001")["passed"])
            PREPARE_SEGMENT.require_prior_incremental_reviews(root, project, "segment-002", 600)
            write(root / "bible/characters.json", [{"id": "c2", "canonical_name": "后段新人物"}])
            self.assertTrue(INCREMENTAL.audit(root, "segment-001")["passed"])
            PREPARE_SEGMENT.require_prior_incremental_reviews(root, project, "segment-002", 600)
            cues = json.loads((segment / "draft-cues.json").read_text(encoding="utf-8")); cues["cues"][0]["text"] = "人物离开房间。"
            write(segment / "draft-cues.json", cues)
            with self.assertRaises(SystemExit):
                PREPARE_SEGMENT.require_prior_incremental_reviews(root, project, "segment-002", 600)

if __name__ == "__main__": unittest.main()
