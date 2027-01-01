# Density planning and speech-overlap decisions

Use this protocol before drafting, whenever the user asks to increase or reduce density, and again after TTS produces measured audible intervals.

## Plan density before writing cues

Density is an editorial allocation problem, not a cue-count target. Create or review `qc/density-plan.json` before drafting. For every scene, record:

- scene function: dialogue-driven, visual action, establishing/transition, mixed narrative, montage, or titles/credits;
- visual beats that the soundtrack does not reliably communicate;
- visual beats already covered by accepted cues;
- cue-count and spoken-time ranges appropriate to that scene;
- dialogue occupancy, protected sounds, and usable candidate slots;
- any deliberate omission or density override and its reason.

Do not derive density from elapsed time alone. A quiet visual sequence may need several cues; a long dialogue scene may need none. Observation coverage proves that the scene was analyzed, but it does not create a quota to narrate every observation. For every ordinary/non-action scene, complete `ordinary_story_value_review`: `cue_required`, `soundtrack_sufficient`, or `no_distinct_visual_value`, with a concrete reason and observation/evidence IDs. For `soundtrack_sufficient`, cited observations must belong to that scene, be marked `sound_sufficient`, and contain `sound_conveys`; the plan separately lists `soundtrack_conveys`, `remaining_visible_information`, and `remaining_visual_value`. If any remaining visible activity, relationship, spatial/object state, expression, transition, setup, or result has accessibility value, set `remaining_visual_value: cue_required` and change the scene decision to `cue_required`. Generic phrases such as “对白充分”, “无重要信息”, or “无需口述” are not evidence. A scene may still contain a long cue-free interval only when this evidence chain proves why the visuals are stable or the soundtrack is sufficient; otherwise `max_unexplained_gap_seconds` is a real audit gate.

Create and editorially review the plan before drafting the cues it controls. Record its basis independently of the proposed cue count. Do not tune `target_cues`, `target_spoken_ratio`, or `max_unexplained_gap_seconds` after seeing the draft merely to make the draft pass. Revisions to the plan require a visual/soundtrack reason, not “the current script contains this many cues”.

Check distribution beyond per-scene totals. Inspect rolling 60–120 second passages and the first/middle/final thirds. A draft is imbalanced when narration is mostly absent from ordinary story development but clusters in action peaks, montages, or credits, even if each scene remains below an upper limit. In a review-ready plan, severe third-of-film imbalance is a hard failure until ordinary scenes are supplemented or individually justified with evidence. Correct missing high-value beats and remove low-value clusters; do not average the problem away across the film.

## Treat density changes as incremental editing

When an existing draft is present, compare against it before proposing additions. Each new cue must identify:

- `visual_beat_id`: one stable, distinct visible change;
- `added_value`: what a listener loses if the cue is absent;
- `soundtrack_gap`: why dialogue, effects, ambience, or music do not already convey it;
- `reason`: the specific editorial reason, not a generic template;
- whether it replaces or supersedes an earlier cue.

Reject a proposed cue when it merely restates an accepted cue, divides one visual beat into several sentences, describes another camera angle of the same state, repeats a character/location/object introduction, or explains a result already conveyed by the prior cue and soundtrack.

Do not use “补充声轨未明确传达的可见信息” as a finished reason. State the actual missing information, such as “无对白交代升降平台把乐迪送入地下机库”.

Before accepting additions, read adjacent cues as a scene passage. Prefer one cue that carries a complete visual beat over several short cues describing its setup, continuation, and already-understood result. Split only when separate visible moments independently matter.

## Speech intersection is a warning, not a verdict

ASR text and timing can be wrong. An intersection does not automatically require moving the cue, and it never grants permission to overlap. A broad transcript/VAD speech interval is nevertheless occupied audio until inspection disproves it; fragmented dialogue events must not manufacture a false safe gap. Classify every intersection using subtitle timing, ASR/word timing, VAD, waveform/audio inspection, and listening as available:

Build speech occupancy from the **union**, not the intersection, of available sources. A `verified_gap` requires agreement that the whole cue interval and its guard margins are speech-free. If a curated dialogue event covers only a fragment of a broader transcript/VAD interval, preserve the broader interval. If subtitle, transcript, VAD, or listening disagree, the interval is `unresolved`, not safe.

Foreground speech includes on-screen dialogue, off-screen dialogue, narrator/announcer voice, episode recap or premise narration, public-address announcements, radio/television presenters, audible phone/video messages, and foreground lyrics. Protect narrator/announcer lines that establish title, episode premise, character identity, location, clue, or transition. A visual title or credit cue must yield to such speech just like any other description cue.

