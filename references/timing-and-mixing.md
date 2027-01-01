# Timing and dialogue-safe mixing

## Build a speech-aware timeline

Combine reliable subtitle timings, ASR, voice activity, waveform inspection, and listening. ASR text may be wrong; use it to locate speech, then verify important lines by ear or subtitle. Mark dialogue, breaths that belong to a line, narratively important effects, music transitions, and intentional silence. Add modest guard margins around dialogue boundaries, normally about 150–300 ms, then adjust by listening rather than treating the margin as law.

Construct the occupied-speech timeline as the union of every available speech indication. Keep broad transcript/VAD intervals when a cleaned dialogue timeline contains only fragments. A candidate gap is verified only when subtitles/dialogue events, transcript, VAD, and listening evidence available for that region all support silence. Source disagreement produces an unresolved interval, never a safe slot.

For each cue, record the visual-event time, available slot, actual synthesized file, measured audible start/end (silence trimmed), voice/rate, nearby dialogue/effects, overlap permission, placement decision, and temporal displacement. Derive overlap from the audible interval intersected with subtitle/VAD/dialogue intervals; never trust a hand-written `nearby_dialogue: false`. A gap is usable only when narration plus natural entry/exit fits; do not force a cue into numeric silence if it clips a syllable, laugh, gasp, door slam, reveal sting, or other meaningful sound.

## Placement order

Try these options in order:

1. Place the cue in a genuine nearby gap while keeping it close enough to the visual event.
2. Rewrite to retain subject + concrete action and remove lower-priority detail.
3. Split only when two visual moments naturally support two cues.
4. Increase speech rate modestly after measuring the actual voice; stay within the approved maximum.
5. If the user permits limited overlap, overlap only the least important portion of dialogue or ambience and record why it was necessary.

For an overlap, store every attempted move/rewrite/split/rate result. “Necessary overlap” without failed earlier attempts is not sufficient. Build `timeline/dialogue-events.json`; mark names, numbers, first identifications, clues, punchlines, whispers, emotional lines, commands, and scene-critical lines as `protected`. Protected dialogue cannot overlap narration unless the user explicitly approves that exact exception during review.

Do not equate ASR with dialogue truth, but do treat a broad transcript speech interval as occupied audio until disproved. For each intersection, apply [density-and-overlap-control.md](density-and-overlap-control.md): distinguish protected/unprotected foreground dialogue, likely ASR error, background speech or lyrics, non-speech audio, and unresolved evidence. Store checked sources, verification result, decision, and reason. A detected intersection begins as `detected_unreviewed` with `pending_review`; tools and models must not turn it into `limited_user_approved`.

Verified Chinese translation-subtitle readouts are the deliberate exception to dialogue avoidance. They may span the full linked foreign-language/dialect line and do not need a failed-move history. Validate source language, absence of a Chinese dub, subtitle timing/text/translation, exact cue text, and source-dialogue linkage before granting `translation_readout_exception`.

Never cover a character's first identification, key name/number, punchline, whispered clue, emotional confession, command that drives action, or line needed to understand the next scene. Avoid starting narration and dialogue on the same instant. If an approved overlap is unavoidable, prefer a dialogue tail or redundant phrase, keep the original speech intelligible, and review the mixed result by listening—not waveform alone. User permission for “limited overlap” is not blanket permission to narrate across dialogue.

Apply the same protection to narrator, announcer, recap, premise, broadcast, and off-screen expository speech. A title/logo/credit on screen does not authorize narration over an audible announcer or episode narration. When a title and visual action share a short interval, prioritize the protected source speech, then read only indispensable text in a later genuine gap or omit it with the configured/user-approved title scope.

## Gain automation and ducking

Use the narration's actual audible envelope—not the whole export duration—as the control signal. Apply smooth automation only inside narration. Initial light ducking is a starting point, not a quality result: measure every cue and require the configured narration-over-ducked-source clarity margin (default at least +3 dB). If a cue fails under loud music or effects, deepen ducking for that cue or revise placement before raising narration gain; keep the source recognizable and avoid clipping. Short cues need special attention because ramps consume much of their duration.

Outside actual audible narration, source gain is exactly unity. Contain attack and recovery ramps inside the audible cue interval; do not leave a ducked release tail after narration ends. Do not lower the whole film, do not duck because dialogue is absent, and do not let padded control silence hold the compressor open. Route narration audibly to the final mix as well as separately to the control path. Keep source, narration master, control envelope, and mixed output separable for revision.

Use `scripts/mix_audio_description.py PROJECT OUTPUT` for the final render. Its attack and recovery ramps are contained inside each actual audible narration interval, so there are no ducking tails in narration-free film. It renders a `.partial` file, checks the audio/video streams, atomically promotes the result, records hashes and the exact FFmpeg command, and advances the project to `mixed`.

Match `OUTPUT` to `preferences.final_delivery`: video outputs retain the source picture and replace its audio with the mixed soundtrack; audio-only MP3/WAV/FLAC/M4A/OGG outputs contain the same complete mixed soundtrack without a video stream. MP3 defaults to 192 kb/s, WAV/FLAC are lossless, M4A defaults to AAC, and OGG defaults to Opus. Any other format requires explicit compatible codec fields. Never deliver the narration-only master when the user requested an audio-only mixed film.

Export the actual duck envelope with `duck_start`, `narration_audible_start/end`, `duck_end`, and `unity_restored_at` for each cue. Bound attack/release by the selected settings; joined tails may not create continuous attenuation between cues unless narration itself is continuous. Measure non-narration regions against source to catch permanent or overlong reduction.

## Dialogue-protection verification

Listen to every cue that overlaps or sits within one second of dialogue, every rate over `+25%`, every cue dense with proper names/numbers, plus samples from ordinary cues. Record cue ID, listened interval, reviewer, result, required change, and successful re-listen after change. Compare source and mix at the beginning, middle, and end. Confirm that words remain understandable, effects retain their function, narration is audible, and source returns to unity. A checklist written by the producing model is not a completed human/user listening approval; unresolved required listening keeps QC incomplete. Move or rewrite a failing cue; stronger ducking is not the default fix.

After TTS, rerun the overlap audit with silence-trimmed `audible_start` and `audible_end`. A cue may become unsafe because real speech is longer than its review estimate; conversely, a draft warning may disappear when the actual file is shorter. Reclassify from evidence instead of preserving the draft decision blindly.
