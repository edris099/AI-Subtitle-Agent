# Capability Status Ledger — Anime-Subtitle for Agensi

**Canonical status ledger:** 2026-12-27  
**Scope:** 16 core requirements + 38 supplementary requirements  
**Release state:** Partial local prototype; real Faster-Whisper inference and Agensi end-to-end execution are not verified.

This file is the single source of truth for implementation status. `PRODUCT_REQUIREMENTS.md` defines what is approved; this ledger states what exists and what evidence is still required; `ROADMAP.md` tracks delivery order.

## Status definitions

- **Partial — local:** a bounded local component or workflow exists, but important parts of the requirement are missing or unverified.
- **Planned:** no implementation sufficient to claim the capability exists.
- **Not Agensi-verified:** applies to every item. Passing CI proves tested code behavior, not availability or quality in a real connected agent.
- **Excluded:** explicitly not approved and must not be implemented as default product behavior.

No requirement is marked fully complete or Agensi-verified. A partial status must not be promoted to complete merely because a supporting script or Skill exists.

## Core requirements (C01–C16)

| ID | Approved capability | Current status and local evidence | Acceptance gate still required |
|---|---|---|---|
| C01 | Automatic language detection | **Partial — local.** Faster-Whisper language metadata is recorded per processed chunk; the user can supply a language. | Validate real language detection on representative Japanese, English, Persian and mixed-language anime; report uncertainty and support override. |
| C02 | Multilingual and code-switch recognition | **Partial — local.** Per-chunk language metadata exists; no reliable per-cue or intra-cue code-switch detector is implemented. | Detect language changes at segment level and test code-switching with human-labelled examples. |
| C03 | Speaker diarization | **Planned.** No diarization model or speaker-turn labels are implemented. | Demonstrate a permitted free local diarization route; test speaker turns, overlapping speech and uncertainty. |
| C04 | Character-to-voice association | **Planned.** A24 stores user-approved character references but does not recognize or match voices. | Establish diarization and independent contextual evidence; require human correction and uncertainty. |
| C05 | Music and sound-effect handling | **Planned.** Volume/silence statistics do not classify music, speech or effects. | Test an available free event-classification/separation route and keep sound captions distinct from dialogue. |
| C06 | Visual OCR | **Partial — local.** Bounded sampled-frame OCR via Tesseract is available when the executable and language packs already exist. OCR text is not auto-merged into dialogue. | Test real anime frames, subtitle/sign/decorative-text separation, multilingual OCR and duplicate suppression. |
| C07 | Context-aware translation/localization | **Partial — local.** A localization Skill and cue-ID/fingerprint/protected-markup workflow exist; glossary QA checks structure and terms, not semantic quality. | Human-review naturalness, meaning, humor, register, honorifics and character voice across representative language pairs. |
| C08 | Terminology and name consistency | **Partial — local.** A23 approved-term glossary and A24 human-reviewed names/aliases provide explicit file-based reference data. | Validate cross-episode reuse, alias conflicts, inflection and target-language consistency in a complete project workflow. |
| C09 | Story/context understanding | **Planned.** The workflow can use user-supplied context, but no evidence-backed plot reasoning or persistent episode story memory is implemented. | Test context-grounded reasoning and explicit refusal to invent unavailable story facts. |
| C10 | Audio/video synchronization | **Partial — local.** Genuine ASR timestamps, chunk reconciliation and scene-change candidates exist; there is no verified visual-to-audio cue alignment. | Compare cue placement with representative source audio/video and measure sync errors; flag uncertain boundaries. |
| C11 | Automatic error correction | **Partial — local.** Deterministic QA, glossary/timing audits and a separate user-approved collision repair exist; no complete iterative ASR/translation correction loop exists. | Build traceable review-and-correction cycles and verify every change against source evidence. |
| C12 | Uncertainty detection | **Partial — local.** Partial chunk failures and segment-timestamp fallback are reported; genuine low-confidence, masked, clipped and unintelligible speech detection is not implemented. | Use genuine engine confidence or validated uncertainty signals and route ambiguous cues to human review. |
| C13 | Subtitle style profiles | **Partial — local.** Three allowlisted WebVTT presentation profiles exist; localization voice/style profiles are not implemented. | Test player rendering, fonts, contrast and placement; add user-selected linguistic style profiles separately. |
| C14 | Multi-file / episode processing | **Planned.** No batch orchestrator or automatic series-level job runner exists. | Process multiple files with per-file isolation, bounded resources, failure recovery and explicit continuity state. |
| C15 | Output quality controls | **Partial — local.** SRT/WebVTT structural QA, configurable CPL/line/CPS checks, timing utilities and style inspection exist. Metrics count code points, not full grapheme or rendered pixel widths. | Validate locale-specific layout, grapheme handling, target-player rendering and representative broadcaster/project standards. |
| C16 | Comprehensive processing report | **Partial — local.** Media and analysis scripts produce JSON reports for their own stages, including chunk outcomes and fallback information; there is no verified unified end-to-end delivery report. | Aggregate input properties, languages, engine/version, stage status, review flags, QA findings, outputs, and transfer/privacy disclosures; test delivery. |

