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
Select the best compatible route among native agent media models, optional local ASR such as Faster-Whisper, and connected external providers. Discover actual runtime capabilities instead of assuming one host or model. Local processing is a privacy option, not a universal requirement. Any installation, model download, external media transfer, or paid provider call requires clear disclosure and the relevant user consent. Quote paid tools before execution and respect the buyer's configured approval mode.

### 4. Segment reconciliation and subtitle generation
Normalize timestamped segments and word alignments, validate finite/non-negative ranges and non-empty text, segment cues at sentence/pause boundaries within configurable readability limits, reconcile overlapping chunk outputs, and report fallback/failed chunks. Generate SRT/WebVTT without silently replacing existing files.

### 5. Localization and QA
Use the agent's available model to translate when requested. Preserve cue IDs, timecodes, protected markup, glossary terms, character names, and style requirements. Run structural, timing, readability, glossary, and localization-integrity checks. Flag uncertainty for human review; deterministic checks do not prove semantic accuracy.

### 6. Deterministic support scripts
Existing standalone scripts provide SRT/WebVTT parsing and conversion, time operations, translation batch integrity, glossary checks, and QA. They are supporting components in the main workflow, not a substitute for video ingestion and speech recognition.


### 7. Expanded standalone workflow utilities (v0.2.1)

Twenty-six standalone scripts are included in the package. The additional local workflow layer provides:

- `subtitle_batch.py`: sequential selected-input batch jobs, SHA-256 manifest, per-file checkpoint and explicit resume after reselecting the same inputs in order.
- `subtitle_reprocess.py`: selected time-range re-transcription with timestamps restored to the original source timeline; output remains separate for review.
- `media_enhance.py`: opt-in FFmpeg `afftdn` FFT denoising to a new WAV copy; not neural enhancement or speech/music separation.
- `subtitle_edit.py`: human cue editing through a source-hash-locked JSON patch; writes a new subtitle file and is not a GUI editor.
- `subtitle_project.py`: revisioned evidence-backed project facts/relationships. New facts are candidates until explicit human approval; this is portable file state, not implicit Agent memory.
- `subtitle_job_report.py`: combines explicitly selected JSON stage reports and output hashes; missing/unrun stages are not success.
- `subtitle_delivery.py`: basic ASS export, dubbing worksheet CSV, selected subtitle-track mux, hard-burn and short preview. Rendering depends on FFmpeg build, codecs, fonts and player.
- `transcript_to_subtitle.py`: strict conversion from canonical `subtitlecraft.transcript.v1` into SRT/WebVTT. It validates actual segment/word times and never estimates missing timestamps or accepts provider-specific raw formats without explicit mapping.
- `media_separate.py`: optional local Demucs music-stem separation using a buyer-selected local model repository only. No remote model fallback/download; its vocals stem is not reliable anime-dialogue isolation.
- `subtitle_speaker_map.py`: per-recording, evidence-backed mapping from diarization speaker IDs to approved character records. Mappings are candidates until a human approves them; no voice/visual identity inference is performed.
- `media_event_detect.py`: optional local YAMNet-compatible TFLite scoring of generic audio-event classes with explicit model and class-map files; uncalibrated candidate labels only.
- `media_visual_review.py`: optional local YOLOX-s ONNX generic character-presence boxes at sampled frames or cue midpoints; no named identity or speaker inference.
- `subtitle_visibility_map.py`: per-cue human-reviewed visible/offscreen observations tied to the same recording/series speaker map and approved A24 database; no inference from missing detections.
- `subtitle_coverage_audit.py`: temporal coverage check from an independent timed transcript to target subtitles; it flags potential time gaps but does not prove omitted dialogue.

These tools are optional workflow components. Their presence in the ZIP does not prove that the connected agent can execute local scripts, access media or deliver outputs. They do not implement or validate the remaining semantic/audio-visual ML capabilities.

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
The owner has additionally approved 38 capabilities documented in `PRODUCT_REQUIREMENTS.md`; bilingual subtitle output and SDH subtitle output are excluded. The Skill must orchestrate these using only existing models, tools, and services actually available and permitted in Agensi; this project does not build or train an AI model. The additions cover story/character continuity and dialogue nuance; audio preflight, noise reduction, music/effect and visual/frame analysis; ASS and dubbing-script outputs, cue segmentation/collision handling, Persian RTL and styling; project glossary/character records, supported memory, version comparison, targeted reprocessing, recovery and batch workflows; and confidence/omission review, preview/editing, hard-subtitle rendering, and embedded tracks. Each capability is independently gated by runtime support, quality tests, buyer-directed privacy/cost consent, and truthful reporting. Unsupported stages must be reported as unavailable rather than simulated.


## Agensi runtime capability gate — public documentation findings
The product capability status ledger and acceptance gates are maintained in `CAPABILITY_STATUS.md`; Agensi runtime evidence and source links are maintained in `AGENSI_CAPABILITY_MATRIX.md`. Current official documentation establishes that Skill scripts run unchanged from temporary files in the buyer's agent session, are removed afterward, and cannot rely on bundled dependencies or persistent package directories. Agensi package delivery is text-focused and each script should remain below 20 KB. This is compatible with independent support scripts but does not prove shell, Python, FFmpeg, file-path, frame, or output-attachment support in every connected agent.

**Adaptive runtime architecture:** use the buyer's connected agent and available capabilities rather than imposing the creator's device, OS, model, language, or budget. Consider native agent media models, optional local processing, and explicitly approved connected providers. Agensi tools are optional paid routes; disclose destination, data handling, and exact quoted price, and respect ask-first/automatic approval settings. If media transcription is unavailable, continue with an existing transcript or subtitle for localization and QA. No model or capability is assumed to be universally available.

A public Agensi marketplace Skill, Video Transcriber, documents a local FFmpeg + Whisper workflow, which is useful evidence that a local path exists for at least one command-capable setup. It is not proof of compatibility for our target agent and its code must not be copied. A real-agent probe remains mandatory before implementation claims.


## Runtime diagnostic gate
Before selecting an audio-transcription implementation, use the supporting Anime-Subtitle Runtime Capability Probe Skill. Its standalone script checks the local OS/Python, child-process availability, temporary-file write access, FFmpeg/FFprobe discovery and selected package metadata. An explicitly selected media path can be inspected with FFprobe for container and stream metadata using only the local file protocol. It does not install or download dependencies, inspect model caches, upload media, or prove transcription/output-delivery support. The probe must be run in the actual connected agent; CI tests of the script are not a substitute.


### Audio/visual evidence limitations

The TFLite event scorer requires a locally selected compatible model plus class CSV, and the ONNX frame reviewer requires an explicitly selected YOLOX-s model. Neither model is bundled, installed or downloaded. Their outputs are candidate evidence, not calibrated anime-specific understanding. The visibility and coverage tools preserve human review/independent-reference requirements and must not upgrade a candidate into an inferred identity or proven omission.


### Audio/visual review boundaries

The TFLite event scorer and ONNX frame reviewer require user-selected local model assets and already-installed runtimes. They do not install dependencies, download weights, upload media, provide anime-trained understanding, infer named identity or perform lip-sync scoring. Human visibility decisions require explicit cue/frame evidence tied to the same approved speaker map. Coverage analysis requires an independently produced transcript and remains a time-based warning only.
