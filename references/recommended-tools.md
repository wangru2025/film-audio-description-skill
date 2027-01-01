# Recommended toolchain

These are practical recommendations, not hard dependencies. Equivalent local, cloud, commercial, or open-source tools are acceptable when they produce the required timestamps, visual evidence, natural speech, or validated media output. Record the selected tools and versions in the project QC report.

## Bundled workflow tools

- `scripts/prepare_segment.py`: default for selecting segment shots, slicing transcript context, extracting and hashing evidence frames, and creating the work package.
- `scripts/finalize_segment.py`: default for expanding compact agent analysis into canonical observations, cues, evidence proposals, manifests, and bible proposals while computing dialogue intersections.
- `scripts/render_review_srt.py`: creates the review SRT and evidence map from merged cues.
- `scripts/audit_project.py`: enforces evidence, identity, review, mix, and no-ad-hoc-code gates.
- `scripts/build_candidate_slots.py`: derives guarded dialogue-free candidate slots without treating music-only regions as unusable.
- `scripts/build_speech_presence.py`: creates the canonical conservative union of dialogue, transcript, VAD, and dialogue-subtitle speech indications.
- `scripts/analyze_speech_presence.py`: runs local Silero VAD on 16 kHz mono audio and writes `timeline/vad-events.json`.
- `scripts/analyze_speakers.py`: optional local pyannote.audio speaker-turn analysis; outputs anonymous speaker IDs only and requires authorized Hugging Face model access.
- `scripts/extract_evidence_clips.py`: extracts deterministic 2–8 second evidence clips around selected observations for high-motion review.
- `scripts/plan_density.py`: creates a scene-level density-plan scaffold that must be editorially reviewed before drafting.
- `scripts/audit_density.py`: checks scene budgets, required visual beats, duplicate beats, observation reuse, generic reasons, and adjacent repetition.
- `scripts/audit_narration_overlap.py`: checks draft estimates or measured audible intervals against classified speech events without treating ASR as truth.
- `scripts/prepare_density_review.py`: builds a hash-bound, read-only package for an independent density editorial reviewer.
- `scripts/audit_density_review.py`: verifies reviewer independence, artifact hashes, finding evidence, and coordinator resolutions.
- `scripts/accept_density_review.py`: validates a pre-bound reviewer submission and atomically promotes it; reviewers do not calculate hashes or overwrite stale reports.
- `scripts/transcribe_media.py`: Faster-Whisper transcription that streams progress and writes a recoverable partial timeline instead of printing the only copy to a terminal.
- `scripts/assemble_project.py`: mechanically merges finalized cues/evidence and registers the source with a computed 64-character hash.
- `scripts/retime_cue.py`: synchronizes a timing-only move across merged, segment, rendered, SRT, and map artifacts.
- `scripts/record_title_omission.py`: records a user-authorized title/credit omission with current script/SRT hashes instead of hand-copying approval fields.
- `scripts/prepare_incremental_segment_review.py` / `scripts/accept_incremental_segment_review.py` / `scripts/audit_incremental_segment_review.py`: enforce a cumulative independent review after every long-film segment and before the next segment begins.
- `scripts/import_subtitle_events.py`: imports verified Chinese dialogue-translation subtitles and links them to foreign-language/dialect source speech.
- `scripts/record_workflow_override.py`: records explicit user waivers of review pauses, approval, or other skill-level gates and optionally binds them to the current script hash.
- `scripts/synthesize_narration.py`: Edge TTS synthesis with measured, slot-aware adaptive rates.
- `scripts/build_narration_master.py`: deterministic full-duration narration master.
- `scripts/mix_audio_description.py`: final narration mix with narration-bounded ducking and exact source unity outside narration.
- `scripts/measure_mix_audio.py`: reproducible source-unity and signal-presence measurements.
- `scripts/automated_listening_review.py`: automated signal evidence only; never a substitute for human listening.
- `scripts/build_final_report.py`: composes independently generated QC evidence.

These tools exist so coordinating and segment agents spend their context on watching, reasoning, and writing. Do not replace them with per-segment Python, PowerShell, shell, or batch scripts. Extend a bundled tool with tests when a recurring capability is genuinely missing.

## Media inspection, extraction, and mixing

**Recommended:** FFmpeg and FFprobe.

Use FFprobe to enumerate programs, video/audio/subtitle tracks, codecs, frame rate, sample rate, channel layout, duration, and language metadata. Use FFmpeg to extract a 16 kHz mono analysis track, keyframes/contact sheets, clips for difficult action, a narration master, and the final mix.

Preserve the video stream with stream copy when compatible with the output container. Use a temporary output and verify it before promotion. FFmpeg filters such as `sidechaincompress`, `amix`, `adelay`, `asplit`, and `alimiter` are useful, but explicitly verify signal routing: the narration bus must feed both the audible mix and the ducking controller.

