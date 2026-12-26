---
name: Anime-Subtitle
description: Turn an anime or video file into timestamped subtitles, with optional localization, quality checks and a transparent processing report.
summary: Main entry point for the complete Anime-Subtitle video-to-subtitle workflow.
version: 0.1.0
tags:
  - anime
  - video
  - subtitles
  - transcription
  - localization
keywords:
  - video to SRT
  - anime subtitles
  - timestamped transcription
  - subtitle translation
use_cases:
  - Generate subtitles from a user-provided anime or video file.
  - Localize and quality-check an existing or newly generated subtitle file.
---

# Anime-Subtitle

## Purpose

This is the primary user-facing workflow. The user provides an anime/video file and receives timestamped subtitles (SRT or WebVTT), optional localization, quality findings, and a truthful processing report. Coordinate the work as one job; do not make the user manually combine the supporting Skills.

Use only capabilities actually available in the connected agent. This Skill does not provide or train an AI model.

## Non-negotiable rules

- Preserve the original media. Never overwrite source files or existing subtitle files.
- Keep processing local by default. Do not upload media or use any external network service by default. Do not invoke paid Agensi tools, paid APIs, subscriptions, or paid hosted services; they are outside this project's zero-cost requirement. Any non-paid external processing or media transfer requires advance disclosure of destination, purpose and privacy implications, plus explicit user consent.
- Do not install packages, download model weights, or fetch binaries without separate explicit consent. A missing dependency is a blocker, not permission to install it.
- Do not search the user's folders. Work only with the media attachment or exact local path the user selected.
- Do not assume Python, shell/subprocesses, FFmpeg, FFprobe, Faster-Whisper, model weights, frame access, OCR, or output-file delivery are available.
- Never fabricate dialogue, speaker identity, language, confidence values, timestamps, or successful processing stages. Approximate timestamps must be labeled as approximate and must not be presented as precise ASR output.
- If no supported, permitted speech-to-text route is available, stop before transcription and explain the blocker. Do not return an invented or empty subtitle file as a successful result.

## Workflow

### 1. Understand the request and input

- Identify the exact user-provided video/audio attachment or explicitly selected local file. Do not infer a path or inspect unrelated files.
- Unless the user specifies otherwise, use the spoken language as the subtitle language and SRT as the default output.
- Translation/localization is optional. Ask for the target language only when the user requests translation but has not specified it.
- Record the requested output format and any stated style, terminology, or episode context.

### 2. Run a capability preflight

Before attempting local media processing, fetch the exact shared file `scripts/agensi_runtime_probe.py` from this Skill pack and execute it unchanged using the connected agent's documented script runner. Agensi has the connected agent write each fetched script unchanged to a temporary file, execute it, and remove it afterward. Use that normal script-execution flow; do not assume or invent a persistent package path, and do not copy, retype, shorten or edit the script.

Run the base diagnostic first. Run its optional `--media` check only when the user has selected an exact local path that the agent can access. The probe reads metadata only; it does not extract audio or transcribe.

Report each relevant result as **available (basic check passed)**, **unavailable**, or **not tested**. Package discovery is not proof that a package imports, model weights are present, or inference will run.

### 3. Select a permitted processing route

Proceed only when the connected agent can demonstrate one of these routes:

1. **Local route:** the exact media file is accessible; required local media tools and speech-recognition runtime are available; the required model weights are already present or have been separately approved; and the expected processing fits observed resource limits.
2. **Native agent route:** the connected agent explicitly exposes the supplied media to an existing audio/video-capable model or tool that can return evidence-based timestamps. Use only the agent's existing permitted capabilities. Do not invoke paid Agensi media tools or silently transfer the media to another provider.

Do not treat FFmpeg availability, package discovery, or a model's general language ability as proof of speech transcription. Do not choose an online fallback automatically. If neither route is demonstrably available, stop and provide the precise capability gap and the safest next step.

### 4. Transcribe and reconcile

When a valid route is available:

- Preserve the original media and work in a bounded temporary/output location.
- Inspect audio streams and duration before processing. For long media, process bounded chunks with overlap if the chosen engine supports it.
- Preserve the engine's genuine segment timestamps, language information and confidence metadata where supplied. Never invent numeric confidence.
- Reconcile overlapping chunk boundaries carefully; do not silently delete repeated speech. Flag clipped, masked, overlapping, unclear or low-confidence dialogue for review.
- Distinguish spoken dialogue from music, effects and on-screen text. Do not create SDH captions or bilingual subtitle output; those are outside the approved scope.
- Maintain provenance for each processing stage and report partial failures instead of hiding them.

### 5. Generate and quality-check subtitles

- Generate SRT or WebVTT from actual timestamped transcription segments. Do not estimate cue times from transcript length.
- Keep cue order, non-empty text, valid timing, and stable cue identity. Avoid overlaps unless simultaneous speech genuinely requires them.
- Use the supporting subtitle QA/timecode tools when available; run structural and timing checks and report any readability checks that were actually performed.
- If translation is requested, preserve cue IDs and source timecodes. Use the localization workflow and glossary checks where available. Do not claim semantic translation quality solely from structural checks.
- Never report unsupported formats or visual/audio capabilities as completed.

### 6. Deliver files and processing report

Return the generated subtitle file(s) only if the connected agent can actually create and deliver them. Do not claim a file was attached if only a path or text preview was produced.

The report must state:
- input filename, duration and streams when successfully inspected;
- detected language and whether it was model-detected or user-specified;
- processing route and exact engine/model/version when known;
- stages completed, skipped, unavailable or failed;
- chunk/reconciliation details where applicable;
- QA checks run and their findings;
- uncertain segments and items needing human review;
- whether any package/model download or external media transfer occurred;
- output format and actual delivered file(s).

Use **not tested** when evidence is unavailable. Separate engine confidence from verified correctness. Never promise error-free or perfectly synchronized subtitles.

## Current implementation boundary

The repository's current prototype contains subtitle parsing/conversion, timing and structural QA, localization-batch integrity, glossary auditing, packaging, and the runtime probe. It does **not yet contain a verified end-to-end video ingestion, audio extraction, or speech-to-text pipeline for Agensi**. The preflight script is diagnostic only. Unless the connected agent itself exposes a verified, permitted media-transcription capability, this Skill must stop after the preflight and report that the core pipeline is not yet available. Do not present this prototype as a complete subtitle generator.
