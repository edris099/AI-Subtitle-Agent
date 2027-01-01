# Project Context

## Mission — source of truth

Build **Anime-Subtitle for Agensi**: an Agensi-native Skill product that brings the core purpose and user-facing workflow of the original Anime-Subtitle project into an AI-agent environment.
The primary job is not merely subtitle-file cleanup. It is to help a user turn an anime/video file into accurate, synchronized subtitles, then review, localize/translate, quality-check, and export them. The original project defines the product's functional requirements; the Agensi environment defines how those capabilities must be delivered.

**Original project:** https://github.com/edris099/Anime-Subtitle  
**Agensi implementation repository:** https://github.com/edris099/AI-Subtitle-Agent

## Required end-to-end product workflow
1. Accept a user-selected anime/video file and confirm supported input and output locations.
2. Extract audio and inspect media duration using an explicitly available, safe media-processing capability.
3. Transcribe speech with timestamps, prioritizing a zero-paid-cost local/offline route where the Agensi runtime genuinely supports it.
4. Support long media through bounded/chunked processing, overlap handling, cancellation where available, and recovery/reporting for partial failures.
5. Reconcile chunk boundaries and validate timestamped segments.
6. Generate SRT and WebVTT outputs.
7. Offer subtitle translation/localization through the agent's available model while preserving cue identity, timing, protected markup, glossary terms, and style requirements.
8. Run structural, timing, readability, and localization QA; report uncertainty and items needing human review.
9. Deliver the generated files and a clear processing report without overwriting source media or existing outputs.

A user should be able to request the main job in ordinary language, not manually orchestrate unrelated utilities. The Skill should guide the agent through the workflow, select only capabilities actually available, explain missing prerequisites, and never pretend a stage succeeded when it did not.

## Approved expanded product scope

The owner has approved all capabilities in `PRODUCT_REQUIREMENTS.md`. Approval records product scope; it does not imply implementation or runtime availability. The canonical feature-by-feature implementation state and next acceptance gates are in `CAPABILITY_STATUS.md`. A subset is now implemented locally (video/audio extraction, local ASR adapter, audio/visual preflight, OCR, word-time cue segmentation, subtitle utilities and structural QA). Most expanded language, diarization, sound-event, character/story, localization, continuity, preview and delivery capabilities remain planned or partial. See `CAPABILITY_STATUS.md` for the item-by-item product state and acceptance gates, `ROADMAP.md` for delivery order, and `AGENSI_CAPABILITY_MATRIX.md` for Agensi evidence.

## Functional parity with the original Anime-Subtitle
The original repository currently documents and implements video-to-audio extraction through FFmpeg/FFprobe; overlapping audio chunking; offline Faster-Whisper transcription with model, language, CPU/CUDA, and compute-type choices; Cloudflare Workers AI Whisper as an optional online engine; segment normalization, overlap reconciliation, diagnostics, progress/cancellation hooks; SRT and WebVTT export; and a Windows GUI/CLI.
The Agensi product must preserve the **core video-to-subtitle outcome**, not copy the Windows GUI. It should adapt the workflow to agent interaction and Agensi's real execution model. Feature parity must be measured stage by stage and documented; a feature is not complete merely because a Skill mentions it.

## Non-negotiable product principles
1. **Maximum practical quality:** prioritize reliable results, robust edge-case handling, and useful workflows over superficial feature count.
2. **Zero paid development cost:** do not add paid APIs, subscriptions, model endpoints, or hosted services. A free/local route is preferred. No paid or hosted online route is permitted in this product baseline; do not silently switch providers.
3. **No quality theater:** do not advertise unimplemented features, untested behavior, or unsupported accuracy claims.
4. **Privacy by default:** source media stays local where possible. Any upload or external processing requires clear disclosure and user consent; no hidden telemetry or transfers.
5. **Explicit consent:** do not install dependencies, download model weights, contact external services, overwrite user files, or delete user data without clear permission.
6. **Agensi-native design:** design for actual Skill instructions, temporary script execution, available agent tools, file handling, runtime limits, and security review. Do not assume desktop GUI, persistent package folders, arbitrary shell access, installed FFmpeg, or installed ML libraries.
7. **Separate repositories:** keep this implementation independent. Do not modify the original Anime-Subtitle repository without explicit permission.
8. **Source/license discipline:** the original repository currently has no detected license file. Do not copy its source code until ownership and reuse rights are confirmed. Architecture and documented behavior may inform an independent implementation; record provenance and decisions.

