# Anime-Subtitle — Agensi Skill

An Agensi-native adaptation of the original Anime-Subtitle project. Its primary purpose is to help an AI agent turn anime/video media into timestamped subtitles, then support localization, quality review, and export.

**Original desktop project:** https://github.com/edris099/Anime-Subtitle  
**Agensi implementation:** edris099/AI-Subtitle-Agent  
**Status:** Local video-to-SRT/VTT pipeline with CTranslate2 hardware-adaptive backend/precision selection, audio/visual preflight, full-window bounded OCR sampling, A19 word-timed cue segmentation, A32 uncalibrated per-cue word-probability indicators, and Unicode RTL direction profiling in subtitle QA implemented; real ASR inference, actual RTL player rendering, and Agensi execution remain unverified.  
**Principle:** maximum practical quality with zero paid development costs.

## Product goal

The defining workflow is: accept an anime/video file; inspect media and extract audio using capabilities actually available in Agensi; transcribe speech into timestamped segments, preferring a local/offline zero-paid-cost engine when supported; handle long media through bounded chunks and reconcile overlaps; generate SRT or WebVTT; optionally translate/localize while preserving timestamps, cue identity, glossary terms, and protected markup; run QA; return subtitle files and an honest processing report.

A user should be able to request this as one coherent job. The primary Skill must orchestrate the workflow; the user should not need to manually combine several unrelated utility Skills.

## Approved product scope

