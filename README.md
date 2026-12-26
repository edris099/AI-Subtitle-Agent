# SubtitleCraft Suite

A planned, agent-native toolkit for professional subtitle localization, validation, timing repair, and optional local transcription.

**Repository:** edris099/AI-Subtitle-Agent  
**Status:** Core prototype on the project-foundation branch  
**Marketplace target:** Agensi  
**Build principle:** Maximum practical quality with zero paid APIs, subscriptions, or bundled commercial services.

## What this project is

A cohesive skill pack for AI agents that helps creators, translators, and editors take subtitle files from source to delivery:

1. **Subtitle Localization** — translate cue text with the agent's available language model while preserving cue IDs and timestamps; support project glossaries, style instructions, and review passes.
2. **Subtitle Quality Inspector** — detect structural, timing, reading-speed, line-length, sequence, and localization-integrity problems; produce an audit report.
3. **Subtitle Glossary and Timing Integrity Auditor** — check approved terms in translated cues and verify cue counts and timestamps against the source.
4. **Subtitle Timing & Format Toolkit** — shift and scale timecodes, validate and normalize cues, and convert supported subtitle formats without silently changing meaning.
5. **Local Video Transcription** — optional future workflow using local Faster-Whisper and FFmpeg when the buyer already has prerequisites or explicitly chooses to install/download them. It is not implemented in the current prototype.

The first release targets **SRT and WebVTT**. ASS/SSA and additional formats are later roadmap items, not promised until implemented and tested.

## Current prototype

Implemented in the current prototype:
- self-contained SRT/WebVTT parsing and serialization;
- structural and optional layout/reading-speed audits;
- out-of-order, overlap, repeated-text, sequence, and duplicate-ID findings;
- time shifting and scaling;
- SRT/WebVTT conversion with warnings about metadata loss;
- translation batch preparation with stable cue IDs and a source fingerprint;
- translation application that rejects missing, duplicated, extra, empty, or stale cue translations;
- protected markup/placeholder checks and source timing preservation;
- a standalone glossary auditor for required term mappings, cue counts, and timestamp integrity;
- four focused Agensi SKILL.md instructions and unit tests.

These capabilities are a prototype, not a marketplace-approved release. See TESTING.md for exact coverage and known gaps.

## Cost, privacy, and dependencies

- Deterministic processing uses Python's standard library; no paid API or subscription is required by these scripts.
- The localization script does not call a translation endpoint. The buyer's AI agent performs translation. Its model provider may process text under that provider's own privacy and billing terms; the skill must disclose this.
- Source subtitle files are processed locally by scripts; there are no hidden uploads, telemetry, or analytics.
- The optional transcription workflow is not part of this prototype. It must not install packages or download model weights without explicit consent.
- No executables, model weights, virtual environments, or dependency folders are bundled.

## Agensi compatibility

Run `python tools/build_skill_pack.py --output dist/subtitlecraft-suite.zip` to create and validate the submission ZIP. The builder checks required files, all Skill frontmatter, unique Skill names, standalone script size limits, archive paths, ZIP integrity, SHA-256 manifest, and the 50 MB limit. It includes only the selected product files, not tests or development documentation.

Each packaged script is standalone. Agensi runs scripts from temporary files and removes them; scripts must not import sibling helper files or assume a persistent extracted package directory. The scripts are kept under the platform's recommended size guideline. Current documented packaging and security rules are recorded in AGENSI_PACKAGING.md; recheck official documentation before submission.

## Differentiation

Basic transcription and SRT/VTT translation already exist in the marketplace. The product hypothesis is a controlled localization-production workflow: project glossary consistency, stable cue identity, precise timecode integrity, bilingual checks, language-aware QA, safe repair previews, batch handling, and traceable reports. Some differentiators are implemented as a prototype; the remaining workflow features must be implemented and tested before being advertised as delivered capabilities. No claim of superior translation accuracy is made.

## Development

- Durable project goals and user/assistant responsibilities: PROJECT_CONTEXT.md
- Technical design: ARCHITECTURE.md
- Build sequence: ROADMAP.md
- Platform requirements: AGENSI_PACKAGING.md
- Security rules: SECURITY.md
- Decisions: DECISIONS.md
- Test instructions and limitations: TESTING.md
- Changes: CHANGELOG.md

## Source project

The independent Windows desktop application remains at https://github.com/edris099/Anime-Subtitle. This Agensi repository is separate and does not modify that project. Reuse of source code is reviewed separately; the original repository's applicable license must be checked before copying code.

## Honest release status

No Agensi submission has been approved. No sales or ranking are guaranteed. The current unit tests do not prove semantic translation quality, audio synchronization, cross-platform behavior, or marketplace acceptance.
