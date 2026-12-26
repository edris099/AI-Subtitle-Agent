# Competitive Analysis

## Research snapshot

Marketplace pages and Agensi creator documentation were reviewed on 2026-12-26. Marketplace listings can change; recheck them before final pricing or submission.

### Direct and adjacent listings observed

| Listing | Observed offer | Strategic implication |
|---|---|---|
| Video Transcriber (free) | Local transcription, SRT/VTT, text and timestamped notes; no speaker labels or translation listed | Basic transcription alone is not a strong paid differentiator. |
| Video Subtitle Generator ($5) | Local Whisper transcription plus translation through local model options; SRT/VTT; asks before installing or using paid APIs | A generic end-to-end generator already exists. |
| Subtitle Translator: SRT/VTT with Reading-Speed QA ($5) | Agent translates, Node scripts preserve timing and apply configurable line/CPS QA | Translation plus simple QA is also directly covered. |
| subtitle generator pro ($8) | Local transcription, translation, batch processing, and burned-in captions are advertised | A feature-count race against broad generators is not a sound strategy. |
| Shortform Kinetic Captions | ASS caption generation from timestamped transcripts for vertical/social formats | Styled caption generation is an adjacent niche. |

Sources:
- https://www.agensi.io/skills/video-transcriber
- https://www.agensi.io/skills/video-subtitle-generator
- https://www.agensi.io/skills/subtitle-translator-srt-vtt-with-reading-speed-qa
- https://www.agensi.io/skills/subtitle-generator-pro
- https://www.agensi.io/skills/shortform-kinetic-captions-9-16-ass-subtitle-builder

## Product opportunity

The opportunity is not to claim that we are the first subtitle generator. The product should be positioned as a **subtitle localization production and QA suite** with verifiable workflow controls:

- project-level glossary and terminology consistency;
- stable cue identity through translation batches;
- exact timing preservation checks;
- source/target bilingual comparison;
- language-aware QA profiles rather than English limits copied to every language;
- detection of untranslated fragments, missing cues, broken placeholders/tags, inconsistent names, and suspicious cue changes;
- safe repair plans, dry-run preview, and before/after reports;
- batch projects with traceable manifests.

The glossary and timing-integrity auditor is now implemented as a prototype with unit tests. Other items in this list remain roadmap targets until implemented and tested.

## Important limits

- A script can deterministically verify file structure, timing, lengths, and termbase matches. It cannot prove semantic translation quality.
- Translation is performed by the agent model. Quality, privacy, and possible service cost depend on the buyer's chosen agent and model.
- Local transcription accuracy varies with language, audio quality, speaker overlap, and model size.
- There is no guarantee of Agensi approval, product visibility, sales, or revenue.

## Positioning hypothesis

Lead with reliability and control: **translate, validate, and deliver subtitle projects without losing cue timing or terminology**. Include local transcription as an optional starting point rather than the only reason to buy the pack.

Validate this hypothesis with agent-based usability tests and real sample projects before fixing the final marketplace name or price.
