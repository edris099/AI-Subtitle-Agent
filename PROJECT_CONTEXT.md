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

The owner has approved all capabilities in `PRODUCT_REQUIREMENTS.md`: automatic and multilingual language detection, speaker diarization, cautious character-to-voice association, music/effect handling, visual OCR, context-aware localization, terminology continuity, story context, audio/video synchronization, iterative correction, uncertainty review, style profiles, multi-episode batch continuity, output controls, and comprehensive reports. These are approved requirements, not implemented features. Their feasibility depends on verified Agensi capabilities and the zero-paid-cost/privacy constraints. See `PRODUCT_REQUIREMENTS.md` for detailed acceptance expectations.

## Functional parity with the original Anime-Subtitle
The original repository currently documents and implements video-to-audio extraction through FFmpeg/FFprobe; overlapping audio chunking; offline Faster-Whisper transcription with model, language, CPU/CUDA, and compute-type choices; Cloudflare Workers AI Whisper as an optional online engine; segment normalization, overlap reconciliation, diagnostics, progress/cancellation hooks; SRT and WebVTT export; and a Windows GUI/CLI.
The Agensi product must preserve the **core video-to-subtitle outcome**, not copy the Windows GUI. It should adapt the workflow to agent interaction and Agensi's real execution model. Feature parity must be measured stage by stage and documented; a feature is not complete merely because a Skill mentions it.

## Non-negotiable product principles
1. **Maximum practical quality:** prioritize reliable results, robust edge-case handling, and useful workflows over superficial feature count.
2. **Zero paid development cost:** do not add paid APIs, subscriptions, model endpoints, or hosted services. A free/local route is preferred. Clearly disclose any optional online route and its privacy/cost implications.
3. **No quality theater:** do not advertise unimplemented features, untested behavior, or unsupported accuracy claims.
4. **Privacy by default:** source media stays local where possible. Any upload or external processing requires clear disclosure and user consent; no hidden telemetry or transfers.
5. **Explicit consent:** do not install dependencies, download model weights, contact external services, overwrite user files, or delete user data without clear permission.
6. **Agensi-native design:** design for actual Skill instructions, temporary script execution, available agent tools, file handling, runtime limits, and security review. Do not assume desktop GUI, persistent package folders, arbitrary shell access, installed FFmpeg, or installed ML libraries.
7. **Separate repositories:** keep this implementation independent. Do not modify the original Anime-Subtitle repository without explicit permission.
8. **Source/license discipline:** the original repository currently has no detected license file. Do not copy its source code until ownership and reuse rights are confirmed. Architecture and documented behavior may inform an independent implementation; record provenance and decisions.

## Current implementation status
The current SubtitleCraft prototype provides useful supporting capabilities: SRT/WebVTT parsing, conversion, timing operations, structural QA; translation batch preparation/application with cue IDs and source fingerprints; glossary and timing-integrity audits; deterministic packaging and automated tests.
These are supporting building blocks, **not the main product and not end-to-end Anime-Subtitle for Agensi**. Video/audio ingestion and speech transcription are not implemented in the current pack. Keep reusable modules where they fit, but prioritize the missing end-to-end workflow.

## Agensi feasibility gate
Before implementing transcription, establish what an Agensi-connected agent can actually do: receive/read video/audio attachments; invoke scripts and pass file paths safely; execute external binaries such as FFmpeg/FFprobe; access Python packages such as Faster-Whisper/PyAV; persist or return generated files; enforce execution time, memory, and file-size limits.
Do not assume these capabilities. If a capability is unavailable, design a transparent fallback (for example, user-provided audio/transcript, or an explicitly consented external engine) and label the limitation. The product must not claim offline transcription in Agensi until a real compatible-agent test proves it.

## User / assistant working agreement
The product owner supplies goals, rough prompts, examples, and product decisions. The assistant is responsible for technical design, implementation, repository operations, tests, code review, documentation, and release preparation wherever connected tools permit. Ask the owner only for information or account actions that genuinely require their decision, consent, or private access.
Do not ask the owner to write code or run routine developer commands when connected tools can perform the work.

## Quality and change-control rules
Before every repository change: inspect the target branch and current file contents; work on a dedicated branch, not directly on main; keep changes focused and reviewable; inspect the resulting diff and repository state; run relevant tests and security checks where execution is available; report exactly what ran, what passed, what failed, and what could not be tested.
Never say tests passed unless actually executed and observed. Never call code production-ready solely because it looks correct.

## Truthful commercial claims
Agensi approval, ranking, sales volume, conversion, and income are not guaranteed. Verify platform terms, creator eligibility, payout requirements, technical limits, and marketplace rules before submission.

## Additional owner-approved requirements
The owner has approved 38 additional capabilities listed in `PRODUCT_REQUIREMENTS.md`. The two excluded suggestions are bilingual subtitle output and SDH subtitle output. These are Skill orchestration requirements using existing models/tools available in Agensi; the project is not intended to create or train an AI model. All capabilities remain subject to verified runtime support, zero-paid-cost constraints, privacy, consent, testing, and honest status reporting.


## Agensi public runtime review
The official public documentation review is recorded in AGENSI_CAPABILITY_MATRIX.md. Agensi Skills are delivered to and executed by the buyer's connected agent; scripts run as standalone temporary files, and bundled dependencies/binaries are not permitted. Local media processing is therefore agent-specific and must be proven with a live capability probe. Agensi hosted tools are paid per use, so they are excluded from the zero-paid-cost baseline. We use the connected agent's existing model for reasoning/localization; we do not build or train a model. No real Agensi video-to-subtitle run has been verified yet.


## Runtime probe
A read-only Agensi Runtime Capability Probe is included in this repository to help establish the actual connected agent's local Python, subprocess, FFmpeg/FFprobe, package and optional media-path capabilities. It must not install, download, upload, read secrets, or overwrite user files. Its results are unknown until a real Agensi-connected agent runs it.