## Supplementary approved requirements (A01–A38)

| ID | Approved capability | Current status and local evidence | Acceptance gate still required |
|---|---|---|---|
| A01 | Character relationship tracking | **Planned.** A24 stores character records but does not infer or track relationships. | Add evidence-linked relationship records, human review and cross-episode conflict handling. |
| A02 | Character profiles | **Partial — local.** A24 stores stable IDs, multilingual names/aliases, kind, descriptions, notes and review state; no validated voice profile exists. | Validate profile lifecycle and add voice notes only after reliable diarization evidence exists. |
| A03 | Figurative-language interpretation | **Planned.** No dedicated detector or evaluation set exists. | Test sarcasm, idioms, humor, cultural references and wordplay with expert review. |
| A04 | Emotion and delivery cues | **Planned.** No validated emotion/delivery classifier exists. | Evaluate evidence-based labels, false positives and optional human override. |
| A05 | Vocal-event labels | **Planned.** No implemented vocal-event classification exists. | Distinguish laughter, crying, shouting and whispering from ordinary dialogue using a permitted model. |
| A06 | Off-screen speaker context | **Planned.** No scene-aware speaker visibility model exists. | Test off-screen labels without assigning unsupported identities. |
| A07 | Cross-episode story continuity | **Planned.** A23/A24 JSON files support manually reused glossary/character references, not story memory. | Add explicit, versioned project context and test reuse/conflicts across episodes. |
| A08 | Overlapping dialogue handling | **Planned.** Timing overlap detection exists, but speaker separation and concurrent speech reconstruction do not. | Test diarization and overlapping-speaker transcript preservation against labelled audio. |
| A09 | Preflight audio assessment | **Partial — local.** Signal-level mean/peak volume and silence analysis are implemented. | Validate practical diagnostic value on noisy, clipped, quiet and compressed anime audio. |
| A10 | Noise reduction | **Planned.** No audio denoising stage exists. | Evaluate a free local denoiser while preserving original media and reporting processing provenance. |
| A11 | Background-music detection | **Planned.** Silence/volume statistics do not identify music. | Test music-region classification on real mixed dialogue/music samples. |
| A12 | Speech/music/effect separation | **Planned.** No source-separation stage exists. | Demonstrate free local separation, artifact analysis and speech-transcript impact. |
| A13 | Scene-change detection | **Partial — local.** FFmpeg scene-change candidates are extracted from bounded frame samples; they are not semantic scene labels. | Compare candidate cuts with human annotations and test false-positive/negative rates. |
| A14 | Visible-character detection | **Planned.** OCR and scene-change timestamps do not identify characters. | Test a permitted visual recognition capability on representative frames with identity uncertainty. |
| A15 | Voice/visible-character matching | **Planned.** No diarization or visual/voice association exists. | Require reliable diarization plus synchronized visual evidence and human correction. |
| A16 | Animated/on-screen text detection | **Partial — local.** Static OCR on sampled frames exists; motion tracking and stylized-text tracking do not. | Detect changing text over time, avoid subtitle/sign duplication and validate multilingual text. |
| A17 | Advanced ASS export | **Planned.** The product supports SRT/WebVTT only. | Implement ASS parsing/export and validate styles, positioning, fonts and round trips. |
| A18 | Dubbing/voice-over script output | **Planned.** No dedicated dubbing-script export exists. | Define speaker, timing, delivery and pronunciation fields; validate export without claiming audio generation. |
| A19 | Intelligent cue segmentation | **Partial — local.** Genuine word times are used when available; segment timestamps are used as fallback and may not meet word-level layout limits. | Validate real ASR inference, cue readability, word-time accuracy and fallback warnings on representative media. |
| A20 | Subtitle collision prevention | **Partial — local.** Read-only audit and conservative, opt-in SRT/WebVTT repair exist; sync impact and intentional overlaps need human review. | Test long overlap chains, simultaneous dialogue and source-audio synchronization. |
| A21 | Persian and RTL support | **Partial — local.** Unicode bidi direction profiling exists and preserves source characters; shaping/rendering is not verified. | Test Persian/Arabic mixed-direction shaping, punctuation and glyph rendering in real target players. |
| A22 | Subtitle styling preservation | **Partial — local.** WebVTT STYLE/REGION inspection and three allowlisted profiles exist; SRT global styling is unavailable. | Validate actual target-player fonts, contrast, positioning and rendering. |
| A23 | Series glossary | **Partial — local.** Portable versioned JSON glossary with candidate/approved/rejected states and approved-only QA exists. | Validate multi-episode reuse, conflict resolution, merges and continuity in a complete project workflow. |
| A24 | Character database | **Partial — local.** Portable human-reviewed multilingual character records and exact approved-name resolution exist. | Validate project reuse and review workflow; visual recognition and voice association remain separate capabilities. |
| A25 | Episode/project memory | **Planned.** A23/A24 files can be manually retained and reused; no automatic persistent project memory is claimed. | Implement only against a verified project-scoped persistence mechanism with user consent and recovery tests. |
| A26 | Translation version comparison | **Partial — local.** A standalone command compares two SRT/WebVTT versions against the source by cue position; it reports literal text differences, missing/extra counts, timing deltas and input hashes. No semantic quality score or automatic winner is claimed. | Evaluate semantic meaning, tone and register with source context and human review; test insertion/deletion alignment limits and representative multilingual projects. |
| A27 | Targeted reprocessing | **Planned.** Chunk-based transcription is not a user-directed cue/time-range reprocessing workflow. | Reprocess selected cues/ranges while preserving unaffected cue IDs and proving unaffected output is unchanged. |
| A28 | Interruption recovery | **Planned.** Partial failure reporting exists; resumable checkpoints are not implemented. | Test interrupted jobs, safe checkpoints, idempotent resume and cleanup. |
| A29 | Batch video processing | **Planned.** No multi-video batch orchestrator exists. | Test multiple inputs, resource caps, per-file outcomes and isolation. |
| A30 | User preference profiles | **Partial — local.** A standalone JSON profile manager supports explicit validation/resolution, typed preferences, monotonically increasing revisions, defaults, project overrides, reset, size/count limits and no-overwrite/symlink protection. Skills document opt-in use only; no automatic search, saving or application is allowed. | Verify real Skill use with user-selected profiles, per-turn override precedence, settings compatibility with actual QA/style tools, and Agensi temporary-script execution. |
| A31 | Multi-engine comparison | **Partial — local.** A standalone comparator reads two existing SRT/WebVTT outputs, aligns cues by bounded temporal-overlap components, reports literal text agreement/disagreement, unmatched cues, split/merged segmentation, timing deltas, transcript hashes and optional user-supplied engine/run metadata. It does not execute engines, measure performance, establish accuracy, detect omissions, or select a winner. | Run a user-approved difficult segment through two permitted free engines that are already available in the target agent; verify engine provenance, no undisclosed media transfer, resource metrics, alignment behavior and findings against audio or trusted ground truth. |
| A32 | Per-cue confidence reporting | **Partial — local.** The Faster-Whisper adapter records per-cue mean/min from native word-level `probability` values only when every word in the cue has a finite value in [0,1]. Missing/invalid values and segment-level fallback are reported as unavailable; the report marks scores `calibrated: false`. They are not percentages of correctness. | Validate real model output and calibration against human-labelled multilingual anime audio; confirm usefulness for review triage in the target agent. Never treat a proxy as verified correctness or auto-drop cues. |
| A33 | Omission detection | **Planned.** No audio-to-transcript coverage detector exists. | Compare audio evidence and transcript coverage, then measure missed-dialogue recall and false alarms. |
| A34 | Visual synchronization review | **Planned.** Scene-change candidates do not provide cue-to-frame synchronization review. | Review cue boundaries against selected frames and source media with measurable sync findings. |
| A35 | Video preview with subtitles | **Planned.** No video preview/rendering workflow exists. | Demonstrate safe preview capability without source overwrite or unsupported output claims. |
| A36 | Subtitle editing workflow | **Planned.** Deterministic file operations are not an interactive cue editor. | Support human cue edits, change tracking, validation and source preservation. |
| A37 | Hard-subtitle rendering | **Planned.** No subtitle burn-in operation exists. | Render only to a new output file and validate codecs, fonts, synchronization and resource limits. |
| A38 | Embedded subtitle track output | **Planned.** No subtitle muxing operation exists. | Mux as a separate track into a new copy and validate playback, metadata and source preservation. |

