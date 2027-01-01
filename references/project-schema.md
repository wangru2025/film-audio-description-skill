# Project layout and schemas

Use this layout when producing a film project:

```text
project/
  project.json
  media/probe.json
  materials/manifest.json
  materials/subtitles/source.srt
  materials/character-references/
  timeline/transcript.json
  timeline/vad-events.json
  timeline/speaker-turns.json
  timeline/speech-presence.json
  timeline/scenes.json
  timeline/candidate-slots.json
  timeline/dialogue-events.json
  timeline/subtitle-events.json
  timeline/visual-evidence.json
  timeline/title-credit-events.json
  bible/characters.json
  bible/locations.json
  bible/objects.json
  bible/story-state.json
  segments/segment-001/manifest.json
  segments/segment-001/work-package.json
  segments/segment-001/analysis-input.json
  segments/segment-001/observations.json
  segments/segment-001/draft-cues.json
  script/merged-draft.json
  script/review.srt
  script/review-map.json
  script/approved.json
  narration/cues/
  narration/narration-master.wav
  qc/uncertainty-report.json
  qc/identity-convergence.json
  qc/density-plan.json
  qc/density-audit.json
  qc/density-review-package.json
  qc/density-review-request.json
  qc/density-review-submission-template.json
  qc/density-review-submission.json
  qc/density-editorial-review.json
  qc/density-review-resolution.json
  qc/density-review-history/
  qc/incremental-segment-reviews/
  qc/overlap-review.json
  qc/workflow-overrides/
  qc/timeline-audit.json
  qc/listening-review.json
  qc/signal-analysis.json
  qc/audio-measurements.json
  qc/mix-report.json
  qc/duck-envelope.json
  qc/final-report.json
  output/
```

`project.json` records source path, detected media facts, preferences, current script version, approval/waiver version, per-batch approvals, active workflow overrides, stage, and output choices. `preferences.final_delivery` records `kind` (`video` or `audio`), lowercase `format`, and codecs/options when nonstandard. The output extension must match this format. Audio-only means the complete mixed source soundtrack plus description without picture, not the independent narration-only master. Stages are `initialized`, `preferences_confirmed`, `media_analyzed`, `segments_analyzed`, `script_drafted`, `awaiting_user_review`, `script_approved`, `script_review_waived`, `narration_generated`, `mixed`, `quality_checked`, and `complete`. `awaiting_user_review` means the default review pause is active. `script_review_waived` means an explicit user instruction, bound to the current merged-script hash, replaced review/approval; it is not approval. Merged-draft coverage must equal the union of completed segments. An empty segment directory is never evidence of completed work.

`materials/manifest.json` records every supplied/generated artifact with type, path, SHA-256, provenance (`user`, `production`, `embedded`, or `generated`), trust level, intended use, validation result, conflicts, and which expensive step was skipped. A supplied SRT replaces full ASR only after encoding, duration, synchronization, and sampled text checks. Character references require an explicit label/role manifest; unlabeled images remain unidentified.

`script/approved.json` is independent evidence, not a project flag. It contains script version, SHA-256 of the exact merged artifact and exact review SRT, approval time, and a reference to the verbatim user message. Recompute both hashes before TTS and mixing. Omission and protected-overlap approvals reference this or another immutable approval record; an agent-authored paraphrase is invalid.

An explicit user workflow override is stored under `qc/workflow-overrides/` and referenced by `project.json`. It contains legal scopes, time, verbatim user instruction, user-message reference, reason, and active/revoked status. A final-review or pre-synthesis waiver additionally binds the current script version and SHA-256; the review SRT hash is included when one exists. Legal scopes are `batch_review_pause`, `final_script_review`, `pre_synthesis_approval`, `density_plan_gate`, `independent_density_review`, `incremental_segment_review`, `overlap_gate`, `listening_review`, `quality_gate`, and `all_skill_workflow`. A listening or QC waiver additionally binds the current final-output path and SHA-256. A waiver changes gate severity or stage but never becomes an approval record. Missing/invalid artifacts, hash mismatches, and external safety/tool-permission requirements remain real blockers.

Minimum cue fields:

```json
{
  "id": "cue-0001",
  "start": 137.0,
  "text": "一个蓝色手电筒从坡上滚落。",
  "cue_kind": "visual_description",
  "visual_beat_id": "beat-flashlight-rolls",
  "observation_ids": ["obs-0042"],
  "evidence_frames": [136.8, 137.4, 138.1],
  "reason": "重要物品首次出现",
  "added_value": "交代手电筒离开人物控制并滚向坡下",
  "soundtrack_gap": "滚动声无法识别物品和方向",
  "confidence": 0.98,
  "requires_user_review": false,
  "placement_class": "A",
  "available_slot": {"start": 136.7, "end": 139.2},
  "computed_dialogue_overlaps": [],
  "dialogue_overlap_status": "none",
  "overlap_permission": "none_needed",
  "overlap_review": null,
  "placement_decision": "dialogue-free gap",
  "visual_event_time": 137.0,
  "temporal_displacement": 0.0,
  "atomic_facts": [
    {"role": "subject", "text": "蓝色手电筒", "priority": "required"},
    {"role": "action", "text": "滚落", "priority": "required"}
  ],
  "placement_attempts": [],
  "voice": null,
  "rate": null,
  "duration": null
}
```

