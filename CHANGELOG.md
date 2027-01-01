# Changelog

[简体中文](CHANGELOG.zh-CN.md) | English

All notable changes are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/).

## [0.8.0] - 2027-01-01

This release also includes the workflow, speech analysis and mixing changes documented under 0.6.0 and 0.7.0, which were developed between public tags.

- Writers now select concrete visual changes before placing cues. Segment and film reviewers compare the actual narration wording with timed dialogue and visual observations. The film review package includes a chronological text view for this check.
- A reviewed scene marked `cue_required` now fails the density audit if its required visual beats are empty. A beat can specify alternative phrases for a critical name or direction. The audit checks those phrases in the linked narration text, so an editorial note cannot supply a missing detail.
- When dialogue overlap is prohibited, draft and rendered timing checks flag conflicts with verified dialogue and dialogue subtitles, even if a writer labels the interval an ASR error. Verified translation readouts retain their exception for the linked line.
- Candidate slots and overlap audits now honor explicitly protected, time-coded sound effects and music. Review instructions require text-only models to identify their acoustic evidence and leave unverified sounds unresolved.

## 0.7.0 - 2026-11-06

### Added

- Added local Silero VAD tool `analyze_speech_presence.py` for auditable VAD speech intervals.
- Added optional pyannote.audio anonymous speaker-turn analysis and WhisperX alignment support; speaker IDs cannot directly become canonical characters.
- Added deterministic 2–8 second evidence-clip extraction for high-motion observations.
- Added the formal hash-bound speech-presence chain and local installation guidance.
- Added deterministic final mixing, narration-master, audio-measurement, signal-analysis, and final-QC composition tools.
- Added a complete pinned local Python dependency file for natural TTS, VAD, optional diarization/alignment, and skill validation.
- Added an intake choice and deterministic rendering/verification for video, mixed MP3, lossless audio, and explicitly configured custom final formats.

### Changed

- Candidate slots, segment packages, and overlap audits now prefer the source-hash-bound `timeline/speech-presence.json` artifact.
- Independent density review, VAD, speaker turns, and short evidence clips are now part of the recommended workflow; video models remain out of the automatic observation path for this release.
- Automated signal analysis is strictly separated from human listening review; listening waivers bind the current final-output hash.
- Workflow overrides may waive named editorial defaults but cannot downgrade corruption, stale hashes, approval mismatches, or missing output evidence.

### Fixed

- Fixed the missing final mixer: narration is audible, and source ducking is confined to actual narration intervals with unity gain everywhere else.
- Fixed the QC measurement/report schema mismatch and added deterministic final-report composition.
- Fixed optional Edge TTS imports preventing script help before dependencies were installed.
- Fixed FFmpeg measurement commands using the Windows-only `NUL` device.
- Fixed independent reviewers being asked to overwrite stale reports and calculate package hashes. New requests archive stale reports, provide a pre-bound template, and require atomic validated submission.
- Fixed independent review being able to pass without proving that ordinary story development, long silent windows, and opening/middle/ending distribution were inspected.
- Fixed evidence IDs being renumbered when new timestamps are added to a segment.
- Fixed same-second workflow overrides overwriting each other.
- Fixed terminal-only transcription, hand-copied source hashes, and multi-file cue retiming by adding deterministic tools.
- Fixed audio clarity QC sampling only some cues; every cue now receives the configured narration-margin check.
- Made independent density review the default required gate for medium-detailed and detailed production, including legacy projects that still say `when_authorized`, unless explicitly waived.
- Strengthened `soundtrack_sufficient` ordinary-scene claims with in-scene no-cue observations, linked evidence, conveyed facts, remaining visible information, and contradiction checks.
- Added explicit editorial review for every zero-description rolling 90-second window.
- Added cumulative independent review after every long-film segment; later segment preparation and final project audit reject missing or stale prior reviews.

## 0.6.0 - 2026-11-04

### Added