The owner approved the initial 16 capabilities plus 38 additional capabilities documented in [PRODUCT_REQUIREMENTS.md](https://github.com/edris099/AI-Subtitle-Agent/blob/main/PRODUCT_REQUIREMENTS.md). Bilingual subtitle output and SDH subtitles are explicitly excluded. Some capabilities are implemented locally and others remain planned or partial. See [CAPABILITY_STATUS.md](https://github.com/edris099/AI-Subtitle-Agent/blob/main/CAPABILITY_STATUS.md) for the canonical implementation status and next acceptance gate for every approved capability; `ROADMAP.md` tracks delivery order. Approval is not proof of implementation or Agensi availability; every capability must pass privacy, cost, feasibility, and quality gates.

## What exists today

The current prototype contains supporting components:
- SRT/WebVTT parsing, serialization, conversion, timing operations, structural QA, and opt-in collision repair;
- translation batch preparation/application with stable cue IDs and source fingerprints, plus deterministic A26 translation comparison, A30 opt-in preference profiles and an A31 comparator for two existing ASR outputs;
- glossary and timing-integrity audits plus a portable series glossary with aliases and human-approved terminology states;
- one primary Anime-Subtitle Skill plus five supporting Skills, including an offline Agensi runtime capability probe;
- nineteen standalone scripts, including the local video-to-SRT/VTT engine, audio/visual preflight and OCR, collision repair, WebVTT style profiles, a user-managed series glossary store, and a human-reviewed character database, opt-in versioned user preference profiles with per-project overrides, a local comparator for two existing ASR transcript outputs, and ASS/dubbing/edit/mux/burn-in delivery utilities, a human-reviewed file-based project-context store, and a unified job-report aggregator; the packager validates script limits, a SHA-256 manifest, ZIP integrity, and automated tests.

**Current boundary:** the current repository contains an independently written local video-to-SRT/VTT pipeline plus audio/visual preflight, scene-change candidates, and optional Tesseract OCR with samples spread across the selected analysis window (30 frames by default; any positive frame count and interval can be selected, subject to the Agent's real resource budget; duration cap can be disabled explicitly). Transcription defaults to CTranslate2 device=auto and compute_type=auto, with CPU/CUDA selection delegated to the installed runtime, experimental MPS available only by explicit selection, and library-managed CPU threads (--cpu-threads 0). This does not guarantee an accelerator exists or that every device build is supported. Media transcription defaults to a 6-hour duration cap and 1,000 chunks; `--max-duration 0` and `--max-chunks 0` let an informed user disable either cap, and both configured values are recorded in the processing report. The chunk-count cap remains on by default to protect long-running Agent jobs. A19 cue segmentation uses genuine word timestamps where available, with sentence/pause boundaries, a 6-second default maximum cue duration, 42-character generic CPL, two-line default, optional locale-specific CPS, and a 0.8-second default word gap. Chunk duration/overlap, beam size, cue duration/CPL/line/CPS limits and word gap have no arbitrary universal upper ceilings; inputs must remain finite/valid and actual Agent resources remain the practical bound; it falls back to actual segment timestamps when word alignment is unavailable and records the fallback count; those fallback cues may exceed word-level duration/layout limits and require review. A32 adds per-cue mean/min from native Faster-Whisper word probabilities only when every word has a valid value; fallback scores are unavailable and all scores are explicitly uncalibrated, not correctness percentages. A20 collision repair is a separate opt-in local utility: it trims earlier cue ends only when minimum duration is retained, reports conflicts that cannot be safely repaired, and requires explicit approval before shifting later cues. A22 adds read-only style inspection and three built-in WebVTT presentation profiles (standard, high-contrast, compact); it retains custom STYLE/REGION blocks, cue IDs/settings, and inline markup. SRT inline markup is preserved, but SRT has no standard embedded global stylesheet. Player-specific rendering is not verified. A23 adds a portable series-glossary JSON file with canonical terms, aliases, acceptable target aliases, notes, categories, and candidate/approved/rejected states. New terms start as candidates; only human-approved entries are used by glossary QA. Every edit writes a new file, so the previous glossary version remains intact. This is explicit file-based project continuity, not automatic Agensi memory. A24 adds a separate portable character database with per-language canonical names/aliases, human-review states, descriptions and notes; only approved records resolve to character IDs, exact matches only. It does not identify visible characters or associate voices. The media-analysis module passed a local FFmpeg/Tesseract synthetic smoke test. CI mocks Faster-Whisper and FFmpeg integrations; real speech inference, model accuracy, diarization, music/effect classification, automatic visual character identification, voice-to-character association, and Agensi execution remain unverified. The new standalone subtitle_delivery.py adds ASS export, a human-completable dubbing worksheet, explicit cue-edit patches, subtitle-track muxing, burn-in and short preview generation. It uses only standard-library code plus a user-selected FFmpeg executable for media operations. This is still not a full interactive editor or proof of visual rendering on every player. The new project store and media delivery tool also write only new files. The media scripts make no model/package downloads, hidden network transfer, or source overwrite. This is not yet the complete Agensi product.

## Relationship to the original project

The original Windows application documents and implements FFmpeg/FFprobe audio extraction, overlapping audio chunks, offline Faster-Whisper, optional Cloudflare Workers AI Whisper, overlap reconciliation, diagnostics, and SRT/WebVTT export. The Agensi version must preserve the core video-to-subtitle outcome while adapting to the actual agent runtime; it should not attempt to copy the Windows GUI.

The original repository is kept separate and unchanged. Its current repository has no detected license file, so source-code copying is blocked until reuse rights are confirmed. Its documented behavior and architecture are being used as requirements; any independent implementation must record provenance.

## Where computation runs

Agensi delivers this Skill to the connected AI agent; it does not provide a dedicated SubtitleCraft compute server. Python, FFmpeg, Faster-Whisper and any local model run on the host/runtime of the buyer's connected agent, subject to that agent's tools and permissions. The Skill therefore adapts the CTranslate2 backend to the host, but cannot guarantee GPU access, memory, runtime, file access or output delivery. The updated runtime probe checks an exact user-selected media path and/or model directory without searching folders, loading weights, installing software or transferring media. A selected model directory marked `ready_for_load` still needs a real model-load and transcription test.

## Agensi feasibility and privacy

Agensi's actual support for video/audio attachments, filesystem access, subprocesses, FFmpeg, Faster-Whisper/PyAV, runtime limits, and generated-file delivery must be tested before choosing the transcription implementation. Do not assume these are available just because they work on Windows.

- No packages or model weights are installed/downloaded without explicit user consent.
- No media is uploaded to an external service without clear disclosure and consent.
- No paid Agensi tools or paid hosted services are part of the zero-cost baseline.
- Never claim offline transcription or end-to-end support until a real compatible Agensi agent test proves it.

## Development and validation

Repository-only development documents (not included in the buyer ZIP): PROJECT_CONTEXT.md, PRODUCT_REQUIREMENTS.md, **CAPABILITY_STATUS.md** (canonical status ledger for all 54 approved capabilities), ROADMAP.md, ARCHITECTURE.md, AGENSI_CAPABILITY_MATRIX.md, AGENSI_PACKAGING.md, SECURITY.md, TESTING.md, DEEP_AUDIT_2026-12-27.md, DECISIONS.md, COMPETITIVE_ANALYSIS.md, and CHANGELOG.md.

The package builder validates Skill frontmatter, standalone script size, archive paths, SHA-256 manifest, ZIP integrity, and platform file-size limit. CI validates the current scripts and package structure; it does not prove that transcription works inside Agensi.

## Honest release status

Agensi marketplace status: the published/live listing is still version **0.1.1**. Version **0.2.1** is the zero-cost final candidate branch; its final pull request and CI run are still pending. The old listing remains active until the integrated candidate passes fresh CI, a controlled zero-cost connected-Agent run, artifact-delivery and quality acceptance tests. Agensi security review of 0.1.1 does not certify 0.2.1 or prove end-to-end media processing. No sales, ranking, or income are guaranteed. The 0.2.1 package is withheld until final CI, security review and a controlled Agensi runtime test pass. Unit tests do not prove speech-recognition accuracy, media compatibility, audio synchronization, or real-agent behavior.

## Additional approved scope

The owner approved 38 additional capabilities beyond the initial 16. The two excluded suggestions remain excluded. The Skill orchestrates existing Agensi models and tools; this project does not build or train an AI model.

## Agensi runtime findings

See [AGENSI_CAPABILITY_MATRIX.md](https://github.com/edris099/AI-Subtitle-Agent/blob/main/AGENSI_CAPABILITY_MATRIX.md) for the public-documentation review and live-agent verification checklist. The new [Runtime Capability Probe](skills/agensi-runtime-probe/SKILL.md) reports local Python, subprocess, FFmpeg/FFprobe, selected package availability, and optional explicitly selected media metadata without installing, downloading, uploading, or altering source media. It has not yet been executed inside a real Agensi-connected agent.


Optional local model compatibility, licensing and offline constraints are documented in [MODEL_COMPATIBILITY.md](MODEL_COMPATIBILITY.md). These models are not auto-installed or bundled; package detection is not proof of weights or quality.


Resource and input bounds, including defaults, explicit overrides and still-fixed safeguards, are listed in LIMITS.md. These are per-job safety controls, not creator-hardware requirements.


## Additional 0.2.1 local workflows (candidate)

Four optional stand-alone utilities extend the existing project foundation:

- subtitle_batch.py: sequential multi-input ASR with a private revisioned manifest, file-boundary checkpoints, and resume only after the user re-selects the exact same input paths in the same order. No folder scan, parallel scheduling or mid-file checkpoint is claimed.
- subtitle_reprocess.py: re-transcribes a user-selected time range and maps subtitle timestamps back to the original source timeline. The range result is separate; merging it into the full subtitle requires review.
- media_enhance.py: optional FFmpeg afftdn noise reduction to a new WAV copy. This is a traditional FFT filter, not AI speech/music separation; it can damage dialogue and must be compared with the original.
- subtitle_edit.py: file-based human cue review, locked to the exact source SHA-256 and cue order/IDs. It writes a new SRT/VTT and supports configurable input/cue bounds; it is not a GUI editor.

These features are implemented locally and covered by CI. They do not prove a live Agensi Agent can execute scripts, load models, or deliver files. The product is not release-complete until an actual connected-Agent test completes transcription and returns the subtitle/report, and multilingual anime accuracy, audio synchronization, RTL/player rendering, and the remaining ML capabilities are evaluated. The live marketplace version remains unchanged.
