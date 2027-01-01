# Project Context

## Mission — source of truth

Build **Anime-Subtitle for Agensi**: an Agensi-native Skill product that brings the core purpose and user-facing workflow of the original Anime-Subtitle project into an AI-agent environment.
The primary job is not merely subtitle-file cleanup. It is to help a user turn an anime/video file into accurate, synchronized subtitles, then review, localize/translate, quality-check, and export them. The original project defines the product's functional requirements; the Agensi environment defines how those capabilities must be delivered.

**Original project:** https://github.com/edris099/Anime-Subtitle  
**Agensi implementation repository:** https://github.com/edris099/AI-Subtitle-Agent

## Required end-to-end product workflow
1. Accept a user-selected anime/video file and confirm supported input and output locations.
2. Extract audio and inspect media duration using an explicitly available, safe media-processing capability.
3. Transcribe speech with timestamps using the best compatible native-agent, local, or explicitly approved connected-provider route available in the buyer's environment.
4. Support long media through bounded/chunked processing, overlap handling, cancellation where available, and recovery/reporting for partial failures.
5. Reconcile chunk boundaries and validate timestamped segments.
6. Generate SRT and WebVTT outputs.
7. Offer subtitle translation/localization through the agent's available model while preserving cue identity, timing, protected markup, glossary terms, and style requirements.
8. Run structural, timing, readability, and localization QA; report uncertainty and items needing human review.
9. Deliver the generated files and a clear processing report without overwriting source media or existing outputs.

A user should be able to request the main job in ordinary language, not manually orchestrate unrelated utilities. The Skill should guide the agent through the workflow, select only capabilities actually available, explain missing prerequisites, and never pretend a stage succeeded when it did not.

## Approved expanded product scope

The owner has approved all capabilities in `PRODUCT_REQUIREMENTS.md`. Approval records product scope; it does not imply implementation or runtime availability. The canonical feature-by-feature implementation state and next acceptance gates are in `CAPABILITY_STATUS.md`. A subset is now implemented locally (video/audio extraction, adaptive local ASR adapter, audio/visual preflight, OCR, word-time cue segmentation, subtitle utilities, structural QA, delivery/mux/burn/preview, hash-locked editing, project context, unified reports, batch/resume, range reprocessing and optional FFT denoising). New workflow capabilities remain partial until they pass fresh CI and real-runtime/domain acceptance; core semantic/audio-visual capabilities such as diarization, separation, character recognition/voice identity, story understanding and omission detection remain partial or planned. See `CAPABILITY_STATUS.md` for the item-by-item product state and acceptance gates, `ROADMAP.md` for delivery order, and `AGENSI_CAPABILITY_MATRIX.md` for Agensi evidence.

## Functional parity with the original Anime-Subtitle
The original repository currently documents and implements video-to-audio extraction through FFmpeg/FFprobe; overlapping audio chunking; offline Faster-Whisper transcription with model, language, CPU/CUDA, and compute-type choices; Cloudflare Workers AI Whisper as an optional online engine; segment normalization, overlap reconciliation, diagnostics, progress/cancellation hooks; SRT and WebVTT export; and a Windows GUI/CLI.
The Agensi product must preserve the **core video-to-subtitle outcome**, not copy the Windows GUI. It should adapt the workflow to agent interaction and Agensi's real execution model. Feature parity must be measured stage by stage and documented; a feature is not complete merely because a Skill mentions it.

## Non-negotiable product principles
1. **Maximum practical quality:** prioritize reliable results, robust edge-case handling, and useful workflows over superficial feature count.
2. **Buyer-directed cost:** do not silently incur charges. Free/local routes may be preferred when suitable, but do not impose the creator's budget on buyers. Disclose provider and exact price and obtain explicit approval before paid processing.
3. **No quality theater:** do not advertise unimplemented features, untested behavior, or unsupported accuracy claims.
4. **User-directed privacy:** explain local and external routes accurately. Do not impose local-only processing; any external media transfer requires clear disclosure and explicit user consent. No hidden telemetry or transfers.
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
The owner has approved 38 additional capabilities listed in `PRODUCT_REQUIREMENTS.md`. The two excluded suggestions are bilingual subtitle output and SDH subtitle output. These are Skill orchestration requirements using existing models/tools available in Agensi; the project is not intended to create or train an AI model. All capabilities remain subject to verified runtime support, buyer-directed privacy and cost consent, testing, and honest status reporting.


