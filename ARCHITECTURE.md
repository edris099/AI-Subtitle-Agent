# Architecture — Anime-Subtitle for Agensi

## Product architecture and primary outcome
The product is one coherent agent-led workflow: user supplies anime/video media; the agent inspects available capabilities; audio is extracted and chunked safely; speech is transcribed into timestamped segments; chunk boundaries are reconciled; SRT/WebVTT is generated; optional localization is applied; QA runs; the agent returns subtitle files and a processing report.

The original Windows GUI is not copied. The Agensi implementation must adapt to the platform's actual file, script, package, subprocess, runtime, and output-delivery constraints. No capability is assumed until verified with a compatible connected agent.

## Critical feasibility gate
Before implementing or claiming media transcription, verify in the actual Agensi agent environment:
- whether video/audio attachments are accessible to the agent and scripts;
- whether scripts receive usable file paths and can read/write permitted locations;
- whether subprocess execution is allowed and FFmpeg/FFprobe are installed or can be explicitly installed;
- whether Faster-Whisper/PyAV can be imported and run within runtime, memory, CPU, and time limits;
- whether model weights can be supplied/downloaded with consent and within size limits;
- whether generated SRT/VTT files can be returned to the user.

If any prerequisite is unavailable, the agent must explain the exact limitation and use a clearly disclosed fallback. It must not pretend to have processed a video or silently upload media to a service.

## Expanded multimodal intelligence requirements

The full approved scope is specified in `PRODUCT_REQUIREMENTS.md`. The single feature-by-feature status and acceptance ledger is `CAPABILITY_STATUS.md`. The target pipeline may include: automatic language and code-switch detection; speech recognition and speaker diarization; cautious voice-to-character association; separate music/sound-event detection; video-frame sampling and OCR; context-aware translation; project glossary and episode continuity; audio/video synchronization; iterative correction; uncertainty triage; style/readability controls; batch orchestration; and a complete processing report.

These are distinct capabilities, not features that can be assumed to come from one speech-recognition model. In particular, OCR and visual synchronization require frame access, sound-event captions require audio-event analysis, speaker diarization does not itself identify fictional characters, and cross-episode consistency requires explicit project-scoped context. Each stage must be independently capability-gated, consent-aware, resource-bounded, tested, and truthfully reported. If a stage is unsupported in Agensi or cannot meet the zero-paid-cost requirement, mark it unavailable and return the best honest partial result rather than fabricating output.

## Primary Skill entry point

`skills/anime-subtitle/SKILL.md` is the user-facing orchestrator. It coordinates media input, capability preflight, selection of a verified local/native route, timestamped transcription, subtitle generation, optional localization, QA and delivery reporting. It explicitly stops when the current runtime or package cannot provide a real transcription path. Supporting Skills and scripts remain subordinate components and are not presented as the product by themselves.

## Implemented local media pipeline

The repository contains `scripts/media_pipeline.py`: FFprobe inspection, FFmpeg extraction of bounded mono/16 kHz audio chunks, and Faster-Whisper transcription using an already-installed CTranslate2 model with `device=auto` and `compute_type=auto` by default, explicit CPU/CUDA/MPS overrides (MPS experimental), CTranslate2-managed CPU threading when `--cpu-threads 0`, and offline-only loading. The runtime reports engine-exposed device/compute details where available; an automatic request is not proof an accelerator was selected. It requests real word-level timestamps and creates cues from them where available; sentence endings and pauses form boundaries, configurable duration/CPL/line limits constrain each cue, optional CPS enables locale-specific reading-speed checks; these controls have no arbitrary universal upper ceilings, and unavailable/invalid alignment falls back to genuine segment timestamps. Fallback cues may exceed word-level duration/layout limits; the JSON report records word-timed segments and fallback counts. A32 also reports per-cue mean/min from native Faster-Whisper word probabilities only when all cue words have valid values; missing/fallback scores remain unavailable and `calibrated` is false. These indicators are not correctness probabilities. Unit tests mock media tools and the model; real inference, score calibration and Agensi execution remain unverified.

## Implemented local audio/visual analysis

