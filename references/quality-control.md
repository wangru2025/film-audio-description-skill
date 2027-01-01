# Quality control

## Before approval

- Every cue is supported by visible evidence and does not reveal future knowledge.
- Every cue cites valid observation IDs and frame timestamps; `sound_sufficient` observations produce no cue.
- The cue adds visible information rather than restating nearby dialogue, subtitles, broadcasts, or plans.
- The scene table spans the full film, observations cover every scene, and unexplained gaps or later-segment density collapse have been resolved.
- Continuity bibles have been merged before later segment work begins.
- Character names have film-local identity evidence and respect reveal order.
- The current batch has a completed identity-convergence report. No duplicate/provisional character records remain; every appearing character is confirmed, deliberately not yet revealed, or explicitly unresolved after evidence review. Character cues reference canonical IDs, and obsolete neutral labels do not survive past the allowed naming point.
- If opening/end-title description was selected, the title/credit inventory covers the chosen scope through the final frame and every event has a cue or approved omission. Company logos use the displayed company name; cast pairings use “演员名饰角色名”.
- Canonical names, locations, and objects are consistent.
- Low-confidence claims are listed for review.
- `script/review.srt`, `script/review-map.json`, and machine cues have identical order, spoken text, and review timing. SRT contains no editorial notes.
- Supplied-material provenance and hashes are recorded. A trusted SRT or labeled reference gallery replaces redundant analysis only after validation passes; conflicts remain visible.
- `scripts/audit_project.py` passes its hard gates; investigate its similarity and summary-drift findings even when a heuristic needs human judgment.
- Ordinary story scenes have an evidence-backed `ordinary_story_value_review`; a draft that is quiet in everyday setup, relationship, or transition scenes but concentrated in action peaks cannot pass merely because it stays below per-scene maxima.
- `qc/density-plan.json` has been editorially reviewed for every scene. `scripts/audit_density.py` reports no over-budget scene, duplicate visual beat, generic reason, or uncovered required beat. Below-target warnings were resolved by evidence review, not by adding quota-filling cues.
- `scripts/audit_narration_overlap.py` reports no unclassified intersection. Likely ASR errors and background speech/song decisions identify evidence checked and verification results; protected overlap has an exact immutable approval or has been moved/rewritten.
- The overlap audit has been run against both `timeline/dialogue-events.json` and broad speech-presence intervals from `timeline/transcript.json`; a fragmented dialogue timeline alone is insufficient evidence of a safe slot.
- Every `verified_gap` used by a cue is absent from all available speech sources across the cue's full estimated/measured duration plus guards. Narrator/announcer/broadcast/off-screen speech was not treated as ambience.
- Review/pause waivers have the narrowest user-requested scope. A waiver to skip review has not been used to waive overlap, density, or final audio-quality findings.
- When enabled, `qc/density-editorial-review.json` comes from an independent subagent whose ID differs from the producer, binds the current review-package hash, and has coordinator resolutions for every high/medium finding. Any later script/plan/observation change invalidates the old review.
- `awaiting_user_review` has frozen later waves unless an active `batch_review_pause`/`all_skill_workflow` override records the user's exact instruction. A waiver is reported as a waiver, never as approval.
- Segment directories contain analysis artifacts, not ad hoc code. Mechanical evidence extraction, hashing, transcript slicing, ID assignment, overlap calculation, and schema expansion were performed by the bundled tools.
- Scene intervals are ordered and continuously cover the media; observations cannot manufacture density with recycled, out-of-range, or nonexistent frames. Every cited frame resolves to a hashed extracted image in the visual-evidence index. Adjacent cues are reviewed together for distributed plot summary.

## After synthesis

- Record actual duration, voice, and rate for every cue.
- Compute audible intervals from rendered narration and intersect them with verified dialogue events. Missing duration/audio metadata blocks mixing.
- Re-run `scripts/audit_narration_overlap.py --rendered` from silence-trimmed audible intervals. Do not inherit draft overlap decisions when measured audio changes the intersection.
- No narration-to-narration overlaps.
- Rates above `+40%` require rewriting instead.
- Meaning-changing rewrites invalidate approval; mechanical timing/rate adjustments do not.

## Mix

- Keep a separate narration master.
- Start with smooth light ducking, then measure every cue—not a small sample—for narration clarity over the deliberately ducked source. Default minimum expected margin is +3 dB. A mix does not pass merely because both signals are detectable.
- Duck the source only while narration is audibly active. When no narration is speaking, source gain must be unity. Source dialogue activity is irrelevant: a music-only or dialogue-free passage is not a reason to lower the source.
- Contain the configured attack and recovery ramps inside the narration cue's audible interval. At the cue end, source gain is already back at unity; no narration-free release tail may remain.
- Narration is routed both to the audible mix and, separately, to ducking control. Never use an audible bus only as a sidechain.
- Pad only the silent sidechain control when needed. The padded zero signal must not trigger compression or change source level, and source audio must not truncate when the last cue ends.
- One render owns one temporary target. Rename to final only after checks pass.
- Every cue within one second of dialogue is listened to in the mix. Key names, numbers, clues, punchlines, emotional lines, and action-driving commands remain intelligible; failed overlaps are moved or rewritten before increasing ducking.
- `automated_listening_review.py` writes `qc/signal-analysis.json`, not `qc/listening-review.json`. Signal measurements cannot hear pronunciation, intelligibility, dramatic balance, or semantic masking and never close the listening gate.
- A user may explicitly waive listening, but the waiver must use `listening_review` (or an unmistakable broader scope) and bind the current final-output SHA-256. A generic, stale, hard-coded, or different-project waiver is invalid.
- Export and audit the duck envelope; attack/release tails cannot become continuous attenuation between cues.
- Store measured source/output level comparisons for representative non-narration intervals before, between, and after cues, plus source/narration presence measurements during cues. A boolean “unity verified” without interval, command/method, measured values, tolerance, and source/output artifact hashes is not evidence.

## Final verification

- Output duration matches source within the allowed tolerance and contains the complete ending.
- Expected streams exist and decode: video delivery has both picture and mixed audio; audio-only delivery has mixed audio and no accidental video stream.
- Narration is audibly present at sampled cue locations; absence is a failure even if the stream exists.
- Source is audibly present beneath sampled narration.
- At sampled non-narration locations before, between, and after cues, output source level matches the unducked source within the chosen encoding/limiting tolerance.
- No clipping, corrupt container, abandoned process, or `.partial` file is delivered.
- Required listening records must be complete; a manual-check reminder is not a pass. Provide a QC report with commands, results, deviations, and unresolved issues.
