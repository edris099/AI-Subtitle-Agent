# Anime-Subtitle — Agensi Skill

An Agensi-native adaptation of the original Anime-Subtitle project. Its primary purpose is to help an AI agent turn anime/video media into timestamped subtitles, then support localization, quality review, and export.

**Original desktop project:** https://github.com/edris099/Anime-Subtitle  
**Agensi implementation:** edris099/AI-Subtitle-Agent  
**Status:** Local video-to-SRT/VTT pipeline with CTranslate2 hardware-adaptive backend/precision selection, audio/visual preflight, full-window bounded OCR sampling, A19 word-timed cue segmentation, A32 uncalibrated per-cue word-probability indicators, and Unicode RTL direction profiling in subtitle QA implemented; real ASR inference, actual RTL player rendering, and Agensi execution remain unverified.  
**Principle:** maximum practical quality through adaptive capability routing, portable defaults, and user-directed privacy/cost choices.

## Product goal

The defining workflow is: accept an anime/video file or existing transcript; discover the connected agent's actual native, local, and connected-provider capabilities; select the best compatible route for the user's quality, privacy, cost, and resource priorities; transcribe speech into timestamped segments; handle long media through bounded chunks and reconcile overlaps; generate SRT or WebVTT; optionally translate/localize while preserving timestamps, cue identity, glossary terms, and protected markup; run QA; return subtitle files and an honest processing report. No creator-specific operating system, hardware, model, locale, or budget is imposed on buyers.

A user should be able to request this as one coherent job. The primary Skill must orchestrate the workflow; the user should not need to manually combine several unrelated utility Skills.

## Approved product scope