- `confirmed_protected_dialogue`: names, numbers, clues, commands, punchlines, emotional lines, first identifications, or dialogue needed for the next scene;
- `confirmed_unprotected_dialogue`: genuine foreground dialogue without a protected payload;
- `likely_asr_error`: no speech is confirmed, or ASR timing/text is demonstrably false;
- `background_speech_or_song`: background voices, television/radio chatter, chant, or lyrics that are not foreground dialogue;
- `non_speech_audio`: music, effects, breaths, laughs, or other sound incorrectly represented as speech;
- `translated_subtitle_readout`: verified Chinese translation subtitles for foreign-language or target-incomprehensible dialect speech with no usable Chinese dub;
- `unresolved`: evidence is insufficient or conflicting.

For every intersecting cue, record `overlap_review` with classification, checked evidence sources, verification result, decision, and reason. Legal decisions are `keep`, `move`, `rewrite`, `split`, `omit`, `ask_user`, and `read_translation` for the verified translation exception.

Apply these decision rules:

1. `confirmed_protected_dialogue`: move, shorten, rewrite, split, or omit. Keeping the overlap requires an immutable approval for that exact cue/dialogue exception.
2. `confirmed_unprotected_dialogue`: try a nearby verified slot, compression, or a natural split first. Keep only when limited overlap is allowed, attempts are recorded, and intelligibility will be checked in the mix.
3. `likely_asr_error`: normally keep the timing, record why the ASR is wrong, and flag uncertainty when the evidence is not conclusive. Do not move merely because an ASR segment exists.
4. `background_speech_or_song`: preserve it when narratively important; otherwise a short limited overlap may remain after recording the editorial reason and later listening check.
5. `non_speech_audio`: do not treat it as dialogue, but protect reveal stings, meaningful effects, musical transitions, laughter, gasps, and intentional silence.
6. `unresolved`: do not silently choose. Inspect/listen again or present a focused user review item.

### Chinese translation subtitle exception

A translation readout is not ordinary description. It may fully cover the corresponding foreign-language/dialect source speech when all of these are true:

- the source dialogue event records a non-target language or a dialect not expected to be intelligible to the target listener;
- no usable Chinese dub or spoken translation already conveys the line;
- `timeline/subtitle-events.json` contains verified Chinese `dialogue_translation`, `simultaneous_translation`, or `translated_dialogue` events linked to the source dialogue IDs;
- the cue text matches the referenced Chinese subtitle text, apart from punctuation/spacing needed for speech;
- the cue cites `source_dialogue_event_ids` and `subtitle_source_ids` and uses decision `read_translation`.

Do not force this cue into a dialogue-free slot and do not require failed placement attempts: overlapping the original line is the purpose. Do not combine the translated line with visual description, embellishment, plot explanation, or a second translation. If the subtitle is unverified, the source language is unclear, or a Chinese dub exists, the exception is invalid and normal overlap rules apply.

Translation readouts are accessibility dialogue, not visual-description density. Report them separately and exclude their cue count/spoken time from scene description budgets, while still checking narration-to-narration overlap and TTS fit.

`limited_user_approved` and equivalent labels are evidence claims. A model or script must never create them from an intersection. General permission for “limited overlap” is not approval of a protected line.

A workflow waiver is also not overlap permission. `batch_review_pause`, `final_script_review`, and `pre_synthesis_approval` only remove pauses/approvals. They do not change speech occupancy, classification, or density requirements. Waive overlap/density/QC only when the recorded user instruction explicitly covers that exact gate.

## Draft-stage and rendered-stage checks

Before review delivery:

1. Use `timeline/candidate-slots.json` or generate it with `scripts/build_candidate_slots.py`.
2. Run `scripts/audit_density.py PROJECT --require-reviewed-plan`.
3. Run `scripts/audit_narration_overlap.py PROJECT`.
4. Resolve errors; expose protected or genuinely unresolved exceptions in the review materials.

After TTS:

1. Trim/measure each cue's actual audible interval.
2. Recompute intersections with `scripts/audit_narration_overlap.py PROJECT --cues ... --rendered`.
3. Revisit any classification changed by the measured duration.
4. Re-render moved or rewritten cues and audit again.
5. Require listening for every retained overlap and every cue within one second of foreground dialogue.

Moving timing is not the default response. The default response is to determine what sound is actually present and whether the cue remains editorially necessary.