## Speech transcription and voice activity

**Recommended local transcriber:** Faster-Whisper.

Request word timestamps, known source language when reliable, and VAD filtering. For Chinese content, a medium or larger model generally improves names and sentence boundaries, while smaller models reduce CPU/GPU cost. Treat transcription as evidence, not truth: correct names, homophones, speakers, and terminology against subtitles, visuals, and the character bible.

**Alternatives:** OpenAI speech-to-text APIs, Whisper implementations, platform subtitle extraction, or another ASR system that supplies dependable segment or word timestamps.

Use a separate VAD system when the transcriber does not expose speech regions. Absolute silence detection alone is not a dialogue detector because films often contain continuous music and ambience.

**Recommended local VAD:** Silero VAD (`silero-vad`). Run `scripts/analyze_speech_presence.py PROJECT` after extracting or selecting a 16 kHz mono analysis track. It supplies occupied speech intervals, not speaker identity or semantic dialogue classification. Keep VAD intervals in the conservative speech union even when ASR text is wrong.

**Recommended optional speaker backend:** `pyannote.audio` Community-1 for anonymous speaker turns, overlap detection, and speaker continuity. Run `scripts/analyze_speakers.py PROJECT` only after installing the optional package and authorizing the required Hugging Face model. The tool writes anonymous `speaker_id` values and must not bind them directly to canonical characters. If model authorization is unavailable, continue with Silero VAD plus ASR and disclose missing diarization.

Hugging Face login and gated-model authorization are separate. A valid read token may query model metadata yet still receive HTTP 403 for `config.yaml` until that token's account accepts or is granted the conditions on the exact `pyannote/speaker-diarization-community-1` model page. Never store a token in the project, command examples, logs, or repository; use the Hugging Face credential store.

**Word alignment:** WhisperX is optional for word-level alignment and diarization-assisted timestamps. It does not replace VAD; use it to refine time boundaries, not as the sole source of speech truth. It may require a separate model download and its overlap/diarization results require review.

On Windows, the configured local packages are CPU-compatible `silero-vad`, `torch`, `torchaudio`, `pyannote.audio`, and `whisperx`. Package installation and model authorization are separate: setting the user's HTTP/HTTPS/SOCKS proxy enables downloads but does not authorize Hugging Face models.

The repository records the tested package set in `requirements-local.txt`. The current machine was configured with the user's proxy environment for package download; the proxy was not persisted as a global system setting.

## Scene and shot detection

**Recommended lightweight options:** FFmpeg's scene-change filter or PySceneDetect.

Use scene detection to propose boundaries and keyframes, then revise boundaries around dialogue and action continuity. Do not split a feature film into rigid equal durations without checking scenes. Fixed-interval sampling is useful for a film-wide overview but must be supplemented around fast action, object transfers, entrances, edits, and uncertain events.

## Visual understanding

**Recommended:** a capable multimodal model that accepts ordered images or short video clips.

Provide timestamped frames in temporal order. Use sparse sampling for stable dialogue scenes and denser frames or short-video analysis for fights, chases, gestures, object exchanges, camera reveals, and cause-and-effect actions. Ask the model for structured observations before polished narration.

No single model needs to ingest an entire feature film at once. Combine deterministic scene/shot processing, contact sheets, short clips, and a shared film bible.

## Natural speech synthesis

**Recommended accessible prototype tool:** Microsoft Edge TTS via the `edge-tts` Python package.

Suggested Mandarin voices:

- `zh-CN-XiaoyiNeural`: lively delivery suited to animation, comedy, and family material.
- `zh-CN-XiaoxiaoNeural`: warmer, steadier delivery suited to drama and documentary.

Measure the actual generated audio duration. Use adaptive speech rate, normally within `+10%` to `+40%`; rewrite rather than accelerating beyond that. Cache narration by voice, rate, and text so timing or mixing changes do not require unnecessary regeneration.

**Alternatives:** Azure AI Speech, another natural neural TTS provider, a licensed studio voice, or user-supplied narration. Confirm licensing, redistribution terms, account requirements, and network availability for the chosen provider. Do not fall back to an obviously synthetic operating-system voice when the user requested natural speech.

## Subtitle and on-screen text support

Prefer embedded or sidecar subtitles when present, but verify their timing and wording. Recommended extraction tools include FFmpeg/FFprobe and subtitle-specific utilities appropriate to the format. For burned-in text, use OCR only as supporting evidence and visually verify plot-critical messages, signs, dates, or names.

## Quality control

**Recommended:** FFprobe plus the included `audit_cues.py` and `verify_output.py`.

Also use FFmpeg loudness/volume analysis or an equivalent audio meter to inspect clipping, narration level, source audibility during narration, and unity source level outside narration. Container and stream checks alone cannot prove that narration is actually audible. Sample cue and non-cue intervals from the final rendered audio.