The owner approved the initial 16 capabilities plus 38 additional capabilities documented in [PRODUCT_REQUIREMENTS.md](https://github.com/edris099/AI-Subtitle-Agent/blob/main/PRODUCT_REQUIREMENTS.md). Bilingual subtitle output and SDH subtitles are explicitly excluded. Some capabilities are implemented locally and others remain planned or partial. See [CAPABILITY_STATUS.md](https://github.com/edris099/AI-Subtitle-Agent/blob/main/CAPABILITY_STATUS.md) for the canonical implementation status and next acceptance gate for every approved capability; `ROADMAP.md` tracks delivery order. Approval is not proof of implementation or Agensi availability; every capability must pass privacy, cost, feasibility, and quality gates.

## What exists today

The current prototype contains supporting components:
- SRT/WebVTT parsing, serialization, conversion, timing operations, structural QA, and opt-in collision repair;
- translation batch preparation/application with stable cue IDs and source fingerprints, plus deterministic A26 translation comparison, A30 opt-in preference profiles and an A31 comparator for two existing ASR outputs;
- glossary and timing-integrity audits plus a portable series glossary with aliases and human-approved terminology states;
- one primary Anime-Subtitle Skill plus five supporting Skills, including an offline Agensi runtime capability probe;
- twenty-seven standalone scripts, including the local video-to-SRT/VTT engine, audio/visual preflight and OCR, collision repair, WebVTT style profiles, a user-managed series glossary store, and a human-reviewed character database, a per-recording speaker-to-character mapping store that requires human approval, optional offline pyannote diarization, temporal subtitle-coverage auditing against an independent transcript, human-reviewed per-cue visibility mapping, opt-in versioned user preference profiles with per-project overrides, and a local comparator for two existing ASR transcript outputs; optional YAMNet-compatible generic audio-event scoring, YOLOX-s generic character-presence/cue-frame review, user-selected BandIt v2 speech/music/effects separation, offline pyannote speaker diarization, temporal coverage auditing against independent transcripts, and human-reviewed per-cue visibility maps; the packager validates script limits, a SHA-256 manifest, ZIP integrity, and automated tests. Script-level resource caps have explicit per-command overrides or a documented `--no-safety-limits` opt-out; host Agent quotas remain outside the package's control.

**Current boundary:** the current repository contains an independently written local video-to-SRT/VTT pipeline plus audio/visual preflight, scene-change candidates, and optional Tesseract OCR with samples spread across the selected analysis window (30 frames by default; any positive frame count and interval can be selected, subject to the Agent's real resource budget; duration cap can be disabled explicitly). Transcription defaults to CTranslate2 device=auto and compute_type=auto, with CPU/CUDA selection delegated to the installed runtime, experimental MPS available only by explicit selection, and library-managed CPU threads (--cpu-threads 0). This does not guarantee an accelerator exists or that every device build is supported. Media transcription defaults to a 6-hour duration cap and 1,000 chunks; `--max-duration 0` and `--max-chunks 0` let an informed user disable either cap, and both configured values are recorded in the processing report. The chunk-count cap remains on by default to protect long-running Agent jobs. A19 cue segmentation uses genuine word timestamps where available, with sentence/pause boundaries, a 6-second default maximum cue duration, 42-character generic CPL, two-line default, optional locale-specific CPS, and a 0.8-second default word gap. Chunk duration/overlap, beam size, cue duration/CPL/line/CPS limits and word gap have no arbitrary universal upper ceilings; inputs must remain finite/valid and actual Agent resources remain the practical bound; it falls back to actual segment timestamps when word alignment is unavailable and records the fallback count; those fallback cues may exceed word-level duration/layout limits and require review. A32 adds per-cue mean/min from native Faster-Whisper word probabilities only when every word has a valid value; fallback scores are unavailable and all scores are explicitly uncalibrated, not correctness percentages. A20 collision repair is a separate opt-in local utility: it trims earlier cue ends only when minimum duration is retained, reports conflicts that cannot be safely repaired, and requires explicit approval before shifting later cues. A22 adds read-only style inspection and three built-in WebVTT presentation profiles (standard, high-contrast, compact); it retains custom STYLE/REGION blocks, cue IDs/settings, and inline markup. SRT inline markup is preserved, but SRT has no standard embedded global stylesheet. Player-specific rendering is not verified. A23 adds a portable series-glossary JSON file with canonical terms, aliases, acceptable target aliases, notes, categories, and candidate/approved/rejected states. New terms start as candidates; only human-approved entries are used by glossary QA. Every edit writes a new file, so the previous glossary version remains intact. This is explicit file-based project continuity, not automatic Agensi memory. A24 adds a separate portable character database with per-language canonical names/aliases, human-review states, descriptions and notes; only approved records resolve to character IDs, exact matches only. It does not identify visible characters or automatically associate voices; `subtitle_speaker_map.py` stores only evidence-backed, human-reviewed per-recording speaker-to-character candidates. The media-analysis module passed a local FFmpeg/Tesseract synthetic smoke test. The optional event scorer and visual reviewer are partial adapters that require explicitly selected local model assets and pre-installed dependencies; they are not bundled with model weights. YAMNet provides generic event candidates, not background-music isolation or source separation. The one-class YOLOX detector reports generic presence, not character identity. The BandIt v2 adapter can return speech/music/effects stems only when the exact official 426 MiB CC BY-SA 4.0 checkpoint and the pre-installed `bandit-infer`/PyTorch runtime are supplied; it uses a direct verified path and never downloads weights. Its anime-domain separation quality, real speech inference, representative event/visual quality, diarization, voice-to-character association, RTL/player rendering and Agensi execution remain unverified. The media scripts make no model/package downloads, hidden network transfer, or source overwrite. This is not yet the complete Agensi product.


### Additional standalone workflows in v0.2.1

The integrated workflow suite adds sequential batch processing with explicit SHA-256 checkpoint/resume, targeted interval re-transcription on the source timeline, opt-in FFmpeg afftdn noise reduction, hash-locked human subtitle editing, a revisioned evidence-backed project context store, unified processing reports, ASS export, dubbing CSV, subtitle mux/burn/preview, and a deterministic subtitlecraft.transcript.v1 to SRT/WebVTT converter. These are local file utilities, not new trained ML models. The primary Skill routes to them only when the selected agent runtime can execute them and the user requests or accepts the operation. See [LIMITS.md](LIMITS.md) and [MODEL_COMPATIBILITY.md](MODEL_COMPATIBILITY.md).

The normalized transcript converter validates cue/word timestamps, segment order, identifiers and data shape; it refuses malformed timestamps rather than estimating them. Word-level timestamps are validated and retained in the source/report metadata, while subtitle cue times come from the supplied segment boundaries. It does not adapt arbitrary provider-specific JSON without an explicit mapping step.

## Relationship to the original project

The original Windows application documents and implements FFmpeg/FFprobe audio extraction, overlapping audio chunks, offline Faster-Whisper, optional Cloudflare Workers AI Whisper, overlap reconciliation, diagnostics, and SRT/WebVTT export. The Agensi version must preserve the core video-to-subtitle outcome while adapting to the actual agent runtime; it should not attempt to copy the Windows GUI.

The original repository is kept separate and unchanged. Its current repository has no detected license file, so source-code copying is blocked until reuse rights are confirmed. Its documented behavior and architecture are being used as requirements; any independent implementation must record provenance.

## Where computation runs

Agensi delivers this Skill to the connected AI agent; it does not provide a dedicated SubtitleCraft compute server. The product therefore uses capability routing rather than assuming a single compute location: native agent media models, local Python/FFmpeg/ASR, and connected external providers may be considered when actually exposed by the buyer's agent. Local processing adapts CTranslate2 to the detected host and does not assume CPU, CUDA, Apple/MPS, a model size, or a fixed device profile. The local runtime probe is optional and only checks the local route. Native agent or subtitle-only workflows do not depend on Python/FFmpeg. Any external media transfer or paid provider must be disclosed with destination, purpose, data handling/retention when known, and exact price, then explicitly approved by the buyer. No route is silently installed, downloaded, or charged. File access, runtime limits, and output delivery remain agent-specific and must be verified.

## Agensi feasibility and privacy

Agensi's actual support for video/audio attachments, filesystem access, subprocesses, FFmpeg, Faster-Whisper/PyAV, runtime limits, and generated-file delivery must be tested before choosing the transcription implementation. Do not assume these are available just because they work on Windows.

- No packages or model weights are installed/downloaded without explicit user consent.
- No media is uploaded to an external service without clear disclosure and consent.
- Paid tools or hosted services are optional routes only; they require disclosure and explicit approval before use.
- Never claim offline transcription or end-to-end support until a real compatible Agensi agent test proves it.

The primary Agensi Skill now exposes four optional voice-processing adapters: ElevenLabs Scribe v2 transcription and forced alignment, Fish Audio transcription, and OpusClip transcription. These enable timestamped cloud transcription and optional speaker/event metadata without requiring the buyer's own CPU/GPU or local model cache. They are not mandatory and have not yet been benchmarked on anime dialogue. Each requires a provider-compatible HTTPS media URL; file upload/relay and any paid call require clear disclosure and buyer approval. Current price is quoted per exact request at runtime, not hard-coded into the package.

## Development and validation

Repository-only development documents (not included in the buyer ZIP): PROJECT_CONTEXT.md, PRODUCT_REQUIREMENTS.md, **CAPABILITY_STATUS.md** (canonical status ledger for all 54 approved capabilities), ROADMAP.md, ARCHITECTURE.md, AGENSI_CAPABILITY_MATRIX.md, AGENSI_PACKAGING.md, SECURITY.md, TESTING.md, DEEP_AUDIT_2026-12-27.md, DECISIONS.md, COMPETITIVE_ANALYSIS.md, and CHANGELOG.md.

The package builder validates Skill frontmatter, standalone script size, archive paths, SHA-256 manifest, ZIP integrity, and platform file-size limit. CI validates the current scripts and package structure; it does not prove that transcription works inside Agensi.

## Honest release status

Agensi marketplace status (rechecked 2027-01-01): version 0.2.0 is Published, Live and security-approved, with no pending update; v0.2.1 is the current development candidate and has not been submitted. This confirms marketplace publication only; end-to-end execution in a real Agensi-connected agent remains unverified. No sales, ranking, or income are guaranteed. Unit tests do not prove speech-recognition accuracy, media compatibility, audio synchronization, or real-agent behavior.

## Additional approved scope

The owner approved 38 additional capabilities beyond the initial 16. The two excluded suggestions remain excluded. The Skill orchestrates existing Agensi models and tools; this project does not build or train an AI model.

## Agensi runtime findings

See [AGENSI_CAPABILITY_MATRIX.md](https://github.com/edris099/AI-Subtitle-Agent/blob/main/AGENSI_CAPABILITY_MATRIX.md) for the public-documentation review and live-agent verification checklist. The new [Runtime Capability Probe](skills/agensi-runtime-probe/SKILL.md) reports local Python, subprocess, FFmpeg/FFprobe, selected package availability, and optional explicitly selected media metadata without installing, downloading, uploading, or altering source media. It has not yet been executed inside a real Agensi-connected agent.