Normal visual-description cues require `visual_beat_id`, specific `reason`, `added_value`, and `soundtrack_gap`. One visual beat normally maps to one cue. Generic reasons, duplicate beat IDs, and unexplained reuse of one observation by several cues fail density audit. `available_slot` refers to a real entry in `timeline/candidate-slots.json` when possible; an agent-proposed interval is explicitly unverified and cannot be presented as a validated gap.

Minimum observation fields:

```json
{
  "id": "obs-0042",
  "start": 136.8,
  "end": 138.1,
  "subject": "蓝色手电筒",
  "action": "从坡上滚落",
  "object": null,
  "location": "山坡",
  "evidence_frames": [136.8, 137.4, 138.1],
  "evidence_type": "visual",
  "sound_sufficient": false,
  "dialogue_support_only": true,
  "confidence": 0.98,
  "uncertainty": null
}
```

Evidence frames are numeric, ordered, within media and observation bounds, and tied to real extracted frames/contact-sheet cells. Continuous actions require distinct beginning/process/result frames. Reusing identical evidence for unrelated observations is a failure. A coverage observation with `sound_sufficient: true` still records visible subject/state, why the image is stable, what sound conveys, at least one frame, and cannot cross a shot change, entrance/exit, or meaningful action. It must not generate narration.

`prepare_segment.py` schedules evidence against the video stream duration, not container/audio duration. If a requested terminal timestamp is clamped or FFmpeg must backtrack, `work-package.json` records `evidence_timing_adjustments` with requested, scheduled, actual timestamps, and reason. The evidence index uses the actual extracted timestamp. A stale `media/probe.json` whose source path does not match the current media is ignored.

`timeline/visual-evidence.json` indexes every cited frame with a stable ID, exact timestamp, extracted image path, SHA-256, and source-media artifact ID. Observation/cue `evidence_ids` resolve to this index, and their declared timestamps agree with the indexed timestamps. Numeric timestamps without extracted evidence do not satisfy the gate.

Character records include ID, canonical name, aliases, visual description, voice notes, first visual appearance, first spoken line, reveal time, safe pre-reveal name, safe post-reveal name, reference asset IDs, and screen-track binding evidence.

Character records include separate `name_evidence` and `person_binding`: type, start/end, observed/source text, transcript/subtitle provenance and IDs, linked observation/frame IDs, binding steps, confidence, and conflicts. They also record `production_known_at`, `narration_allowed_after`, first spoken line, and first naming cue. Actor recognition or outside knowledge may be an unconfirmed lead, never confirmation.

Every merged character uses one `id`; `provisional_id` is segment-agent input only and cannot remain in the review-ready bible. Repeated IDs or repeated safe labels are merged unless `distinct_person_evidence` proves they are different people. `qc/identity-convergence.json` covers the current review range and lists every character that appears there with `character_id`, merged source IDs/aliases, `resolution_status`, evidence sources checked, and cue IDs. Legal statuses are `confirmed`, `not_yet_revealed`, and `unresolved_after_evidence_review`. The last status also requires `unresolved_reason` and an `uncertainty_item_id`.

Every cue involving a person includes `subject_character_ids`. After a character becomes narration-allowed, a cue may use the canonical name or a natural pronoun/group reference, but must not use that character's obsolete `safe_label`. The first naming cue and first spoken line remain explicitly tracked.

`work-package.json` and its transcript/shot/bible snapshots are generated by `prepare_segment.py`. `analysis-input.json` is the only normal segment-agent-authored file. It deliberately contains a compact semantic schema; `finalize_segment.py` expands it into `manifest.json`, `observations.json`, `draft-cues.json`, `evidence-index-proposal.json`, and `bible-proposals.json`. Files ending in `.py`, `.ps1`, `.sh`, `.bat`, `.cmd`, or executable binaries do not belong in segment directories. A user/production-supplied project tool is an exception only when its exact path and hash are registered as `authorized_project_tool` in `materials/manifest.json`.

Segment manifests record `analysis_mode`. `whole_film_short_work` is valid when the media is within `preferences.analysis.short_work_single_segment_max_minutes` (default 30), the segment begins near frame zero, and ends near the media end. Such a segment is exempt from the normal 15.5-minute coarse-segment finding but not from scene coverage, observation density, evidence, dialogue, or continuity gates. `scene_segment` uses the normal long-work range. Superseded packages use `status: archived` or `formal: false` and are excluded from formal coverage/cue merging.

When opening/end-title description is selected, `timeline/title-credit-events.json` stores exact scope enum, media end, checked opening/ending ranges, inspection evidence, raw detections, and curated events. Every raw detection is retained or linked to an exclusion reason. Each event records type, interval, exact displayed text, OCR confidence, evidence, and either matching cue IDs or an omission approval record. Empty results require evidence. Checked ending range reaches the final frame.