- Added scene-level density plans, candidate narration slots, density auditing, and draft/rendered speech-overlap auditing.
- Added visual-beat, added-value, and soundtrack-gap fields with duplicate/reuse/spoken-occupancy checks.
- Added verified Chinese translation-subtitle readout over linked foreign-language or dialect speech.
- Added explicit user workflow overrides for review pauses, final review, pre-synthesis approval, and other skill-level gates.
- Added a canonical speech-presence timeline that unions dialogue events, broad transcript, optional VAD, and dialogue subtitles; candidate slots bind source/timeline hashes.
- Added hash-bound, read-only independent density editorial review packages, reports, and coordinator resolutions. Reviewer and producer identities differ, high/medium findings require disposition, and artifact changes invalidate old reviews.

### Changed

- ASR/subtitle intersections now begin as review candidates; tools no longer move cues automatically or claim user approval.
- Density increases are incremental edits against accepted cues and uncovered visual beats, not time/shot quotas.
- Translation readouts are reported separately from visual-description density.
- Strengthened the prompt-level speech-protection decision order: safe gaps require agreement across subtitle/dialogue events, broad transcript, VAD, and available listening evidence; announcer, narrator, off-screen exposition, broadcasts, and foreground lyrics are protected foreground speech, and title/credit cues have no overlap privilege.
- Strengthened density prompting: plans must precede the governed draft and cannot be retuned to fit it; review required beats, maximum unjustified gaps, and rolling film-wide distribution so narration does not cluster only in peaks or credits.
- Workflow overrides now use the narrowest stated scope. “Skip review” does not waive overlap, density, or QC, and `all_skill_workflow` requires explicit confirmation that the user waived every skill-level gate.
- Deterministic density audit now reports rolling 90-second distribution and film-third balance for independent editorial review of clustering/collapse.

### Fixed

- Fixed `prepare_segment.py` failing on a nonexistent terminal video frame when the container audio track is slightly longer than the video track. Evidence scheduling now clamps to a frame-rate-aware safe video endpoint, retries progressively earlier timestamps when FFmpeg still fails, and records requested versus actual timestamps.
- Fixed the 15.5-minute normal segment limit being applied unconditionally to an end-to-end short work, which caused unnecessary splitting and evidence/observation ID rebinding. A complete work within the configured short-work limit may now remain one formal segment when other evidence and density gates pass; archived/non-formal packages are excluded from formal segment audit.
- Fixed fragmented ASR/dialogue events creating false safe gaps. Candidate-slot generation and draft/rendered overlap auditing now also use broad transcript speech-presence intervals; continuous transcript speech remains occupied and unresolved until listening or other evidence proves it is non-speech.
- Fixed density auditing to enforce the planned maximum unexplained cue-free gap instead of checking only cue count and spoken ratio. Long gaps now require an explicit stable-visual/soundtrack-sufficient justification.

## [0.5.0] - 2026-11-01

### Added

- Added prepare_segment.py to select shots, slice transcript context, snapshot the bible, extract and hash evidence frames, and create ready-to-analyze work packages.
- Added finalize_segment.py to expand compact agent analysis into canonical manifests, observations, cues, evidence proposals, and bible proposals while calculating dialogue intersections.
- Added analysis-input.json as the only normal segment-agent-authored artifact.
- Added mandatory per-batch identity convergence with confirmed, not_yet_revealed, and unresolved_after_evidence_review outcomes.
- Added canonical subject_character_ids on character-bearing cues.

### Changed

- Neutral character labels are now analysis scaffolding only. Review-ready scripts use canonical names after the permitted reveal, or expose unresolved identity to the user.
- Coordinators merge duplicate provisional IDs, aliases, safe labels, and evidence tracks before generating review SRT.
- awaiting_user_review now freezes later work packages and analysis waves until approval or corrections are incorporated.
- Segment agents now focus on watching and writing instead of creating FFmpeg, hashing, schema, or JSON-builder scripts.
- Coverage audits are clipped to the active review batch; without one, they use completed segment coverage.
- Observation-gap detection now merges real start/end intervals before finding uncovered time.