The repository contains `scripts/media_analysis.py`, which performs FFprobe stream inspection, FFmpeg signal-level audio assessment (mean/peak volume and silence spans), FFmpeg scene-change candidate extraction, and optional Tesseract OCR over uniformly distributed samples from the selected analysis window (30 default, configurable to any positive count; explicit zero duration cap means no time truncation). The transcription pipeline separately uses configurable 6-hour and 1,000-chunk safeguards, each independently disabled with an explicit zero setting and recorded in its report. OCR language data must already be installed; available languages are checked before frame extraction. Temporary frames are removed by default, with explicit `--keep-frames` for timestamped visual review where the connected agent can inspect images. The module is locally unit-tested and has passed a real FFmpeg/Tesseract smoke test. It does not classify speech versus music/effects, perform diarization, recognize characters, or understand scene semantics; Agensi runtime execution remains unverified.

## Target workflow layers
### 1. Agent orchestration
The primary Anime-Subtitle Skill interprets ordinary-language requests, checks media and runtime capabilities, obtains consent for optional downloads/external processing, selects the feasible path, manages the workflow, and reports progress, uncertainty, warnings, failures, and output files.

### 2. Media ingestion and audio preparation
Use only verified media tools. Inspect duration/streams, extract audio, and split long audio into bounded overlapping chunks. Use safe argument arrays, timeouts/cancellation where available, isolated temporary paths, and no-overwrite output behavior. Preserve source media.

### 3. Speech-to-text engine
Prefer a zero-paid-cost local/offline engine such as Faster-Whisper only if the actual Agensi runtime supports it. Probe prerequisites before use; never auto-install packages or download model weights without explicit consent. Any optional online engine must disclose provider, privacy, and potential billing implications and require consent before media transfer.

### 4. Segment reconciliation and subtitle generation
Normalize timestamped segments and word alignments, validate finite/non-negative ranges and non-empty text, segment cues at sentence/pause boundaries within configurable readability limits, reconcile overlapping chunk outputs, and report fallback/failed chunks. Generate SRT/WebVTT without silently replacing existing files.

### 5. Localization and QA
Use the agent's available model to translate when requested. Preserve cue IDs, timecodes, protected markup, glossary terms, character names, and style requirements. Run structural, timing, readability, glossary, and localization-integrity checks. Flag uncertainty for human review; deterministic checks do not prove semantic accuracy.

### 6. Deterministic support scripts
Existing standalone scripts provide SRT/WebVTT parsing and conversion, time operations, translation batch integrity, glossary checks, and QA. They are supporting components in the main workflow, not a substitute for video ingestion and speech recognition.

## Explicit user-managed preferences (A30)

`scripts/subtitle_preferences.py` stores a schema-versioned JSON file with a monotonic revision, subtitle/localization defaults and per-project overrides. It is read only when the user explicitly selects the file for a task; the agent must not search for or create a profile automatically. Direct instructions in the current request take precedence. `target_language`/`target_locale` are only relevant when localization is requested; tone and non-speech policy are translation guidance; CPL/line/CPS values go only to compatible QA tools; WebVTT style profiles are applied only by the supported style utility. The profile does not provide automatic project memory, semantic enforcement, or Agensi persistence. Mutations require an explicit request and write a new file without overwriting the selected one.

## ASR output comparison (A31, local only)

`scripts/subtitle_engine_compare.py` compares two existing SRT/WebVTT files from engines that were independently run by a permitted environment. It uses temporal-overlap connected components to group potentially corresponding cues and reports literal text agreement/disagreement, unmatched cues, segmentation differences, timing-span deltas, transcript SHA-256 fingerprints and optional user-supplied engine/performance metadata. It does not download, install, run, or verify an ASR engine; it does not measure WER/CER, prove omissions, benchmark itself, rank engines, or select a winner. Alignment is a heuristic and requires review against audio or trusted ground truth. Real two-engine execution in the target Agensi agent remains an acceptance gate.

## Agensi packaging constraints
Agensi executes packaged scripts as temporary standalone files. Each script must work without importing sibling files from the ZIP. Keep scripts below the documented recommended size, avoid bundled binaries/model weights/dependency folders, and validate the final ZIP. The agent must not assume a persistent extracted package directory.

## Original project parity
The original Anime-Subtitle documents FFmpeg/FFprobe extraction, overlapping audio chunks, offline Faster-Whisper, optional Cloudflare Workers AI Whisper, overlap reconciliation, diagnostics, and SRT/WebVTT export. This architecture preserves that video-to-subtitle outcome while adapting it to Agensi. The Windows GUI is not part of the Skill.