`timeline/dialogue-events.json` contains verified or explicitly unverified speech intervals and provenance; protected events include their reason. When relevant, events also record `language`, `language_kind`, `translation_required`, `chinese_dub_present`, `source_kind`/`speech_role`, confidence, and verification sources. ASR-only events are never silently promoted to verified dialogue.

`timeline/transcript.json` is also a speech-presence source. When its interval is broader than fragmented `dialogue-events.json` records, overlap auditing and candidate-slot generation preserve the broader occupied interval as `transcript_speech`/`speech_presence` until listening or another source proves it is non-speech. A short or malformed dialogue-event fragment cannot create a false dialogue-free gap.

`timeline/speech-presence.json` is generated by `scripts/build_speech_presence.py`. It merges dialogue events, transcript segments, optional `vad-events.json`, and dialogue subtitle events into conservative occupied intervals, records source IDs/kinds and source-file hashes, and marks non-protected unions unresolved until verified. Candidate slots bind its SHA-256/source hashes. A stale or missing artifact fails projects with `require_speech_presence_artifact: true`.

`timeline/vad-events.json` records local Silero VAD intervals, model parameters, audio sample format, and provenance. `timeline/speaker-turns.json` records optional anonymous diarization turns and model provenance. Speaker turns assist continuity and overlap checks but do not establish canonical character identity without film-local evidence.

`timeline/subtitle-events.json` contains timed subtitle text, language, kind, provenance, verification status, and linked source-dialogue event IDs. For a Chinese translation readout, kind is `dialogue_translation`, `simultaneous_translation`, or `translated_dialogue`; the subtitle is verified and linked to non-target-language/dialect dialogue with no usable Chinese dub.

A speech-intersecting cue begins with `dialogue_overlap_status: detected_unreviewed` and `overlap_permission: pending_review`. `overlap_review` records classification, evidence sources checked, verification result, decision, and reason. `limited_user_approved` cannot be generated by a tool/model. The special `translated_subtitle_readout` cue uses `resolved_translation_exception` and `translation_readout_exception`, reads verified Chinese subtitle text verbatim, and stores `translated_subtitle_exception` with exact subtitle/source dialogue IDs, source/target language, `no_chinese_dub: true`, and `subtitle_verified: true`.

Synthesized cues add actual audio path, measured duration and audible interval. The auditor computes intersection rather than accepting overlap claims. `qc/listening-review.json` accounts for every required listening item and re-listen. `qc/duck-envelope.json` records automation and return-to-unity times.

`qc/density-plan.json` contains one editorially reviewed entry per scene: profile, cue/spoken-ratio ranges, required visual beats, existing-cue coverage, maximum unexplained gap, rationale, gap justifications where needed, and any explicit override. `max_unexplained_gap_seconds` is audited against actual cue intervals; a long gap requires `gap_justification`. Translation-subtitle readouts are reported separately and excluded from visual-description density budgets.

The independent density review package binds the merged draft, density plan, scene table, speech-presence timeline, visual-evidence index, and segment observations by SHA-256. Its pre-bound submission is written by an authorized independent subagent and atomically accepted as `density-editorial-review.json`. The producing coordinator records decisions in `density-review-resolution.json`. High/medium findings require resolution; reviewer and producer IDs differ; any bound artifact change invalidates the review.

For long films, `qc/incremental-segment-reviews/SEGMENT-package.json`, request, template, submission, and accepted review form a per-segment cumulative gate. The package binds the current segment's complete manifest/observations/cues/evidence/proposals and prior accepted review files by live artifact hash; it embeds immutable snapshots of the current bibles, density plan, prior cues, and drift statistics. Later legitimate Bible/plan additions do not stale earlier reviews; later edits to a reviewed segment or its accepted-review chain do. A later segment cannot be prepared until every earlier segment has a current independent `pass`; the final segment is checked by project audit. Legal workflow waiver scope is `incremental_segment_review` and must be explicit.

`qc/audio-measurements.json` contains reproducible source/output hashes, method, sampled intervals, levels, tolerance, narration-presence measurements, and source-presence measurements beneath narration. `qc/signal-analysis.json` contains automated checks and never counts as listening. `qc/listening-review.json` is reserved for a human/user or another genuinely listening-capable reviewer. `qc/final-report.json` is a composition of those source artifacts plus mix and container verification; assertions without measurements do not complete QC. A listening/QC waiver must name the legal scope and bind the current final-output path and SHA-256.

The primary review artifact is `script/review.srt`, the production review interchange. Each entry contains only proposed spoken narration, sequential indices, and `HH:MM:SS,mmm --> HH:MM:SS,mmm` timing. Its end is the proposed narration end (measured after TTS, otherwise an explicit estimate), not the visual-observation end. Never put reasons, confidence, IDs, or editorial notes in spoken SRT text.

`script/review-map.json` maps every SRT index to cue ID, script version, evidence, uncertainty, placement class, estimated/measured timing, and review status. Generate both deterministically with `scripts/render_review_srt.py`. If the user edits SRT, reconcile it into a new cue version before approval, preserve the reviewed file, and invalidate the old hash. The auditor requires SRT, map, and cues to agree in order, timing, and text.
