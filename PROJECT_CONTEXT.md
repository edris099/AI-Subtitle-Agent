# Project Context

## Mission — source of truth

Build **Anime-Subtitle for Agensi**: an Agensi-native Skill product that brings the core purpose and user-facing workflow of the original Anime-Subtitle project into an AI-agent environment.
The primary job is not merely subtitle-file cleanup. It is to help a user turn an anime/video file into accurate, synchronized subtitles, then review, localize/translate, quality-check, and export them. The original project defines the product's functional requirements; the Agensi environment defines how those capabilities must be delivered.

**Original project:** https://github.com/edris099/Anime-Subtitle  
**Agensi implementation repository:** https://github.com/edris099/AI-Subtitle-Agent

## Required end-to-end product workflow
1. Accept a user-selected anime/video file and confirm supported input and output locations.
2. Extract audio and inspect media duration using an explicitly available, safe media-processing capability.
3. Transcribe speech with timestamps using an already-included native Agent capability with no additional charge, an already-available local model, or a user-supplied transcript.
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
2. **Strict zero-incremental-cost boundary:** use only local tools and model weights already available, native Agent capabilities already included without additional per-use charges, or user-supplied transcript/subtitle files. Never invoke paid Agensi tools, paid APIs, hosted ASR, subscriptions or third-party media-transfer services. If no permitted transcription route exists, state the blocker.
3. **No quality theater:** do not advertise unimplemented features, untested behavior, or unsupported accuracy claims.
4. **Local privacy:** keep media on the selected local/native Agent route. Do not transfer media to third-party providers. No hidden telemetry, uploads or external processing.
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
The official public documentation review is recorded in AGENSI_CAPABILITY_MATRIX.md. Agensi Skills are delivered to and executed by the buyer's connected agent; scripts run as standalone temporary files, and bundled dependencies/binaries are not permitted. Local media processing is agent-specific and must be proven with a live capability probe. Paid Agensi tools are excluded from this product. We use only an already-included Agent model with no additional per-use charge or local models already available; we do not build or train a model. No real Agensi video-to-subtitle run has been verified yet.


## Runtime probe
A read-only Agensi Runtime Capability Probe is included in this repository to help establish the actual connected agent's local Python, subprocess, FFmpeg/FFprobe, package and optional media-path capabilities. It must not install, download, upload, read secrets, or overwrite user files. Its results are unknown until a real Agensi-connected agent runs it.


## Verified project baseline — 2026-12-27

- The last code-bearing baseline is commit `a5a10140788753223d61e88be602b9a10be39c15`; CI run `52163374512` passed on Python 3.11/3.12/3.13 with 199 tests plus 62 subtests per job, compilation and package validation. The verified Skill ZIP is 84,708 bytes with SHA-256 `a617c8eea7f8d7f70ae9451caff293067ec12b5891812c9e3dc8b64e35f46db4`.
- Documentation-only synchronization commits `9a32965de944a8c706ce228f80dadf6c02fc96c7` and `2dc701e888f4dad07d0afb99b5758276be01319f` each passed their CI runs (`52163861675` and `52164054871`); each matrix job passed compilation, 199 tests plus 62 subtests, and package validation. No product code or package inputs were changed by those documentation commits.
- `main` is currently unprotected; there are no open PRs or issues. No LICENSE has been selected. Real Faster-Whisper inference, trusted-subtitle accuracy, connected-Agent/Agensi execution and output delivery remain unverified. No listing publication or payout action has been taken.


## Integrated candidate status — 2027-01-01

