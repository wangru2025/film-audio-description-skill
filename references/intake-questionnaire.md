# Interactive intake

Ask no more than five short questions at a time. Give a recommended option and explain only the material tradeoff. Do not repeat already confirmed preferences.

## Round 0: supplied materials

First list discovered materials and ask only about ambiguous provenance or intended use. Accept media alone, or any combination of external SRT/ASS/VTT, dialogue scripts, cast-role lists, character/costume reference photos, speaker maps, shot lists, existing descriptions, and production notes.

- Reliable external SRT: use it as the primary dialogue/timing source after sampled synchronization and text checks. Do not run full ASR merely to recreate it; use ASR/VAD only for gaps, doubtful regions, or speech boundaries.
- Character photos plus a cast-role manifest: use them as a candidate gallery. Record image-to-name provenance, then verify the on-screen binding through visual continuity and film-local evidence. A filename alone is not proof.
- Unlabeled photos: ask who/what they represent or keep them as unknown references; never infer a canonical name from a face alone.
- Conflicts: the film is authoritative for timing and visible events. Report conflicts among film, SRT, cast list, photos, and transcript instead of silently choosing.

## Round 1: writing

1. **Description density**: medium-detailed (recommended), concise, or detailed. Medium-detailed covers characters, locations, important actions, plot-relevant expressions, and objects without narrating every visible item. Explain that this controls scene-level priorities and spoken-time ranges, not a fixed number of cues per minute.
2. **Character naming**: name once before first speech (recommended), repeat after scene changes, or only when voices are confusing. A scene-setting cue that already names the character satisfies first identification.
3. **Expressions**: only plot-relevant or marked changes (recommended), minimal, or detailed.
4. **Reveal policy**: preserve the film's reveal order (recommended). Never use model or actor recognition to reveal a concealed identity early.
5. **Opening and ending titles/credits**: opening companies/title/all opening credits plus principal ending cast/crew (recommended); opening only; all ending cast; complete ending roll; user-specified names/roles; or skip. Store the exact enum and any named selection. If selected, it is binding; never reinterpret “ending” as merely saying that credits roll.

## Round 2: audio and review

1. **Voice**: recommend by genre; offer the user's previous voice first when known.
2. **Dialogue overlap**: limited overlap (recommended), avoid where possible, or prohibit. Clarify that limited overlap permits editorial consideration of non-protected foreground dialogue/background voices after evidence review; it is not blanket approval and never auto-approves names, clues, commands, emotional lines, or other protected dialogue.
   Record a request to prohibit overlap as `preferences.dialogue_overlap: "prohibit"`. Under this setting check both draft and rendered timing against verified dialogue and dialogue subtitles. Preserve the established exception only for the linked translation. When timed descriptive captions or human annotations identify a sound that must remain clear, include its original ID, label, start/end and provenance in `timeline/subtitle-events.json` with `kind: "sound_effect"` or `"music"` and `protected: true`. Candidate slots and overlap audits honor these intervals. Missing annotations leave effects coverage unknown.
3. **Ducking during narration**: light with source clearly audible (recommended), medium, or strong. Duck only when narration speaks. With no narration, preserve the source at its original level regardless of whether the source contains dialogue, music, effects, ambience, or silence. Describe perceived sound rather than compressor jargon.
4. **Output bundle**: final mixed media plus review script; or recommend final mixed media, narration master, review/machine scripts, and QC report for serious production.
5. **Review**: for over 30 minutes recommend roughly 20-minute batches plus final merged approval; otherwise one full-script review.

## Round 3: final delivery

1. **Final media type and format**: video retaining the original picture, normally MP4 (recommended); audio-only MP3 for convenient listening; lossless audio WAV or FLAC for mastering; or another explicitly named format. Store `preferences.final_delivery.kind` as `video` or `audio`, and store the lowercase extension in `format`. Explain that audio-only output contains the original soundtrack plus description but no picture, while the independent narration master remains a separate optional deliverable rather than replacing the mixed soundtrack.
2. **Custom encoding only when needed**: for standard MP4/MP3/WAV/FLAC/M4A/OGG, use the skill's deterministic codec defaults. For any other container, ask for or recommend compatible audio/video codecs and record them; never assume that an arbitrary extension accepts AAC or stream-copied video.

For `medium_detailed` and `detailed`, independent density editorial review is a default production gate, not an opt-in question. Tell the user it will run without adding a user-approval pause and ask only whether they explicitly want to disable it. If disabled, record an `independent_density_review` waiver and the under/over-description risk. For `concise`, offer it as a recommended option. The reviewer never rewrites the script; it submits a separate evidence-bound review.

Ask whether to save choices as defaults only after the user chooses them. Do not silently promote a per-film choice to a durable preference.

## Adaptive questions

- Multiple audio tracks: ask which source track to use.
- Reliable subtitles: explain they replace redundant full transcription after synchronization/provenance checks and are not redundantly narrated.
- Foreign-language or dialect source: ask whether to retain original dialogue, use an available Chinese dub, or read verified Chinese translation subtitles. When the user supplies simultaneous Chinese translation subtitles and no Chinese dub is present, offer verbatim subtitle readout over the full original line as the recommended accessible path.
- Existing description track: ask whether to audit, supplement, or rebuild it.
- Silent or music-only work: replace dialogue questions with music and intertitle handling.
- Narrator/announcer-heavy work: clarify that episode narration, recaps, public-address announcements, broadcasts, and off-screen exposition are protected as foreground speech rather than treated as ambience.