### Fixed

- Fixed review-batch audits checking scenes outside the active batch.
- Fixed long observations being mistaken for gaps because only their start points were compared.
- Fixed confirmed characters retaining obsolete neutral labels after their narration-allowed reveal.
- Fixed duplicate/provisional character records surviving into review-ready bibles.
- Fixed agents creating one-off code inside segment directories; unregistered executables now fail project audit.

## [0.4.0] - 2026-11-01

### Added

- Made standard SRT the primary review artifact, with deterministic rendering and a companion evidence map.
- Added material-aware paths for media-only projects, validated subtitles, cast-role manifests, scripts, and character or costume references.
- Added material provenance and hashes, a hashed visual-evidence index, approval records, dialogue events, listening review, duck envelopes, and reproducible audio measurements.
- Added project-wide auditing for evidence integrity, scene coverage, dialogue similarity, summary drift, bible readiness, merged coverage, and state consistency.

### Changed

- Validated external SRT can replace redundant full ASR; cast references accelerate but do not replace on-screen identity binding.
- Approvals bind both the exact reviewed SRT and matching merged cue artifact.
- Dialogue overlap is computed from measured narration-audible intervals.
- Final QC requires listening, duck-envelope, and source/output measurements instead of container checks alone.

### Fixed

- Prevented arbitrary timestamps, recycled frames, unvalidated subtitles, unlabeled photos, self-authored approvals, and self-attested listening from passing as evidence.

## [0.3.0] - 2026-11-01

### Added

- Added dialogue-safe placement and mixing rules, slot-aware Chinese compression, film-local identity evidence, and binding opening/ending credit coverage.
- Added title/credit inventories for company names, film titles, actor-role pairs, and crew credits.

### Changed

- Placement now tries nearby gaps, rewriting, semantic splitting, and measured rate adjustment before limited overlap.
- Names, numbers, clues, punchlines, whispers, emotional lines, and action-driving commands are protected.

### Fixed

- Prevented selected title/credit coverage from being silently omitted, outside knowledge from establishing identity, and long duck tails from becoming permanent attenuation.

## [0.2.0] - 2026-11-01

### Added

- Added evidence-first observations, cue-to-evidence links, anti-summary gates, and deterministic project auditing.
- Added scene-aware 8–15 minute analysis segments distinct from roughly 20-minute review batches.
- Added coverage, dialogue-restatement, summary-language, density-drift, bible, merged-coverage, empty-segment, and approval-state checks.

### Fixed

- Prevented sparse visual sampling plus noisy ASR from degrading into plot summaries.
- Prevented audible broadcasts, mission plans, and causal exposition from being repeated as narration.
- Prevented fixed review batches from becoming coarse analysis units.

## [0.1.0] - 2026-10-31

### Added

- Initial open-source interactive film audio-description skill.
- Added adaptive intake, short/feature-film paths, structured projects, long-film orchestration, and mandatory user approval before TTS or mixing.
- Added natural neural voice recommendations, adaptive rate, independent narration masters, cue/output checks, temporary renders, and narration-gated ducking with unity source gain outside narration.
- Added bilingual documentation, MIT licensing, installation instructions, and a recommended production toolchain.

Note: the initial public release was not tagged; formal release tags begin with v0.2.0.

[0.8.0]: https://github.com/wangru2025/film-audio-description-skill/compare/v0.5.0...v0.8.0
[0.5.0]: https://github.com/wangru2025/film-audio-description-skill/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/wangru2025/film-audio-description-skill/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/wangru2025/film-audio-description-skill/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/wangru2025/film-audio-description-skill/releases/tag/v0.2.0
[0.1.0]: https://github.com/wangru2025/film-audio-description-skill/commit/b45d22a