## Explicit exclusions

| Requirement | Status |
|---|---|
| Bilingual subtitle output (original proposal item 17) | **Excluded — not approved** |
| SDH subtitle output (original proposal item 19) | **Excluded — not approved** |

## Current release gates

1. **Local product quality:** continue security, adversarial, malformed-media, stress, round-trip and cross-platform tests; CI currently validates Python 3.11–3.13 on its configured runner.
2. **Real ASR quality:** test actual Faster-Whisper inference and representative Japanese/English/Persian/multilingual anime audio. Current CI mocks the model and media tools.
3. **Agensi runtime:** execute the runtime capability probe only after the agreed local review gate; then test a user-approved small sample from input to delivered subtitle and report.
4. **Visual and RTL validation:** confirm OCR, frame access, Persian shaping, WebVTT rendering and any timing changes in representative target players.
5. **Expanded capabilities:** implement and verify each planned requirement separately; do not treat approval, documentation or a supporting Skill as evidence of completion.

**Latest validated package-input baseline (2026-12-27):** CI run [`52163186665`](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/52163186665) validated package-input commit `75014b2512247276803777abdc86404f496f2299` on Python 3.11, 3.12 and 3.13. All three jobs compiled the project, passed **199 tests plus 62 subtests**, and built/verified the package. The built Skill ZIP contains 6 Skills, 12 standalone scripts and 20 ZIP entries; size **84,708 bytes**, SHA-256 `a617c8eea7f8d7f70ae9451caff293067ec12b5891812c9e3dc8b64e35f46db4`. `media_pipeline.py` is **19,402 bytes**, 598 bytes below the 20,000-byte guideline; the builder enforces at least 500 bytes headroom for this script and 100 bytes for all other scripts. GitHub Actions artifact `17997268266` is 83,600 bytes (wrapper artifact SHA-256 `e1b67d66a68697d9be101511fa1c5a02d103f81e5300fa829dd9b8eb5705f`; expires 2027-01-03 19:57:16 UTC). This verifies code and packaging only; it does not verify Agensi runtime, Faster-Whisper inference, subtitle accuracy, or end-to-end file delivery.


**Latest code-bearing package CI (2026-12-27):** code-bearing commit `a5a10140788753223d61e88be602b9a10be39c15` passed CI run [**52163374512**](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/52163374512) on Python 3.11, 3.12 and 3.13: 199 tests plus 62 subtests per job, compilation and package validation all succeeded. The documentation-only sync commit `9a32965de944a8c706ce228f80dadf6c02fc96c7` then passed CI run [**52163861675**](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/52163861675) across all three Python versions, with the same test/compile/package checks. Its latest wrapper artifact is `17996553998` (83,600 bytes; SHA-256 `5fd3d32bc3004ae6c82cb5d9a9a0823bd7841aefd911c8b6538f08a4d10f6f01`; expires 2027-01-03 20:02:54 UTC). The exact Skill ZIP content is unchanged at 84,708 bytes with SHA-256 `a617c8eea7f8d7f70ae9451caff293067ec12b5891812c9e3dc8b64e35f46db4`. This remains CI/package verification only, not a real ASR or Agensi-agent acceptance test.