## Current implementation status
The current `main` branch now includes:
- SRT/WebVTT parsing, conversion, timing operations, structural QA, translation-batch integrity, glossary checks, and safe output handling.
- A local video-to-subtitle path (hardware-adaptive device/compute selection; real target-device behavior still unverified): FFprobe inspection, FFmpeg mono/16 kHz audio chunking with overlap, Faster-Whisper through an existing local CTranslate2 model with device=auto/compute_type=auto, an explicit experimental MPS override, library-managed CPU threads, and offline-only loading, timestamp reconciliation, and SRT/VTT plus JSON reporting. The default 6-hour and 1,000-chunk guards are independently configurable; setting either limit to 0 disables it after checking the outer Agent runtime limits.
- Audio/visual preflight: signal-level volume/silence analysis, scene-change candidates, and optional Tesseract OCR sampled uniformly across the full analysis window, with installed-language checks and explicit sample/duration controls.
- A19 intelligent cue segmentation using genuine word timestamps when supplied by the engine, sentence/pause boundaries, line/CPL/duration controls, optional CPS, and explicit segment-timestamp fallback reporting; cue/quality parameters accept open positive ranges rather than fixed universal ceilings; fallback cues may exceed word-level layout limits.
- RTL/Unicode QA foundation: per-cue bidi base/content direction for RTL, LTR, mixed and neutral text, with RTL/LTR/numeric character counts and unchanged source text; actual rendering/shaping in subtitle players remains unverified.
- A standalone SRT/WebVTT collision resolver that trims earlier cue ends only when minimum retained duration is preserved, reports unresolved overlaps, and requires explicit approval for forward shifts.
- A standalone WebVTT style inspector/profile tool that preserves custom STYLE/REGION blocks, cue identifiers/settings and inline markup; built-in profiles are `standard`, `high-contrast`, and `compact`. SRT global styling is not embedded; inline markup is preserved.
- A portable, user-managed series glossary with candidate/approved/rejected review state, aliases and alternative accepted target terms; the glossary audit applies approved terms only and edits create new file versions.
- A portable, human-reviewed character database with stable IDs, multilingual canonical names/aliases, descriptions, notes, kind, and candidate/approved/rejected states; only approved records are returned by exact name resolution, with candidate matches flagged for review.
- A portable A30 preference JSON file with typed subtitle/localization defaults, per-project overrides, monotonic revisions, validation and reset; it is user-managed, opt-in and not automatic Agensi memory.
- An A31 standalone SRT/WebVTT output comparator for two user-selected ASR results, with temporal-overlap matching, split/merge reporting, unmatched cues, transcript hashes and optional user-supplied engine metadata; it never runs engines or claims measured accuracy.
- An A32 per-cue confidence report built from Faster-Whisper word-level probabilities; mean/min are emitted only when all word values in a cue are valid, fallback values are unavailable, and every score is explicitly uncalibrated.
- A six-Skill/twelve-script packager with a conservative 20,000-byte per-script limit, SHA-256 manifest, and CI validation.

This is **implemented locally, not end-to-end verified**. Faster-Whisper inference against real speech is not yet validated; CI mocks the model and media tools. The connected Agensi runtime, model availability, accuracy, permissions, resource limits, and output delivery remain unverified. Most approved expanded capabilities are still pending. Do not present this prototype as a finished Agensi product.

## Agreed execution order

Complete and review the local product before running a real Agensi runtime probe. Keep the live-agent probe and Agensi end-to-end test pending until the local feature set, tests, security checks, and documentation are ready. Do not treat successful GitHub CI or local synthetic smoke tests as Agensi compatibility evidence.

## Agensi feasibility gate
Before implementing transcription, establish what an Agensi-connected agent can actually do: receive/read video/audio attachments; invoke scripts and pass file paths safely; execute external binaries such as FFmpeg/FFprobe; access Python packages such as Faster-Whisper/PyAV; persist or return generated files; enforce execution time, memory, and file-size limits.
Do not assume these capabilities. If a capability is unavailable, design a transparent fallback (for example, user-provided audio/transcript, or an explicitly consented external engine) and label the limitation. The product must not claim offline transcription in Agensi until a real compatible-agent test proves it.

## User / assistant working agreement
The product owner supplies goals, rough prompts, examples, and product decisions. The assistant is responsible for technical design, implementation, repository operations, tests, code review, documentation, and release preparation wherever connected tools permit. Ask the owner only for information or account actions that genuinely require their decision, consent, or private access.
Do not ask the owner to write code or run routine developer commands when connected tools can perform the work.

## Quality and change-control rules
Before every repository change: inspect the current target branch and file contents; keep the patch focused and reviewable; inspect the resulting diff and repository state; run relevant tests and security checks where execution is available; report exactly what ran, what passed, what failed, and what could not be tested. For low-risk fixes and small improvements within the owner-approved scope, direct commits to `main` are authorized after review and successful relevant tests; do not request repeated confirmation for each routine change. Use a dedicated branch and obtain explicit owner approval for architectural changes, breaking changes, scope expansion, destructive operations, or high-risk work.
Preserve existing features and files. Do not remove or replace existing capabilities, files, or behavior unless the owner explicitly authorizes that removal.
Never say tests passed unless actually executed and observed. Never call code production-ready solely because it looks correct.

