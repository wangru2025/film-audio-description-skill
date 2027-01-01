# Anti-summary quality gates

Use these gates for long films and for any draft that begins explaining plot instead of describing images.

## Evidence gate

Create structured visual observations before candidate cues. Every normal cue must cite existing observation IDs and concrete evidence timestamps. Continuous action needs beginning/process/result evidence. Reject unsupported cues; an exceptional nonvisual editorial clarification must be labeled, justified, and presented for explicit review.

## Soundtrack-value gate

Ask: “What visible information does this add that the soundtrack does not already convey?” Reject a cue whose main source is dialogue, subtitles, transcript, synopsis, franchise knowledge, or model memory. In particular, do not narrate audible mission objectives, failed plans, broadcasts, causal explanations, or lists of steps. Describe visible gestures, screens, reactions, movement, spatial relationships, object state, and necessary on-screen text.

## Coverage gate

The complete scene table precedes drafting. Every scene has a visual observation or an explicit no-cue coverage record. Any gap longer than 60–90 seconds must be justified as visually stable or soundtrack-sufficient. Treat sparse contact sheets as indexes, not sufficient evidence. Inspect more densely around action, silent reactions, scene transitions, and object changes.

A no-cue record is not a waiver. It identifies the visible subject/state, why the image is stable, what the soundtrack already conveys, and evidence frames. It cannot cross a cut, entrance, exit, expression change, object transfer, or meaningful action. Repeated boilerplate such as “画面稳定、声音足够” is summary drift, not coverage.

## Drift gate

Compare each analysis segment with accepted earlier ones. Stop and re-analyze when observation density falls sharply, average cue length rises sharply while observations fall, large unexplained gaps appear, or prose becomes abstract and causal. Cue counts are not quotas: a quiet scene may need few cues, but it still needs evidence coverage. A 20-minute interval with only a handful of observations is not adequate analysis.

Segment duration is also not a quota. The normal 8–15 minute range protects long-film context quality, but a short work up to the configured limit may use one whole-film segment. Judge it by complete scene/evidence coverage, observation density, continuity, and cue quality. Do not mechanically split a valid whole-film package and reassign IDs solely because it exceeds 15.5 minutes.

Also stop when an instruction to “increase density” causes the opposite failure: one cue per shot, repeated descriptions of one continuous action, multiple cues tied to one visual beat, generic justifications, or spoken-time occupancy beyond the scene plan. Increasing density means recovering missing high-value beats, not narrating everything observed. Compare additions against the accepted draft and reject cues whose removal would not reduce understanding.

Before review, `qc/density-plan.json` covers every scene and has been editorially reviewed. Run `scripts/audit_density.py PROJECT --require-reviewed-plan`; investigate both over-budget scenes and below-target warnings rather than mechanically adding or deleting cues to satisfy a number.

## State gate

The coordinator merges proposed bible updates after each wave before issuing later work packages. Character, location, object, and story-state files cannot all remain empty after substantive analysis. Scene coverage, completed segment artifacts, merged draft coverage, script versions, per-batch approvals, and project stage must agree.

Run `scripts/audit_project.py PROJECT_DIR --report qc/project-audit.json`. A nonzero exit blocks review delivery, approval, synthesis, and mixing until hard failures are corrected. Similarity and synopsis-like language checks are conservative heuristics; review the cited cue and nearby dialogue rather than automatically deleting it.
