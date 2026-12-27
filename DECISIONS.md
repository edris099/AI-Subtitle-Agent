# Decision Register

| ID | Decision | Status | Reason |
|---|---|---|---|
| D-001 | Keep Anime-Subtitle and AI-Subtitle-Agent as separate repositories. | Accepted | Protect the Windows desktop app from Agensi-specific architecture. |
| D-002 | Build an agent-native skill pack, not a GUI app copied into a ZIP. | Accepted | Agensi executes SKILL.md instructions and standalone scripts in the buyer's session. |
| D-003 | Optimize for zero paid implementation/runtime APIs. | Accepted | Product owner requires no spend; local/free tools are preferred. |
| D-004 | Core subtitle processing should use Python standard library where possible. | Accepted | Small footprint, portability, no bundled dependencies. |
| D-005 | Every packaged script must be standalone. | Accepted | Agensi runs scripts from temporary files and removes them. |
| D-006 | Keep each script's logic below 20 KB where practical. | Accepted | Agensi's documented reviewability recommendation. |
| D-007 | MVP formats are SRT and WebVTT. | Accepted | Establish strong parse/serialize and round-trip behavior before expanding scope. |
| D-008 | Agent performs semantic translation; scripts enforce structural integrity and QA. | Accepted | Avoid paid translation APIs and preserve cue IDs/timings deterministically. |
| D-009 | Local transcription is optional and requires preflight and explicit approval for installs/downloads. | Accepted | Avoid automatic network activity and hidden setup costs. |
| D-010 | Build a cohesive suite around localization QA, timing integrity, and project workflows. | Accepted | Generic transcription and basic translation already have marketplace competitors. |
| D-011 | No source code is copied from Anime-Subtitle until ownership/licensing and suitability are reviewed. | Accepted | The visible root tree did not show a LICENSE file; avoid unverified reuse assumptions. |
| D-012 | Non-trivial changes start on a feature/foundation branch and are reviewed before merge; owner-authorized, low-risk documentation-only fixes may be committed directly to `main`. Code changes to `main` require explicit authorization within the approved scope. | Accepted | Protect `main` while allowing the owner's explicitly approved small maintenance changes. |
| D-013 | Glossary verification is a separate standalone skill/script. | Accepted | Preserve Agensi's per-script size and isolation constraints while adding deterministic terminology checks. |
| D-014 | Prefer genuine word-level model timestamps for cue segmentation; fall back to actual segment timestamps when unavailable. | Accepted | Avoid invented timing while producing readable cues through configurable duration, line, CPL, CPS and pause limits. |
| D-015 | Keep `CAPABILITY_STATUS.md` as the canonical status ledger for every approved requirement. | Accepted | Prevent approval, documentation, partial local foundations, CI verification and real Agensi verification from being conflated. |

## Open decisions

- Final public product/pack name and marketplace listing title.
- Exact MVP thresholds and language-specific QA defaults.
- Whether ASS/SSA should be part of a paid follow-up release.
- How to expose and enable the local transcription route in the target Agensi agent, after the deferred live-runtime probe confirms its actual capabilities.
- Public repository license, once source ownership and release intent are confirmed.
- Initial listing price, after a buyer-journey test and comparison refresh.
