# Independent density editorial review

Use this pass after the merged draft passes deterministic density checks and before review delivery, approval/waiver-bound synthesis, or mixing. It addresses editorial under/over-description that numerical gates cannot reliably decide.

## Independence and write scope

When subagent delegation is available and explicitly authorized, assign a reviewer that did not produce the reviewed cues. Run `prepare_density_review.py` for every round; it archives stale reports and creates `qc/density-review-request.json` plus `qc/density-review-submission-template.json`, already bound to the exact package hash and request ID. The reviewer receives those files and this reference. It fills a copy at `qc/density-review-submission.json`; it does not calculate hashes or overwrite the canonical report. The coordinator accepts it with `accept_density_review.py`, which validates and atomically promotes it to `qc/density-editorial-review.json`. It must not edit:

- `script/merged-draft.json` or review SRT/map;
- observations, evidence indexes, Bible files, or density plan;
- project state, approvals, workflow overrides, audio, or output files.

The coordinating/producing agent owns all revisions and writes `qc/density-review-resolution.json`. `reviewer.id` must differ from the package `producer_id`. Do not manufacture a subagent report when delegation is unavailable. Record the limitation and obtain an explicit `independent_density_review` waiver if production must continue without it.

## Reviewer task

Judge what a listener could recover from the timed dialogue text and cue text. Cite the exact spoken words for a disputed identity, change of location or direction. Compare those words with the observation afterwards. If only the observation says the person returned, report the return as missing. Check whether one concrete replacement can convey the fact in an existing slot before asking for another cue. Use existing transcript, subtitle, VAD and measured timing records. These provide no basis to claim personal listening or to identify unmarked sounds.

Review the film as an editor, not as a quota checker. Compare scenes, observations, no-cue records, existing cues, speech occupancy, and the pre-draft density plan. Inspect ordinary story development as closely as action peaks, montages, openings, and credits. Review rolling 60–120 second passages and the first, middle, and final thirds. Complete one `scene_review_coverage` entry for every requested scene and all three `distribution_review` checks. A bare `pass` with no findings is invalid unless these fields prove that ordinary story development and long silent windows were actually inspected.

The request lists every zero-description 90-second window. Complete its pre-bound `silent_window_reviews` entry with `soundtrack_sufficient`, `cue_missing`, or `no_distinct_visual_value`, plus a concrete reason and evidence IDs. Any `cue_missing` makes a `pass` verdict invalid. Do not infer adequacy merely from dialogue occupancy: check what visible activity, relationships, expressions, locations, objects, setup, and results remain inaccessible.

Allowed finding types:

- `under_described`: a soundtrack-insufficient visual beat is missing;
- `over_described`: low-value detail or excessive occupancy;
- `duplicate_meaning`: different text repeats the same accessible fact;
- `fragmented_action`: one action/result is split into too many cues;
- `scene_imbalance`: description clusters or collapses across the film;
- `soundtrack_redundancy`: dialogue/effects already communicate the fact;
- `missing_transition`: location/time/person relationship change is unclear;
- `unjustified_gap`: a long gap lacks a concrete no-cue explanation;
- `credit_overload`: credit reading crowds out the work or protected sound.

Do not recommend a cue solely to satisfy a count, gap number, or stylistic preference. Every finding cites a scene or interval plus cue IDs, observation IDs, or evidence IDs. Recommendations are `add`, `remove`, `merge`, `rewrite`, `keep`, or `inspect_more`.

## Review report

```json
{
  "schema_version": 1,
  "package_sha256": "...",
  "reviewer": {
    "kind": "independent_subagent",
    "id": "density-reviewer-001"
  },
  "verdict": "revise",
  "findings": [
    {
      "id": "density-001",
      "severity": "high",
      "type": "under_described",
      "scene_id": "scene-007",
      "interval": [377.1, 420.1],
      "cue_ids": [],
      "observation_ids": ["segment-001-obs-0023"],
      "evidence_ids": ["segment-001-ev-0091"],
      "reason": "A silent object transfer changes the next action but is absent from the draft.",
      "recommended_action": "add"
    }
  ]
}
```

`verdict` is `pass` or `revise`. A report cannot claim `pass` while containing high/medium findings.

## Coordinator resolution

```json
{
  "schema_version": 1,
  "resolutions": [
    {
      "finding_id": "density-001",
      "decision": "accepted",
      "reason": "Added one cue at the verified visual beat and reran timing audits."
    }
  ]
}
```

Decisions are `accepted`, `rejected`, or `modified`; every high/medium finding requires a concrete reason. `accepted` or `modified` means the current artifact must change and therefore cannot pass the current review: apply the change, regenerate the package, and run a new independent review. A final current report may pass with no high/medium findings, or with a specifically reasoned `rejected` finding. Run `scripts/audit_density_review.py PROJECT --required` before delivery/synthesis.
