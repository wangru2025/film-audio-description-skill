import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL = Path(__file__).parents[1]


def module(name):
    path = SKILL / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


OVERLAP = module("audit_narration_overlap")
DENSITY = module("audit_density")
SPEECH = module("build_speech_presence")
DENSITY_REVIEW = module("audit_density_review")
VAD = module("analyze_speech_presence")


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


class DensityOverlapToolTests(unittest.TestCase):
    def test_required_scene_action_must_reach_spoken_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "timeline/scenes.json", {"scenes": [{"id": "fire", "start": 0, "end": 10}]})
            plan = {"scene_id": "fire", "status": "reviewed", "ordinary_story_value_review": {"status": "cue_required"},
                    "target_cues": {"min": 0, "max": 2}, "target_spoken_ratio": {"min": 0, "max": 1},
                    "max_unexplained_gap_seconds": 10, "required_visual_beats": []}
            cue = {"id": "c1", "start": 1, "duration": 3, "visual_beat_id": "return",
                   "text": "木生穿过走廊。", "added_value": "木生折回火场"}
            def issues():
                write(root / "qc/density-plan.json", {"scenes": [plan]})
                return {item["type"] for item in DENSITY.audit_density(root, [cue], True)["issues"]}
            self.assertIn("required_visual_beats_missing", issues())
            plan["required_visual_beats"] = [{"id": "return", "spoken_alternatives": ["折回", "又冲进"]}]
            self.assertIn("required_visual_beat_missing_from_text", issues())
            cue["text"] = "木生又冲进火里。"
            self.assertNotIn("required_visual_beat_missing_from_text", issues())

    def test_prohibited_overlap_cannot_be_relabelled_by_writer(self):
        event = {"id": "d", "start": 2, "end": 3, "verified": True}
        cue = {"id": "c", "start": 1, "duration": 2, "computed_dialogue_overlaps": ["d"],
               "dialogue_overlap_status": "resolved", "overlap_review": {"classification": "likely_asr_error",
               "verification_result": "claimed clear", "reason": "claimed clear", "decision": "keep",
               "evidence_sources_checked": ["asr"]}}
        self.assertFalse(OVERLAP.audit([cue], [event], dialogue_policy="prohibit")["passed"])
        self.assertTrue(OVERLAP.audit([cue], [event], dialogue_policy="limited")["passed"])

    def test_marked_effect_blocks_candidate_and_rendered_overrun(self):
        effect = {"id": "bell", "kind": "sound_effect", "protected": True, "start": 3, "end": 4}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "project.json", {"duration": 10})
            write(root / "timeline/subtitle-events.json", {"events": [effect]})
            subprocess.run([sys.executable, str(SKILL / "scripts/build_candidate_slots.py"), str(root)], check=True,
                           capture_output=True)
            slots = json.loads((root / "timeline/candidate-slots.json").read_text(encoding="utf-8"))["slots"]
            self.assertEqual([(v["start"], v["end"]) for v in slots], [(0, 2.8), (4.25, 10)])
        cue = {"id": "c", "start": 2, "duration": 0.8, "audible_start": 2, "audible_end": 3.15}
        self.assertTrue(OVERLAP.audit([cue], [], subtitles=[effect])["passed"])
        report = OVERLAP.audit([cue], [], rendered=True, subtitles=[effect])
        self.assertEqual([item["type"] for item in report["findings"]], ["protected_sound_overlap"])

    def test_raw_asr_intersection_needs_classification(self):
        cues = [{"id": "c1", "start": 10, "duration": 3, "text": "女人关门。",
                 "computed_dialogue_overlaps": ["asr-1"], "dialogue_overlap_status": "detected_unreviewed"}]
        events = [{"id": "asr-1", "start": 11, "end": 12, "provenance": "raw_asr"}]
        report = OVERLAP.audit(cues, events)
        self.assertFalse(report["passed"])
        self.assertIn("overlap_unclassified", {item["type"] for item in report["findings"]})

    def test_transcript_speech_fills_fragmented_dialogue_event_gap(self):
        cues = [{"id": "c1", "start": 38.1, "duration": 3, "text": "画面描述。",
                 "computed_dialogue_overlaps": [], "dialogue_overlap_status": "none"}]
        events = [{"id": "d1", "start": 37.38, "end": 37.82, "provenance": "asr"}]
        transcript = [{"start": 37.38, "end": 51.2, "text": "这是洛西第一次玩狗狗跳舞机"}]
        report = OVERLAP.audit(cues, events, transcript_segments=transcript)
        self.assertFalse(report["passed"])
        findings = {item["type"] for item in report["findings"]}
        self.assertIn("dialogue_overlap_declaration_mismatch", findings)
        self.assertIn("overlap_unclassified", findings)

    def test_transcript_speech_is_unresolved_until_verified(self):
        cues = [{"id": "c1", "start": 2, "duration": 2, "text": "画面描述。",
                 "computed_dialogue_overlaps": [], "dialogue_overlap_status": "none"}]
        report = OVERLAP.audit(cues, [], transcript_segments=[{"start": 1, "end": 5, "text": "原声旁白"}])
        classifications = {item["event_classifications"][0] for item in report["findings"] if item["type"] == "overlap_unclassified"}
        self.assertEqual(classifications, {"unresolved"})

    def test_likely_asr_error_can_keep_timing_with_evidence(self):
        cues = [{"id": "c1", "start": 10, "duration": 3, "text": "女人关门。",
                 "computed_dialogue_overlaps": ["asr-1"], "dialogue_overlap_status": "reviewed_keep",
                 "overlap_review": {"classification": "likely_asr_error", "decision": "keep",
                                    "reason": "试听只有关门声", "evidence_sources_checked": ["audio", "vad"],
                                    "verification_result": "no audible speech"}}]
        events = [{"id": "asr-1", "start": 11, "end": 12, "provenance": "raw_asr"}]
        self.assertTrue(OVERLAP.audit(cues, events)["passed"])

    def test_verified_translation_readout_may_cover_protected_dialogue(self):
        events = [{"id": "d1", "start": 10, "end": 14, "protected": True,
                   "language": "en", "language_kind": "foreign", "chinese_dub_present": False,
                   "provenance": "verified subtitle and listening"}]
        subtitles = [{"id": "s1", "start": 10, "end": 14, "text": "快离开这里！", "language": "zh-CN",
                      "kind": "simultaneous_translation", "source_dialogue_event_ids": ["d1"], "verified": True}]
        cue = {"id": "c1", "start": 10, "duration": 4, "text": "快离开这里！",
               "cue_kind": "translated_subtitle_readout", "computed_dialogue_overlaps": ["d1"],
               "dialogue_overlap_status": "resolved_translation_exception",
               "overlap_review": {"classification": "translated_subtitle_readout", "decision": "read_translation",
                                  "reason": "朗读已核对中文字幕", "evidence_sources_checked": ["audio", "subtitle"],
                                  "verification_result": "foreign speech linked to exact Chinese translation"},
               "translated_subtitle_exception": {"source_dialogue_event_ids": ["d1"], "subtitle_source_ids": ["s1"],
                                                  "source_language": "en", "target_language": "zh-CN",
                                                  "no_chinese_dub": True, "subtitle_verified": True}}
        self.assertTrue(OVERLAP.audit([cue], events, subtitles=subtitles)["passed"])
        self.assertTrue(OVERLAP.audit([cue], events, subtitles=subtitles, dialogue_policy="prohibit")["passed"])
        nearby = {"id": "s2", "start": 13, "end": 14, "kind": "dialogue", "verified": True}
        result = OVERLAP.audit([cue], events, subtitles=subtitles + [nearby], dialogue_policy="prohibit")
        self.assertIn("prohibited_dialogue_overlap", {item["type"] for item in result["findings"]})
        bad = dict(cue); bad["text"] = "他们应该赶快离开。"
        report = OVERLAP.audit([bad], events, subtitles=subtitles)
        self.assertIn("invalid_translated_subtitle_exception", {item["type"] for item in report["findings"]})

    def test_density_audit_rejects_duplicate_visual_beat(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "timeline/scenes.json", {"scenes": [{"id": "s1", "start": 0, "end": 60}]})
            write(root / "qc/density-plan.json", {"scenes": [{"scene_id": "s1", "profile": "mixed_narrative",
                  "target_cues": {"min": 0, "max": 4}, "target_spoken_ratio": {"min": 0, "max": .4},
                  "required_visual_beats": [], "status": "reviewed"}]})
            base = {"duration": 2, "reason": "明确谁拿走钥匙", "added_value": "交代物品去向",
                    "soundtrack_gap": "无对白说明", "observation_ids": []}
            cues = [dict(base, id="c1", start=10, text="女人拿走钥匙。", visual_beat_id="key-transfer"),
                    dict(base, id="c2", start=20, text="她把钥匙带走。", visual_beat_id="key-transfer")]
            report = DENSITY.audit_density(root, cues, require_reviewed_plan=True)
            self.assertIn("duplicate_visual_beat", {item["type"] for item in report["issues"]})

    def test_density_audit_rejects_unexplained_long_narration_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "timeline/scenes.json", {"scenes": [{"id": "s1", "start": 0, "end": 60}]})
            write(root / "qc/density-plan.json", {"scenes": [{"scene_id": "s1", "profile": "mixed_narrative",
                  "target_cues": {"min": 0, "max": 4}, "target_spoken_ratio": {"min": 0, "max": .4},
                  "max_unexplained_gap_seconds": 20, "required_visual_beats": [], "status": "reviewed"}]})
            cue = {"id": "c1", "start": 30, "duration": 2, "visual_beat_id": "beat-1",
                   "reason": "交代动作", "added_value": "说明动作", "soundtrack_gap": "声轨未说明",
                   "observation_ids": [], "text": "人物抬手。"}
            report = DENSITY.audit_density(root, [cue], require_reviewed_plan=True)
            self.assertIn("unexplained_narration_gap", {item["type"] for item in report["issues"]})

    def test_workflow_override_binds_current_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "project.json", {"stage": "awaiting_user_review", "script_version": 3,
                                           "workflow_overrides": []})
            write(root / "script/merged-draft.json", {"script_version": 3, "cues": []})
            subprocess.run([sys.executable, str(SKILL / "scripts/record_workflow_override.py"), str(root),
                            "--scope", "final_script_review", "--scope", "pre_synthesis_approval",
                            "--user-message-ref", "turn-user-7", "--verbatim", "不要暂停找我审稿，直接做完",
                            "--bind-current-script"], check=True)
            project = json.loads((root / "project.json").read_text(encoding="utf-8"))
            self.assertEqual(project["stage"], "script_review_waived")
            record = json.loads((root / project["workflow_overrides"][0]).read_text(encoding="utf-8"))
            self.assertEqual(record["script_version"], 3)
            self.assertTrue(record["script_sha256"])
            self.assertEqual(record["verbatim_user_instruction"], "不要暂停找我审稿，直接做完")

    def test_two_override_records_in_same_second_do_not_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "project.json", {"stage": "initialized", "workflow_overrides": []})
            base = [sys.executable, str(SKILL / "scripts/record_workflow_override.py"), str(root),
                    "--user-message-ref", "turn-user-1", "--verbatim", "跳过审稿直接制作"]
            subprocess.run([*base, "--scope", "final_script_review"], check=True)
            subprocess.run([*base, "--scope", "pre_synthesis_approval"], check=True)
            project = json.loads((root / "project.json").read_text(encoding="utf-8"))
            self.assertEqual(len(project["workflow_overrides"]), 2)
            self.assertEqual(len(set(project["workflow_overrides"])), 2)
            self.assertTrue(all((root / path).is_file() for path in project["workflow_overrides"]))

    def test_all_workflow_override_requires_explicit_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "project.json", {"stage": "initialized", "script_version": 0, "workflow_overrides": []})
            result = subprocess.run([sys.executable, str(SKILL / "scripts/record_workflow_override.py"), str(root),
                                     "--scope", "all_skill_workflow", "--user-message-ref", "turn-user-10",
                                     "--verbatim", "不要暂停找我审稿"], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("requires --confirm-all-skill-workflow", result.stderr + result.stdout)

    def test_speech_presence_unions_dialogue_transcript_and_vad(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "timeline/dialogue-events.json", {"events": [{"id": "d1", "start": 1, "end": 2,
                  "protected": True, "text": "名字"}]})
            write(root / "timeline/transcript.json", {"segments": [{"id": "t1", "start": 1, "end": 5,
                  "text": "连续旁白"}]})
            write(root / "timeline/vad-events.json", {"events": [{"id": "v1", "start": 4.8, "end": 6,
                  "speech": True}]})
            result = SPEECH.build(root)
            self.assertEqual(len(result["events"]), 1)
            self.assertEqual(result["events"][0]["start"], 1)
            self.assertEqual(result["events"][0]["end"], 6)
            self.assertTrue(result["events"][0]["protected"])
            self.assertEqual(set(result["events"][0]["source_kinds"]), {"dialogue", "transcript", "vad"})

    def test_speech_presence_freshness_tracks_source_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "timeline/transcript.json", {"segments": [{"start": 1, "end": 2, "text": "旁白"}]})
            result = SPEECH.build(root)
            self.assertTrue(SPEECH.is_fresh(root, result))
            write(root / "timeline/transcript.json", {"segments": [{"start": 1, "end": 3, "text": "更长旁白"}]})
            self.assertFalse(SPEECH.is_fresh(root, result))

    def test_silero_vad_intervals_merge_short_gaps(self):
        merged = VAD.merge_events([{"start": 0, "end": 1}, {"start": 1.08, "end": 2},
                                   {"start": 2.4, "end": 3}])
        self.assertEqual(merged, [{"start": 0.0, "end": 2.0}, {"start": 2.4, "end": 3.0}])

    def test_independent_density_review_is_hash_bound_and_resolved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "project.json", {"script_version": 1})
            write(root / "script/merged-draft.json", {"cues": []})
            write(root / "qc/density-plan.json", {"scenes": []})
            write(root / "timeline/scenes.json", {"scenes": []})
            write(root / "timeline/visual-evidence.json", {"frames": []})
            segment = root / "segments/segment-001"; segment.mkdir(parents=True)
            write(segment / "observations.json", {"observations": []})
            subprocess.run([sys.executable, str(SKILL / "scripts/prepare_density_review.py"), str(root),
                            "--producer-id", "writer-1"], check=True)
            package = root / "qc/density-review-package.json"
            import hashlib
            package_hash = hashlib.sha256(package.read_bytes()).hexdigest()
            request = json.loads((root / "qc/density-review-request.json").read_text(encoding="utf-8"))
            distribution = {name: {"checked": True, "assessment": "分布已逐项检查", "evidence_checked": ["density diagnostics"]}
                            for name in ("ordinary_story_compared_to_action_peaks",
                                         "opening_middle_ending_checked", "longest_silent_windows_checked")}
            write(root / "qc/density-editorial-review.json", {"package_sha256": package_hash,
                  "review_request_id": request["review_request_id"], "scene_review_coverage": [],
                  "distribution_review": distribution,
                  "reviewer": {"kind": "independent_subagent", "id": "reviewer-1"}, "verdict": "revise",
                  "findings": [{"id": "f1", "severity": "high", "type": "under_described",
                  "scene_id": "s1", "observation_ids": ["o1"], "reason": "关键转场遗漏",
                  "recommended_action": "add"}]})
            failed = DENSITY_REVIEW.audit(root, required=True)
            self.assertIn("density_review_finding_unresolved", {item["type"] for item in failed["issues"]})
            write(root / "qc/density-review-resolution.json", {"resolutions": [
                  {"finding_id": "f1", "decision": "accepted", "reason": "已增加转场描述"}]})
            needs_fresh = DENSITY_REVIEW.audit(root, required=True)
            self.assertIn("density_review_change_requires_fresh_review", {item["type"] for item in needs_fresh["issues"]})
            write(root / "qc/density-review-resolution.json", {"resolutions": [
                  {"finding_id": "f1", "decision": "rejected", "reason": "复核证据显示该转场由原声完整表达"}]})
            self.assertTrue(DENSITY_REVIEW.audit(root, required=True)["passed"])
            draft = json.loads((root / "script/merged-draft.json").read_text(encoding="utf-8")); draft["changed"] = True
            write(root / "script/merged-draft.json", draft)
            stale = DENSITY_REVIEW.audit(root, required=True)
            self.assertIn("density_review_artifact_changed", {item["type"] for item in stale["issues"]})

    def test_density_review_rejects_producer_as_reviewer(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "project.json", {"script_version": 1})
            write(root / "script/merged-draft.json", {"cues": []})
            write(root / "qc/density-plan.json", {"scenes": []})
            write(root / "timeline/scenes.json", {"scenes": []})
            write(root / "timeline/visual-evidence.json", {"frames": []})
            (root / "segments").mkdir()
            subprocess.run([sys.executable, str(SKILL / "scripts/prepare_density_review.py"), str(root),
                            "--producer-id", "same-agent"], check=True)
            import hashlib
            package = root / "qc/density-review-package.json"
            write(root / "qc/density-editorial-review.json", {"package_sha256": hashlib.sha256(package.read_bytes()).hexdigest(),
                  "review_request_id": json.loads((root / "qc/density-review-request.json").read_text(encoding="utf-8"))["review_request_id"],
                  "reviewer": {"kind": "independent_subagent", "id": "same-agent"}, "verdict": "pass",
                  "scene_review_coverage": [], "distribution_review": {name: {"checked": True,
                  "assessment": "已检查", "evidence_checked": ["diagnostics"]} for name in
                  ("ordinary_story_compared_to_action_peaks", "opening_middle_ending_checked", "longest_silent_windows_checked")},
                  "findings": []})
            report = DENSITY_REVIEW.audit(root, required=True)
            self.assertIn("density_review_not_independent", {item["type"] for item in report["issues"]})

    def test_prebound_density_submission_is_atomically_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "project.json", {"script_version": 1})
            write(root / "script/merged-draft.json", {"cues": []})
            scene = {"id": "s1", "start": 0, "end": 30}
            plan = {"scene_id": "s1", "profile": "mixed_narrative", "status": "reviewed",
                    "target_cues": {"min": 0, "max": 2}, "target_spoken_ratio": {"min": 0, "max": .3},
                    "max_unexplained_gap_seconds": 40, "required_visual_beats": [],
                    "ordinary_story_value_review": {"status": "soundtrack_sufficient", "reason": "对白充分",
                    "observation_ids": ["o1"], "evidence_ids": ["e1"]}}
            write(root / "qc/density-plan.json", {"scenes": [plan]})
            write(root / "timeline/scenes.json", {"scenes": [scene]})
            write(root / "timeline/visual-evidence.json", {"frames": [{"id": "e1"}]})
            write(root / "segments/segment-001/observations.json", {"observations": [{"id": "o1"}]})
            subprocess.run([sys.executable, str(SKILL / "scripts/prepare_density_review.py"), str(root),
                            "--producer-id", "writer"], check=True)
            submission = json.loads((root / "qc/density-review-submission-template.json").read_text(encoding="utf-8"))
            self.assertEqual([item["scene_id"] for item in submission["scene_review_coverage"]], ["s1"])
            submission["reviewer"]["id"] = "reviewer"; submission["verdict"] = "pass"
            for item in submission["scene_review_coverage"]:
                item.update({"assessment": "soundtrack_sufficient", "reason": "查看普通剧情与对白后确认无需新增",
                             "evidence_checked": ["o1", "e1"]})
            for item in submission["distribution_review"].values():
                item.update({"checked": True, "assessment": "未集中于高潮", "evidence_checked": ["distribution diagnostics"]})
            for item in submission["silent_window_reviews"]:
                item.update({"assessment": "soundtrack_sufficient",
                             "reason": "该窗口的对白与稳定环境声已传达全部有用状态",
                             "evidence_checked": ["o1", "e1"]})
            path = root / "qc/density-review-submission.json"; write(path, submission)
            subprocess.run([sys.executable, str(SKILL / "scripts/accept_density_review.py"), str(root), str(path)], check=True)
            self.assertTrue(DENSITY_REVIEW.audit(root, required=True)["passed"])
            self.assertFalse(path.exists()); self.assertTrue((root / "qc/density-editorial-review.json").is_file())
            old_request = json.loads((root / "qc/density-review-request.json").read_text(encoding="utf-8"))["review_request_id"]
            subprocess.run([sys.executable, str(SKILL / "scripts/prepare_density_review.py"), str(root),
                            "--producer-id", "writer"], check=True)
            new_request = json.loads((root / "qc/density-review-request.json").read_text(encoding="utf-8"))["review_request_id"]
            self.assertNotEqual(old_request, new_request)
            self.assertFalse((root / "qc/density-editorial-review.json").exists())
            self.assertTrue(list((root / "qc/density-review-history").glob("review-*.json")))

    def test_reviewed_density_plan_requires_evidence_for_ordinary_story_silence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "timeline/scenes.json", {"scenes": [{"id": "ordinary", "start": 0, "end": 60}]})
            write(root / "qc/density-plan.json", {"scenes": [{"scene_id": "ordinary",
                  "profile": "mixed_narrative", "status": "reviewed",
                  "target_cues": {"min": 0, "max": 3},
                  "target_spoken_ratio": {"min": 0, "max": .3},
                  "max_unexplained_gap_seconds": 90, "required_visual_beats": [],
                  "ordinary_story_value_review": {"status": "needs_review", "reason": "",
                  "observation_ids": [], "evidence_ids": []}}]})
            report = DENSITY.audit_density(root, [], require_reviewed_plan=True)
            self.assertIn("ordinary_story_value_review_incomplete", {item["type"] for item in report["issues"]})
            plan = json.loads((root / "qc/density-plan.json").read_text(encoding="utf-8"))
            plan["scenes"][0]["ordinary_story_value_review"] = {"status": "soundtrack_sufficient",
                "reason": "对白和环境声完整传达稳定日常状态", "observation_ids": ["o1"], "evidence_ids": ["e1"]}
            write(root / "qc/density-plan.json", plan)
            generic = DENSITY.audit_density(root, [], require_reviewed_plan=True)
            self.assertIn("soundtrack_sufficient_claim_unproven", {item["type"] for item in generic["issues"]})
            write(root / "segments/segment-001/observations.json", {"observations": [{"id": "o1",
                  "start": 0, "end": 60, "evidence_ids": ["e1"],
                  "sound_sufficient": True, "sound_conveys": "对白明确说明众人在等待，环境声保持平静"}]})
            write(root / "timeline/visual-evidence.json", {"frames": [{"id": "e1"}]})
            plan["scenes"][0]["ordinary_story_value_review"].update({
                "soundtrack_conveys": ["众人在等待", "环境保持平静"],
                "remaining_visible_information": "人物保持原位，没有新的动作、关系或物件状态变化",
                "remaining_visual_value": "no_accessibility_value"})
            write(root / "qc/density-plan.json", plan)
            self.assertTrue(DENSITY.audit_density(root, [], require_reviewed_plan=True)["passed"])
            plan["scenes"][0]["ordinary_story_value_review"]["evidence_ids"] = ["other-frame"]
            write(root / "timeline/visual-evidence.json", {"frames": [{"id": "e1"}, {"id": "other-frame"}]})
            write(root / "qc/density-plan.json", plan)
            unrelated = DENSITY.audit_density(root, [], require_reviewed_plan=True)
            self.assertIn("soundtrack_sufficient_claim_unproven", {item["type"] for item in unrelated["issues"]})


if __name__ == "__main__":
    unittest.main()