The release-audit branch is `audit/subtitlecraft-v0.2.1-release`, tracked by draft PR [#11](https://github.com/edris099/AI-Subtitle-Agent/pull/11), based on the reconciled adaptive runtime. It contains 23 standalone scripts across 6 Skills, three shared root text files (README, LIMITS, MODEL_COMPATIBILITY), and a SHA-256 manifest. Tests and development ledgers are not shipped.

**Latest verified head:** `a846a0833f486654fcfd51016804decd05fa1d34`. Both push run [53169251403](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/53169251403) and PR run [53169256988](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/53169256988) passed on Python 3.11, 3.12 and 3.13: 317 tests, 65 subtests, one FFmpeg-dependent test skipped because FFmpeg was unavailable in CI. The builder independently executed `--help` for all 23 scripts from isolated temporary files. Artifact 18414011430 was independently inspected: 31 entries, 30/30 manifest hashes match, ZIP CRC passes, no symlinks or oversized scripts. Inner ZIP size is 136,296 bytes; SHA-256 `3551599f0c75caf6c9e48343dd4e6bff6c54dddd6bbf4f3a3e47e26b09fe4767`. `media_pipeline.py` is 19,824 bytes against a 19,850-byte internal budget, leaving 26 bytes; `subtitle_delivery.py` is 19,838 bytes, leaving 162 bytes below the 20,000-byte ceiling; `subtitle_batch.py` is 19,737 bytes.

Project-data caps for glossary, character and preference stores, and JSON edit patches now have explicit CLI overrides; use `--max-... 0` only when a legitimate large workload requires it and the selected Agent has sufficient resources. Parser and algorithmic-complexity safeguards remain intentionally bounded.

This is not release approval. PR #11 remains draft and unmerged; the candidate has not been submitted to Agensi or delivered to the user. Agensi currently reports version 0.2.0 as live and security-approved, with no pending update. The 0.2.1 candidate remains unsubmitted and is not live. The capability ledger currently records 51 partial, 3 planned (C03 diarization, A04 audio emotion/delivery cues, and A12 speech/music/effect separation), and 0 complete. No live connected-Agent run, Agensi security scan, zero-cost raw-audio inference test, anime-domain quality benchmark, or target-player rendering validation has been completed. Paid-provider execution is expressly outside the product scope. Do not package for the user or submit a new listing version until those gates are resolved or explicitly accepted as limitations.


## 0.2.1 zero-cost product boundary — 2027-01-01

The release candidate removes the earlier optional hosted-provider orchestration from the buyer-facing Skill. It permits only already-included native Agent capabilities with no additional per-use charge, local dependencies/model weights already present, and user-supplied transcripts/subtitles. No tool quote/run/poll workflow, paid API, subscription, hosted ASR, or third-party media upload is permitted. This overrides any older research or design note in this context file.


## 0.2.1 optional local event and frame review

The buyer package includes two optional offline tools: generic YAMNet-compatible audio-event scoring and generic YOLOX-s frame presence review. Both require exact user-selected local model assets and preinstalled dependencies; there are no downloads. Their output is candidate evidence only. They do not implement diarization, named-character recognition, speech/music separation or lip-sync measurement.

## 0.2.1 additional optional local models

The package includes generic TFLite audio-event scoring and YOLOX-s character-presence/cue-frame review. These are opt-in, local only, use pre-existing models and dependencies, and require model provenance/licence checks. Outputs are candidates, not diarization, named identity, separation or sync accuracy.

## Current 25-script package status — 2027-01-01

The current working branch is `release/subtitlecraft-0.2.1-zero-cost-final`. It contains 26 standalone scripts and six Skills. Latest CI run 53176394769 passed on Python 3.11, 3.12 and 3.13 and the FFmpeg-enabled security job; the resulting ZIP passed the builder's script-size, manifest and CRC checks. A fresh run is still required after any further source/doc changes. The product remains unsubmitted pending controlled zero-cost connected-Agent execution, anime-domain evaluation and Agensi security review.

## 0.2.1 offline diarization foundation

The buyer workflow now includes `media_diarize.py`, an optional offline runner for a user-selected local pyannote pipeline. It does not bundle or download model assets, install packages, use a token or send media to a hosted service. It preserves overlapping turns and uses recording-local IDs. This raises C03 to partial implementation only; anime/dub accuracy and real connected-Agent execution remain unverified. The release ledger currently records 53 partial, 1 planned and 0 complete requirements after adding a partial local Demucs music-stem utility.


## 0.2.1 music stem foundation

The buyer package now includes `media_source_separate.py`, an optional music-stem utility for a pre-existing local Demucs model repository. It passes the local `--repo` explicitly, converts input through FFmpeg with file/demuxer allowlists, downloads nothing and performs no installation. The utility yields music stems only; it does not separate anime dialogue from background music or sound effects. A12 is partial, and real output quality/domain validation remains pending.


## 0.2.1 local audio-emotion foundation

The buyer package now includes `media_emotion_detect.py`, an opt-in window-scoring workflow for an existing local Transformers audio-classification model. It uses `local_files_only=True`, offline flags and a temporary empty cache, with no token, download or installation. It returns generic uncalibrated emotion candidates, not reliable emotion facts or complete acting-delivery detection. A04 moves to partial local implementation; evaluation on labelled anime/dub audio remains pending.


## 0.2.1 local emotion candidate foundation

The buyer package now includes `media_emotion_detect.py`, an opt-in classifier for a pre-existing local Transformers audio model. It loads with `local_files_only=True`, offline flags and a temporary empty cache, and emits uncalibrated generic emotion labels by window. This raises A04 to partial local implementation only; validated emotion inference and acting-delivery detection on labelled anime/dub data remain pending.