## Agensi public runtime review
The official public documentation review is recorded in AGENSI_CAPABILITY_MATRIX.md. Agensi Skills are delivered to and executed by the buyer's connected agent; scripts run as standalone temporary files, and bundled dependencies/binaries are not permitted. Local media processing is therefore agent-specific and must be proven with a live capability probe. Agensi hosted tools may be paid per use, so they are optional routes that require exact price disclosure and explicit buyer approval. We use the connected agent's existing model for reasoning/localization; we do not build or train a model. No real Agensi video-to-subtitle run has been verified yet.


## Runtime probe
A read-only Agensi Runtime Capability Probe is included in this repository to help establish the actual connected agent's local Python, subprocess, FFmpeg/FFprobe, package and optional media-path capabilities. It must not install, download, upload, read secrets, or overwrite user files. Its results are unknown until a real Agensi-connected agent runs it.


## Verified project baseline — 2026-12-27

- The last code-bearing baseline is commit `a5a10140788753223d61e88be602b9a10be39c15`; CI run `52163374512` passed on Python 3.11/3.12/3.13 with 199 tests plus 62 subtests per job, compilation and package validation. The verified Skill ZIP is 84,708 bytes with SHA-256 `a617c8eea7f8d7f70ae9451caff293067ec12b5891812c9e3dc8b64e35f46db4`.
- Documentation-only synchronization commits `9a32965de944a8c706ce228f80dadf6c02fc96c7` and `2dc701e888f4dad07d0afb99b5758276be01319f` each passed their CI runs (`52163861675` and `52164054871`); each matrix job passed compilation, 199 tests plus 62 subtests, and package validation. No product code or package inputs were changed by those documentation commits.
- `main` is currently unprotected; there are no open PRs or issues. No LICENSE has been selected. Real Faster-Whisper inference, trusted-subtitle accuracy, connected-Agent/Agensi execution and output delivery remain unverified. No listing publication or payout action has been taken.


## Integrated candidate status — 2027-01-01

The best-supported integration base is `integration/subtitlecraft-0.2.1-complete-audit-2027-01-01`, currently at `829ef54811f29bf93fed93a5b48d45d21477f9d0`. It preserves six Skills and 26 unique standalone Python scripts. The intended Agensi ZIP contains 36 unique entries: six Skills, 26 scripts, three root documents (`README.md`, `LIMITS.md`, `MODEL_COMPATIBILITY.md`) and `MANIFEST.sha256`. Tests, ledgers and development context are not shipped.

An independent hardening branch, `qa/release-hardening-2027-01-01`, is tracked by draft PR [#15](https://github.com/edris099/AI-Subtitle-Agent/pull/15), currently at `37e9d3da9e6316caed509b18a3df0b62473a0eba`. It fixes the import-time 20 MiB default capture in `subtitle_engine_compare.input_file`, makes `media_analysis.run_command` honor the global `--no-safety-limits` override even when a caller supplies a narrower output cap, adds large-input/output regressions, asserts the 26-script list is unique, and accepts valid short-form WebVTT times in `subtitle_coverage_audit.py`.

**QA evidence for the isolated branch:** workflow [53178944067](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/53178944067) passed all four jobs: Python 3.11/3.12/3.13 and the FFmpeg-enabled suite (375 tests plus 65 subtests). The CI artifact was downloaded and independently inspected for QA only: the inner package has 36 unique entries, its ZIP CRC passes, all 35 SHA-256 manifest entries match, and there are no duplicate names, extra files or symlinks. Inner ZIP SHA-256: `27f53d8cb7216a3dfea19d916a5944625c66f66ab224b3e52ca9923c99c8ae3d`. The artifact is a CI validation output, not a user delivery or marketplace submission. PR #15 remains draft and unmerged; the branch's fixes still need to be incorporated and revalidated with the integration head before any release claim.

The integration base also has private POSIX output permissions for project/speaker-map revisions (mode `0600`) and requires relationships to reference approved A24 character records; dedicated tests cover those behaviors. The buyer-facing route policy remains adaptive: local/native routes are preferred when suitable; external paid routes are allowed only with provider/destination/data-handling disclosure, an exact quote and explicit buyer consent. Do not revert to a global zero-cost-only policy.

This is **not** release approval. Agensi still reports version 0.2.0 as live and security-approved; 0.2.1 is unsubmitted and not live. The capability ledger records 53 partial, 1 planned (A12 speech/music/effect source separation), and 0 complete. A11 is generic event scoring, not isolated background music; A12 has no implemented source-separation stage; A14 is generic character presence, not identity recognition. No real connected-Agent input-to-delivery acceptance, Agensi 0.2.1 security review, anime-domain benchmark across Japanese/English/Persian/mixed/dubbed material, or target-player/RTL/audio-sync validation has been completed. Do not provide the package or submit a listing update until those release gates are resolved or the product owner explicitly accepts the remaining limitations.
