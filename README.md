# SubtitleCraft Suite

A planned, agent-native toolkit for professional subtitle localization, validation, timing repair, and optional local transcription.

**Repository:** [edris099/AI-Subtitle-Agent](https://github.com/edris099/AI-Subtitle-Agent)  
**Status:** Foundation and product specification  
**Marketplace target:** Agensi  
**Build principle:** Maximum practical quality with zero paid APIs, subscriptions, or bundled commercial services.

## What we are building

A cohesive skill pack for AI agents that helps creators, translators, and editors take subtitle files from source to delivery:

1. **Subtitle Localization** — translate cue text with the agent's available language model while preserving cue IDs and timestamps; support project glossaries, style instructions, and review passes.
2. **Subtitle Quality Inspector** — detect structural, timing, reading-speed, line-length, consistency, and localization-integrity problems; produce a repair plan and report.
3. **Subtitle Timing & Format Toolkit** — shift and scale timecodes, validate and normalize cues, and convert supported subtitle formats without silently changing meaning.
4. **Local Video Transcription** — optional transcription through local Faster-Whisper and FFmpeg when the buyer already has the prerequisites or explicitly chooses to install/download them.

The first release targets **SRT and WebVTT**. ASS/SSA and additional formats are later roadmap items, not promised until implemented and tested.

## Product rules

- No paid transcription or translation APIs are required by the scripts.
- Deterministic file processing runs locally using small, self-contained scripts.
- Translation is performed by the buyer's AI agent. The model provider may process text according to that provider's own privacy and billing terms; the scripts do not silently send source files to a translation endpoint.
- No automatic dependency installation, model download, network request, or destructive file operation without clear user consent.
- No bundled executables, model weights, virtual environments, or third-party dependency folders.
- Each packaged script must run independently and stay below Agensi's recommended 20 KB logic guideline.
- The Windows desktop project [Anime-Subtitle](https://github.com/edris099/Anime-Subtitle) remains separate and unchanged. It is a reference for product requirements; code reuse is reviewed before any copying.

## Why this is not just another subtitle generator

The market already has transcription, translation, and basic SRT/VTT QA skills. This project will compete on a **complete, auditable localization workflow**: project glossary consistency, language-aware QA profiles, cue/timecode integrity, batch handling, safe repair previews, and clear reports. No claim of superior translation accuracy will be made without comparative tests.

## Project documentation

- [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md) — durable context and operating rules
- [ROADMAP.md](ROADMAP.md) — staged delivery plan
- [ARCHITECTURE.md](ARCHITECTURE.md) — Agensi-compatible design
- [COMPETITIVE_ANALYSIS.md](COMPETITIVE_ANALYSIS.md) — market observations and differentiation
- [AGENSI_PACKAGING.md](AGENSI_PACKAGING.md) — marketplace packaging constraints
- [SECURITY.md](SECURITY.md) — privacy and security requirements
- [DECISIONS.md](DECISIONS.md) — decision register
- [CHANGELOG.md](CHANGELOG.md) — verified changes

## Current state

This repository is at the foundation stage. Product documentation is being established before feature code is added. No packaged skill has been submitted to Agensi, and no feature is described as complete until its tests have actually run.
