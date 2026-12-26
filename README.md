# Anime-Subtitle — Agensi Skill

An Agensi-native adaptation of the original Anime-Subtitle project. Its primary purpose is to help an AI agent turn anime/video media into timestamped subtitles, then support localization, quality review, and export.

**Original desktop project:** https://github.com/edris099/Anime-Subtitle  
**Agensi implementation:** edris099/AI-Subtitle-Agent  
**Status:** Foundation prototype; end-to-end transcription in Agensi is not implemented or verified yet.  
**Principle:** maximum practical quality with zero paid development costs.

## Product goal

The defining workflow is: accept an anime/video file; inspect media and extract audio using capabilities actually available in Agensi; transcribe speech into timestamped segments, preferring a local/offline zero-paid-cost engine when supported; handle long media through bounded chunks and reconcile overlaps; generate SRT or WebVTT; optionally translate/localize while preserving timestamps, cue identity, glossary terms, and protected markup; run QA; return subtitle files and an honest processing report.

A user should be able to request this as one coherent job. The primary Skill must orchestrate the workflow; the user should not need to manually combine several unrelated utility Skills.

## Approved product scope

The owner has approved all 16 expanded capabilities documented in [`PRODUCT_REQUIREMENTS.md`](PRODUCT_REQUIREMENTS.md), including multilingual detection, diarization, cautious character/voice association, sound-event handling, OCR, context-aware localization, terminology continuity, story context, audio/video synchronization, iterative correction, uncertainty review, style profiles, multi-episode processing, output controls, and detailed reports. These are requirements for future implementation, not claims about current functionality. Every capability must pass Agensi feasibility and privacy gates.

## What exists today

The current prototype contains useful **supporting components**: SRT/WebVTT parsing, serialization, conversion, timing operations, and structural QA; translation batch preparation/application with stable cue IDs and source fingerprints; glossary and timing-integrity audits; four supporting Skill instructions; a deterministic ZIP builder, SHA-256 manifest, and automated tests.

**Critical gap:** the current package does not yet accept video, extract audio, or perform speech-to-text in Agensi. It is therefore not yet the Agensi version of the original Anime-Subtitle and must not be marketed as a complete subtitle generator.

## Relationship to the original project

The original Windows application documents and implements FFmpeg/FFprobe audio extraction, overlapping audio chunks, offline Faster-Whisper, optional Cloudflare Workers AI Whisper, overlap reconciliation, diagnostics, and SRT/WebVTT export. The Agensi version must preserve the core video-to-subtitle outcome while adapting to the actual agent runtime; it should not attempt to copy the Windows GUI.

The original repository is kept separate and unchanged. Its current repository has no detected license file, so source-code copying is blocked until reuse rights are confirmed. Its documented behavior and architecture are being used as requirements; any independent implementation must record provenance.

## Agensi feasibility and privacy

Agensi's actual support for video/audio attachments, filesystem access, subprocesses, FFmpeg, Faster-Whisper/PyAV, runtime limits, and generated-file delivery must be tested before choosing the transcription implementation. Do not assume these are available just because they work on Windows.

- No packages or model weights are installed/downloaded without explicit user consent.
- No media is uploaded to an external service without clear disclosure and consent.
- An optional online engine must disclose provider, privacy, and possible cost implications.
- Never claim offline transcription or end-to-end support until a real compatible Agensi agent test proves it.

## Development and validation

Project documents: PROJECT_CONTEXT.md (mission and working agreement), ROADMAP.md (implementation sequence), ARCHITECTURE.md, AGENSI_PACKAGING.md, SECURITY.md, TESTING.md, DECISIONS.md, and CHANGELOG.md.

The package builder validates Skill frontmatter, standalone script size, archive paths, SHA-256 manifest, ZIP integrity, and platform file-size limit. Existing CI validates the current prototype only; it does not prove that transcription works inside Agensi.

## Honest release status

No Agensi end-to-end execution or marketplace approval has been verified. No sales, ranking, or income are guaranteed. The current unit tests do not prove speech-recognition accuracy, media compatibility, audio synchronization, or real-agent behavior.

## Additional approved scope
The owner has approved 38 additional capabilities beyond the initial 16; bilingual subtitle output and SDH subtitle output are explicitly excluded. The expanded scope is recorded in `PRODUCT_REQUIREMENTS.md`. The Skill will orchestrate existing Agensi models and tools; this project does not build or train an AI model. All additions remain planned until Agensi runtime support and end-to-end behavior are verified. No paid services, hidden media transfers, or unsupported feature claims are permitted.


## Agensi runtime findings
See [AGENSI_CAPABILITY_MATRIX.md](AGENSI_CAPABILITY_MATRIX.md) for the public-documentation review and live-agent verification checklist. Agensi delivers Skill instructions and text files to the connected agent; scripts execute in that agent's temporary session. Local media processing therefore depends on the specific agent having verified file, Python, and subprocess access. The zero-cost baseline is local-first and must not invoke paid Agensi tools. No Agensi-connected end-to-end video test has been completed yet.
