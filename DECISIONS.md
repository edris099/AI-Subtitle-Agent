# Decision Register

| ID | Decision | Status | Reason |
|---|---|---|---|
| D-001 | Keep Anime-Subtitle and AI-Subtitle-Agent as separate repositories. | Accepted | Protect the Windows desktop app from Agensi-specific architecture. |
| D-002 | Build an agent-native skill pack, not a GUI app copied into a ZIP. | Accepted | Agensi executes SKILL.md instructions and standalone scripts in the buyer's session. |
| D-003 | Do not silently incur costs; allow buyer-directed paid or free routes. | Superseded | The original creator-budget restriction must not be imposed on buyers. Exact paid prices require explicit approval. |
| D-019 | Use adaptive capability routing across native agent, local, and connected-provider execution. | Accepted | Buyers have different agents, OSes, hardware, models, languages, privacy needs, and budgets. |
| D-004 | Core subtitle processing should use Python standard library where possible. | Accepted | Small footprint, portability, no bundled dependencies. |
| D-005 | Every packaged script must be standalone. | Accepted | Agensi runs scripts from temporary files and removes them. |
| D-006 | Keep each script's logic below 20 KB where practical. | Accepted | Agensi's documented reviewability recommendation. |
| D-007 | MVP formats are SRT and WebVTT. | Accepted | Establish strong parse/serialize and round-trip behavior before expanding scope. |
| D-008 | Agent performs semantic translation; scripts enforce structural integrity and QA. | Accepted | Avoid paid translation APIs and preserve cue IDs/timings deterministically. |
| D-009 | Local transcription is optional and requires preflight and explicit approval for installs/downloads. | Accepted | Avoid automatic network activity and hidden setup costs. |
| D-010 | Build a cohesive suite around localization QA, timing integrity, and project workflows. | Accepted | Generic transcription and basic translation already have marketplace competitors. |
| D-011 | No source code is copied from Anime-Subtitle until ownership/licensing and suitability are reviewed. | Accepted | The visible root tree did not show a LICENSE file; avoid unverified reuse assumptions. |
| D-012 | Low-risk bug fixes, bounded improvements and small in-scope features may be committed directly to `main` without repeated confirmation after review and relevant tests. Use a feature branch and obtain explicit approval for architectural, breaking, high-risk, destructive or scope-expanding changes. | Accepted | The owner authorized autonomous routine maintenance while retaining approval gates for material decisions and risky changes. |
| D-013 | Glossary verification is a separate standalone skill/script. | Accepted | Preserve Agensi's per-script size and isolation constraints while adding deterministic terminology checks. |
| D-014 | Prefer genuine word-level model timestamps for cue segmentation; fall back to actual segment timestamps when unavailable. | Accepted | Avoid invented timing while producing readable cues through configurable duration, line, CPL, CPS and pause limits. |
| D-015 | Keep `CAPABILITY_STATUS.md` as the canonical status ledger for every approved requirement. | Accepted | Prevent approval, documentation, partial local foundations, CI verification and real Agensi verification from being conflated. |
| D-016 | Preserve all existing features, files and behavior; remove or replace them only when the owner explicitly authorizes it. | Accepted | Prevent accidental loss of existing project functionality during fixes and improvements. |
| D-017 | Ship a public, hardware-adaptive workflow; do not hardcode the creator's CPU, GPU, OS, memory or model cache as a universal requirement. | Accepted | Every buyer's connected Agent may run on different hardware and toolchains; select supported local backends dynamically and keep explicit overrides. |
| D-018 | Keep safety/resource caps visible and configurable where practical; preserve path, privacy, no-overwrite and no-automatic-download safeguards. | Accepted | Avoid arbitrary limits blocking capable users without removing protections against data loss, hidden transfers or unbounded resource use. |

| D-020 | Treat the expanded batch, project, edit, reporting, conversion and delivery utilities as partial local workflow foundations until real connected-agent and domain acceptance proves otherwise. | Accepted | File utility coverage does not establish semantic/audio-visual ML capability, anime accuracy, output attachment delivery, or marketplace execution. |
| D-021 | Provider adapters must follow the current live tool schemas and quote the exact request configuration before execution. | Accepted | Tool limits, supported languages, add-on prices, billing holds and media-transfer semantics are provider-specific and may change. |

## Open decisions

- Final public product/pack name and marketplace listing title.
- Exact MVP thresholds and language-specific QA defaults.
- Whether ASS/SSA should be part of a paid follow-up release.
- How to expose and enable the local transcription route in the target Agensi agent, after the deferred live-runtime probe confirms its actual capabilities.
- Public repository license, once source ownership and release intent are confirmed.
- Initial listing price, after a buyer-journey test and comparison refresh.

| D-022 | Speaker-to-character association is a per-recording, human-reviewed mapping from diarization labels to approved A24 character IDs; never infer identity from a speaker label or provider confidence alone. | Accepted | Explicit cue/frame evidence and current character approval are required. Candidate mappings do not resolve until a human approves them. |

| D-023 | Treat TFLite audio-event scores and YOLOX character boxes as generic candidate evidence only; do not infer anime-specific sound meaning, named identity, speaker identity or lip-sync from them. | Accepted | The selected local models are generic and uncalibrated; no anime-domain evaluation is available. |
| D-024 | Per-cue visible/offscreen observations must be human-reviewed and bound to the same recording/series speaker map, approved A24 character and explicit frame/cue evidence. | Accepted | No detection does not imply offscreen; a model box does not prove a character is speaking. |
| D-025 | Subtitle coverage warnings require an independently produced timed transcript and measure cue-time overlap only. | Accepted | A low coverage ratio is a review flag, not proof of omitted words; semantic matching and audio recall are out of scope. |
