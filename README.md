# Film Audio Description Skill

[简体中文](README.zh-CN.md) | English

[Changelog](CHANGELOG.md)

An interactive Codex skill for producing reviewable Chinese audio description for short videos and feature-length films.

The skill inventories the film and any supplied SRT, cast lists, character/costume photos, or production notes; then it analyzes only what those trusted materials do not already provide. It maintains visual evidence and character continuity and creates a standard SRT narration script for review. Review/approval is the default, but an explicit user instruction may waive any skill-level pause or gate; the waiver is recorded and bound to the current script rather than mislabeled as approval.

## Highlights

- Accessible, time-coded Chinese audio-description scripts
- Review and approval by default, with explicit user-controlled workflow waivers
- Standard SRT review delivery with a machine-readable evidence map
- Material-aware workflow: validated dialogue SRT can replace full ASR, while labeled cast references accelerate identity binding
- Scene-aware feature-film segmentation and subagent orchestration
- Evidence-linked observations and cues, with anti-summary quality gates
- Project audit for dialogue restatement, sparse coverage, continuity-state failures, and long-film drift
- Scene-level density planning and checks for duplicate visual beats, generic reasons, reused observations, and excessive spoken occupancy
- Evidence-based classification of ASR/subtitle intersections instead of automatic movement or fabricated overlap approval
- A hash-bound conservative speech-presence union across dialogue, transcript, VAD, and dialogue subtitles
- Optional authorized independent density subagent review with read-only scope, artifact hashes, and required finding resolutions
- Verbatim Chinese translation-subtitle readout over linked foreign-language or dialect speech when no Chinese dub is present
- Film-local character identification, compact slot-aware writing, and dialogue-safe placement/mixing rules
- Enforced opening/logo/title/credit coverage when selected in the questionnaire
- Character naming, reveal-order, object, location, and continuity tracking
- Natural neural narration with measured duration and adaptive rate
- Narration-only soundtrack ducking: source audio stays at its original level whenever narration is not speaking
- Questionnaire-controlled final delivery as video (MP4 by default), mixed MP3, lossless WAV/FLAC, M4A/OGG, or an explicitly configured custom format
- Cue overlap, output duration, stream, and container validation helpers
- Durable transcription, stable evidence IDs, deterministic project assembly/retiming, and pre-bound independent-review handoff tools
- Per-segment cumulative long-film review that checks each completed segment against all accepted prior state before later work begins

## Requirements

- Codex with skill support
- Python 3.10 or newer
- FFmpeg and FFprobe on `PATH` for media work and output verification
- A natural TTS provider for narration; the workflow recommends Microsoft neural voices but does not lock production to one provider
- Optional speech-to-text and scene-analysis tools appropriate to the production environment
- For optional pyannote diarization: a Hugging Face read token whose account has accepted the Community-1 gated-model conditions

The skill includes a non-binding [recommended toolchain](references/recommended-tools.md), including FFmpeg/FFprobe, Faster-Whisper, FFmpeg scene detection or PySceneDetect, multimodal visual models, and Microsoft Edge TTS. Equivalent tools are welcome when they satisfy the same timing, quality, and validation requirements.

Install the complete tested Python toolchain with `python -m pip install -r requirements-local.txt`. This includes Edge TTS, local VAD, optional diarization/alignment backends, and the YAML dependency used by skill validation. FFmpeg and FFprobe must still be installed separately and available on `PATH`.

## Install

### Ask Codex to install it

In Codex, say:

```text
Use $skill-installer to install the skill from
https://github.com/wangru2025/film-audio-description-skill
and name it film-audio-description.
```

The installed skill is available on the next turn.

### Use the bundled Codex installer directly

macOS or Linux:

```bash
python ~/.codex/skills/.system/skill-installer/scripts/install-skill-from-github.py \
  --repo wangru2025/film-audio-description-skill \
  --path . \
  --name film-audio-description
```

Windows PowerShell:

```powershell
python "$env:USERPROFILE\.codex\skills\.system\skill-installer\scripts\install-skill-from-github.py" `
  --repo wangru2025/film-audio-description-skill `
  --path . `
  --name film-audio-description
```

The installer refuses to overwrite an existing `film-audio-description` directory. Remove or rename an older installation first if you intentionally want to replace it.

### Manual installation

Clone the repository into the Codex skills directory:

```bash
git clone https://github.com/wangru2025/film-audio-description-skill.git \
  ~/.codex/skills/film-audio-description
```

On Windows PowerShell:

```powershell
git clone https://github.com/wangru2025/film-audio-description-skill.git `
  "$env:USERPROFILE\.codex\skills\film-audio-description"
```

Restart Codex or begin a new turn after installation.

## Use

Invoke the skill explicitly:

```text
Use $film-audio-description to create audio description for /path/to/movie.mp4.
```

The normal workflow is:

1. Inspect media tracks and duration.
2. Ask a short questionnaire with recommended settings.
3. Map the complete film. Long works normally use scene-aware 8–15 minute segments; a work up to about 30 minutes may remain one end-to-end formal segment when evidence coverage is adequate.
4. Deliver a standard review SRT plus an evidence/uncertainty map unless the user explicitly waived review.
5. Wait for corrections/approval by default, or record the user's workflow waiver and continue.
6. Synthesize narration, build the narration master, render with the included mixer, measure signals, complete or explicitly waive real listening, and verify the finished output.

## Safety and production boundaries

- User approval is the default before batch TTS or mixing; an explicit user waiver may replace this skill-level gate.
- Approval is bound to hashes of both reviewed artifacts. A waiver is stored separately with its scope, verbatim instruction, and current script hash.
- A meaning-changing edit invalidates prior approval or a hash-bound waiver; a still-active standing override may be rebound within its recorded scope without asking again.
- Narration cues must not overlap each other.
- Normal cues must cite concrete visual observations; dialogue and plot exposition are not substitutes for visual evidence.
- Run `scripts/audit_density.py`, `scripts/audit_narration_overlap.py`, and `scripts/audit_project.py` before review and after measured TTS timing.
- Source audio is ducked only while narration speaks; dialogue-free passages are never automatically attenuated.
- Final output is rendered to a temporary target and promoted only after validation.
- Users are responsible for having the rights and permissions required to process and distribute source media.

## License

MIT. See [LICENSE](LICENSE).

Current release: `v0.8.0`.