## Source and repository separation
The original repository remains unchanged. Its current repository has no detected license file; do not copy source code until reuse rights are confirmed. Use its documented behavior and architecture as requirements, and record provenance for any independently written implementation.

## Release acceptance test
A compatible Agensi agent must accept a user-provided anime/video file and return a timestamped SRT or WebVTT plus a truthful QA report. Every prerequisite, permission, failure, uncertainty, and external transfer must be handled transparently. Until this complete test passes, end-to-end transcription remains unverified.

## Additional approved capability groups
The owner has additionally approved 38 capabilities documented in `PRODUCT_REQUIREMENTS.md`; bilingual subtitle output and SDH subtitle output are excluded. The Skill must orchestrate these using only existing models, tools, and services actually available and permitted in Agensi; this project does not build or train an AI model. The additions cover story/character continuity and dialogue nuance; audio preflight, noise reduction, music/effect and visual/frame analysis; ASS and dubbing-script outputs, cue segmentation/collision handling, Persian RTL and styling; project glossary/character records, supported memory, version comparison, targeted reprocessing, recovery and batch workflows; and confidence/omission review, preview/editing, hard-subtitle rendering, and embedded tracks. Each capability is independently gated by runtime support, quality tests, privacy, consent, zero-paid-cost constraints, and truthful reporting. Unsupported stages must be reported as unavailable rather than simulated.


## Agensi runtime capability gate — public documentation findings
The product capability status ledger and acceptance gates are maintained in `CAPABILITY_STATUS.md`; Agensi runtime evidence and source links are maintained in `AGENSI_CAPABILITY_MATRIX.md`. Current official documentation establishes that Skill scripts run unchanged from temporary files in the buyer's agent session, are removed afterward, and cannot rely on bundled dependencies or persistent package directories. Agensi package delivery is text-focused and each script should remain below 20 KB. This is compatible with independent support scripts but does not prove shell, Python, FFmpeg, file-path, frame, or output-attachment support in every connected agent.

**Zero-cost baseline:** local processing only, in a command-capable agent after a live preflight probe. Agensi's hosted tools are paid per use and must not be required or invoked by this project's baseline. Media must not be uploaded to hosted providers. The connected agent's existing model performs orchestration and language reasoning; this project does not build/train an AI model.

A public Agensi marketplace Skill, Video Transcriber, documents a local FFmpeg + Whisper workflow, which is useful evidence that a local path exists for at least one command-capable setup. It is not proof of compatibility for our target agent and its code must not be copied. A real-agent probe remains mandatory before implementation claims.


## Runtime diagnostic gate
Before selecting an audio-transcription implementation, use the supporting Anime-Subtitle Runtime Capability Probe Skill. Its standalone script checks the local OS/Python, child-process availability, temporary-file write access, FFmpeg/FFprobe discovery and selected package metadata. An explicitly selected media path can be inspected with FFprobe for container and stream metadata using only the local file protocol. It does not install or download dependencies, inspect model caches, upload media, or prove transcription/output-delivery support. The probe must be run in the actual connected agent; CI tests of the script are not a substitute.


## Additional local workflow components (0.2.0 candidate)

- \`media_enhance.py\`: optional FFmpeg \`afftdn\` filter for a separate cleaned WAV; not AI speech/music separation.
- \`subtitle_edit.py\`: review JSON and source-SHA-256-locked edits; cue IDs and order are immutable.
- \`subtitle_context.py\`: explicit series facts/relationships with candidate/approved/rejected states and evidence metadata; only approved entries resolve.
- \`subtitle_reprocess.py\`: extracts a selected media time range, invokes the local pipeline, and restores original timeline offsets to a new range subtitle.
- \`subtitle_project.py\`: sequential multi-input coordinator with private path/hash manifest, per-file checkpoint and explicit re-selection on resume.
- \`subtitle_delivery.py\`: basic ASS export, dubbing preparation JSON, FFmpeg MKV mux and H.264/AAC hard-burn output.

These remain independent scripts because Agensi runs package scripts from temporary paths. Operations preserve source files and use new output names. Batch is sequential; interrupted media must restart. Range reprocessing is delivered separately, not silently merged. Dubbing JSON is a worksheet, not generated speech.