## Truthful commercial claims
Agensi approval, ranking, sales volume, conversion, and income are not guaranteed. Verify platform terms, creator eligibility, payout requirements, technical limits, and marketplace rules before submission.

## Additional owner-approved requirements
The owner has approved 38 additional capabilities listed in `PRODUCT_REQUIREMENTS.md`. The two excluded suggestions are bilingual subtitle output and SDH subtitle output. These are Skill orchestration requirements using existing models/tools available in Agensi; the project is not intended to create or train an AI model. All capabilities remain subject to verified runtime support, zero-paid-cost constraints, privacy, consent, testing, and honest status reporting.


## Agensi public runtime review
The official public documentation review is recorded in AGENSI_CAPABILITY_MATRIX.md. Agensi Skills are delivered to and executed by the buyer's connected agent; scripts run as standalone temporary files, and bundled dependencies/binaries are not permitted. Local media processing is therefore agent-specific and must be proven with a live capability probe. Agensi hosted tools are paid per use, so they are excluded from the zero-paid-cost baseline. We use the connected agent's existing model for reasoning/localization; we do not build or train a model. No real Agensi video-to-subtitle run has been verified yet.


## Runtime probe
A read-only Agensi Runtime Capability Probe is included in this repository to help establish the actual connected agent's local Python, subprocess, FFmpeg/FFprobe, package and optional media-path capabilities. It must not install, download, upload, read secrets, or overwrite user files. Its results are unknown until a real Agensi-connected agent runs it.


## Verified project baseline — 2026-12-27

- The last code-bearing baseline is commit `a5a10140788753223d61e88be602b9a10be39c15`; CI run `52163374512` passed on Python 3.11/3.12/3.13 with 199 tests plus 62 subtests per job, compilation and package validation. The verified Skill ZIP is 84,708 bytes with SHA-256 `a617c8eea7f8d7f70ae9451caff293067ec12b5891812c9e3dc8b64e35f46db4`.
- Documentation-only synchronization commits `9a32965de944a8c706ce228f80dadf6c02fc96c7` and `2dc701e888f4dad07d0afb99b5758276be01319f` each passed their CI runs (`52163861675` and `52164054871`); each matrix job passed compilation, 199 tests plus 62 subtests, and package validation. No product code or package inputs were changed by those documentation commits.
- `main` remains unprotected and no LICENSE has been selected. As of 2027-01-01, PRs #6 and #7 contain earlier 0.2.1 work; the 0.2.1 zero-cost release candidate consolidates the richer PR #6 base with selected PR #7 workflows. The earlier 0.2.1 audit revision passed CI, but the latest security and zero-cost integration changes still require a fresh CI run. The live Agensi listing remains 0.1.1. Real Faster-Whisper inference in a connected Agensi Agent, trusted-subtitle accuracy and downloadable output delivery remain unverified.


## Integrated 0.2.1 candidate status — 2027-01-01

The richer PR #6 implementation is the retained base: six Skills, hardware-adaptive CTranslate2 pipeline, runtime backend/device probe, advanced subtitle delivery, human-reviewed versioned project context, unified job report, 15 original standalone scripts and their tests. Four new stand-alone workflows are added: subtitle_batch.py (sequential batch and file-level resume), subtitle_reprocess.py (selected range transcription with source-timeline timestamps), media_enhance.py (optional classical FFmpeg afftdn denoising), and subtitle_edit.py (source-SHA-256-locked human edits). The package builder and test suite are updated for 20 scripts.

The product remains local-first and public/general: CTranslate2 auto-selects the supported backend/precision per connected Agent host; no creator-laptop hardware profile is imposed. All model weights/software remain preinstalled/user-approved only; no hidden media upload or paid service is introduced. Script limits are not confused with agent host quotas. Batch resumes only at file boundaries; range outputs remain separate; denoising is conventional filtering; cue edits require the exact unmodified source.

Release blocker: no live, connected Agensi Agent execution or downloadable subtitle/report delivery has been verified. In the current assistant container, the 300.096-second uploaded Test.mp3 is accessible to FFmpeg but faster_whisper and ctranslate2 are not installed; no transcription, package installation or model download was attempted. Product code and CI can be prepared, but the product must not be claimed end-to-end complete until the actual Agent accepts the media, loads an already-approved model, performs inference and returns the SRT/VTT plus report. Anime-domain Japanese/Persian accuracy, GPU/MPS support, audio-sync accuracy and RTL/player validation also remain open.
