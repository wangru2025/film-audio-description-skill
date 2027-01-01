# Feature-length orchestration

## Pre-scan before delegation

Inspect the entire media, create the transcript/VAD timeline, detect scene boundaries, and make a low-frequency visual overview before dividing work. The scene table must cover the complete source before segment drafting begins. For works over the configured short-work limit, split on scene or chapter boundaries, normally into 8–15 minute **analysis segments** with 15–30 seconds of context overlap. A work up to about 30 minutes may remain one formal whole-film segment when it covers the source end to end and still satisfies evidence/observation gates. Do not split or renumber a valid short-work analysis merely to satisfy the normal long-film segment range, and do not cut an important dialogue or action chain merely to meet a fixed duration.

An obsolete work package may remain for provenance with `status: archived` or `formal: false`; project audit ignores it as a formal segment. Do not keep both an archive and replacement formal segments active, because that duplicates observations and cues.

Analysis segments and review batches are different units. A roughly 20-minute review batch may combine several completed analysis segments; never use fixed 20-minute review blocks as coarse visual-analysis units. Sample adaptively: action and silent visual storytelling need dense evidence. Any observation gap over 60–90 seconds needs an explicit coverage record explaining that the image is stable or the soundtrack is sufficient, and every scene needs at least one coverage record even when it yields no cue.

## Roles

The coordinating agent owns project state, canonical names, reveal policy, segmentation, merged script, approvals, synthesis, mix, and QC. Segment agents provide structured observations and candidate cues only. When useful, assign a separate audio/speaker pass and a film-wide continuity audit.

With limited concurrency, process segments in waves. Never spawn more agents than available slots. Each agent writes only inside its assigned segment directory; do not let parallel agents edit the same bible or merged script.

## Segment work package

Provide boundaries, overlapping context, the union speech-occupancy timeline (verified/raw dialogue events plus broad transcript/VAD intervals), candidate narration slots, accepted cues in and around the segment, the pre-draft scene density plan, contact sheets or clips, current character/location/object bible, reveal restrictions, user preferences, and output schema. Ask for evidence-first observations with subject, action, object, location, evidence frames, importance, soundtrack sufficiency, confidence, and uncertainty. Candidate cues are a later step and must cite observations. Contact sheets spaced tens of seconds apart are only navigation aids; inspect additional frames or clips around every meaningful action.

For high-motion intervals, the coordinator may extract short evidence clips before delegation. A clip is evidence only; the reviewer must still report event phases, uncertainty, and exact timestamps. No visual model or subagent may replace the deterministic speech/timing gates.

Create this package with `scripts/prepare_segment.py PROJECT SEGMENT_ID --start SECONDS --end SECONDS`. It selects shots, slices transcript context, snapshots the current bible, extracts and hashes evidence frames, and creates `work-package.json` plus a compact `analysis-input.json`. Do not ask a segment agent to reproduce those mechanics.

The segment agent's job is visual judgment and writing. It may inspect supplied frames/clips and fill semantic fields in `analysis-input.json`: subject, visible action/state, location, evidence IDs, confidence, uncertainty, candidate narration, required facts, distinct visual beat ID, added value, soundtrack gap, and overlap review. It first compares against accepted cues, the pre-draft scene plan, and every speech-presence source; “increase density” is never permission to narrate each observation. It must not infer silence from a missing/short dialogue event when the transcript or VAD continues. It must not create executables or directly manufacture canonical manifests/evidence indexes. After analysis, the coordinator runs `scripts/finalize_segment.py PROJECT SEGMENT_ID`; that tool resolves evidence timestamps, assigns stable IDs, calculates speech intersections, writes canonical JSON artifacts, and rejects unresolved references. It records intersections as pending review, never as user-approved overlap.

If a segment needs denser evidence, rerun `prepare_segment.py` with additional timestamps or a denser interval. Do not solve the gap by writing `extract.ps1`, `build_segment.py`, or similar one-off tools. A genuinely new recurring operation belongs in the skill's `scripts/` directory with tests.

Overlap gives context but not duplicate output. The coordinator resolves overlapping observations and chooses one cue or none.

Segment agents propose bible changes but never edit shared bible files. After each wave, the coordinator merges character, location, object, and story-state proposals and regenerates later work packages. Do not start the next wave until this merge is complete. After the first substantive segment, all bible files cannot remain empty.

## Incremental cumulative review gate

After every finalized long-film analysis segment, stop before preparing the next one. Run `scripts/prepare_incremental_segment_review.py PROJECT SEGMENT_ID --producer-id ID`. Give its package and pre-bound template to an independent reviewer that did not produce the segment. The reviewer examines the current segment in full and compares it with all previously accepted segments through their cues, reviews, bibles, and drift statistics. It must check evidence coverage, visual description versus plot summary, ordinary-story density, dialogue-safe placement, identity/reveal order, location/object continuity, cross-segment cause/effect, duplicate or contradictory prior cues, and observation/cue drift.

The reviewer writes only the requested submission. Accept it with `scripts/accept_incremental_segment_review.py`; a `revise` verdict or unresolved medium/high finding blocks the next segment. Apply corrections and merge necessary Bible/state changes before generating the final package for that segment, then obtain a fresh pass. Each package embeds the Bible and density-plan snapshot used for that review; later legitimate additions do not invalidate old reviews, while the next review compares the latest state with those bound historical snapshots. `prepare_segment.py` mechanically refuses to create a later segment while any earlier formal segment lacks a current accepted cumulative review. The final segment is enforced by `audit_project.py`, since it has no following segment to trigger the preparation gate. Do not repeatedly re-watch every prior frame: inspect the current segment completely and use the hash-bound prior structured artifacts to check cumulative continuity and drift.

Before a wave becomes a review batch, run a dedicated identity-convergence pass. Normalize every record to one canonical `id`; merge duplicate IDs, aliases, overlapping evidence tracks, and repeated safe labels that refer to the same person. For every character visible in the batch, choose exactly one resolution: `confirmed`, `not_yet_revealed`, or `unresolved_after_evidence_review`. Confirmed characters need name evidence, person binding, and reveal time. Unresolved characters need the evidence sources actually checked, a reason, and an uncertainty item for the user. Rewrite the merged cues only after this pass.

## Iterative review

For work over 30 minutes, default to approximately 20-minute review batches assembled from analysis segments. Track approval per batch. Apply corrections to the bible and instructions for later waves. Approved batches are stable, but the final film-wide pass may propose changes; any meaning-changing merged revision requires final approval.

When the project stage is `awaiting_user_review`, freeze orchestration by default. Existing segments inside the current review range may be completed and merged, but do not create future work until approval/correction handling changes the stage. If the user explicitly waives batch pauses or all intermediate review, record the workflow override, leave `awaiting_user_review`, and continue without asking again.

## Film-wide audit

Run `scripts/audit_density.py`, `scripts/audit_narration_overlap.py`, and `scripts/audit_project.py` before each review batch and before final approval. Check aliases, repeated first introductions, cross-segment cause and effect, object continuity, location clarity, reveal order, observation and cue-density drift, growing cue length, dialogue similarity, duplicate visual beats, reused observations, generic cue reasons, duplicated overlap cues, contradictory observations, and unresolved low-confidence items. Supply the auditor the merged artifacts rather than asking it to re-watch the whole film from scratch.

After deterministic checks, run one independent film-wide density editorial review using [independent-density-review.md](independent-density-review.md) when delegation is authorized. Prefer a reviewer that did not draft any segment in the current batch. It reviews cross-segment imbalance, missing ordinary-story beats, action/credit clustering, semantic repetition, and fragmented actions; it cannot modify shared artifacts. Resolve findings centrally and rerun the review after any meaning-changing edit.
