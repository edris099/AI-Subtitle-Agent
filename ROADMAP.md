# Roadmap — Anime-Subtitle for Agensi

Status labels: **Planned** · **In progress** · **Implemented locally** · **Verified in CI / Agensi**

## Phase 0 — Correct product direction and feasibility
- [x] Keep the Windows desktop repository separate and unchanged.
- [x] Identify the original product's actual workflow and engine capabilities from its README and architecture.
- [x] Correct this repository's mission: build the Agensi-native version of Anime-Subtitle, not a generic subtitle utility pack.
- [ ] Verify at least one real connected agent's native media route, local execution route, provider availability, file access, output delivery, and time/memory/file limits. The local runtime probe is optional and must not block routes that do not need Python/FFmpeg.
- [x] Record the public-documentation capability matrix; keep live-agent execution and runtime-specific architecture selection pending.
- [ ] Confirm source-code licensing before copying any original implementation. Until then, use documented behavior as requirements and implement independently.

## Phase 1 — Approved expanded product requirements
- [x] Record owner approval for all 16 core capabilities in `PRODUCT_REQUIREMENTS.md`.
- [x] Map all 16 core and 38 supplementary capabilities to current local evidence, status, limitations and a next acceptance gate in `CAPABILITY_STATUS.md`.
- [x] Separate audio, visual, linguistic, continuity, and reporting stages; do not assume one model supplies all capabilities.
- [x] Define uncertainty handling and prohibit unsupported identity/plot inference in the primary Skill and capability ledger.

## Phase 2 — Preserve and harden reusable subtitle foundations
- [x] Implement standalone SRT/WebVTT parsing and writing.
- [x] Preserve supported WebVTT headers, cue identifiers/settings, and NOTE/STYLE/REGION blocks.
- [x] Validate timestamps, malformed cues, empty cue text, and basic sequence integrity.
- [x] Detect cue order, overlaps, duplicate IDs, and adjacent repeated text.
- [x] Add optional line-count, CPL, and CPS checks without universal language defaults.
- [x] Implement deterministic time offset and scaling operations.
- [x] Implement SRT/WebVTT conversion with metadata-loss warnings.
- [x] Add JSON audit reports and safe output path behavior.
- [x] Design stable cue-ID translation batches, source fingerprints, stale-response rejection, protected-token checks, and timing preservation.
- [x] Add glossary and timing-integrity audits.
- [ ] Expand regression fixtures for malformed, mixed-encoding, large, and adversarial inputs.
- [ ] Add language/locale style profiles and batch stress tests.
- [x] Keep these modules as supporting stages in the full video-to-subtitle workflow, orchestrated by the primary Skill.

## Phase 3 — End-to-end video/audio ingestion for Agensi
- [ ] Define the Agensi media input/output contract and supported formats/size limits.
- [x] Implement the local media engine for safe FFprobe inspection, exact local-file handling, and FFmpeg audio extraction.
- [x] Probe FFmpeg/FFprobe availability without installing or downloading anything.
- [x] Add bounded audio chunking with overlap, FFmpeg/subprocess timeouts, temporary-chunk cleanup, and partial-failure reports. Faster-Whisper model inference itself has no internal hard timeout; outer agent/job limits remain necessary.
- [ ] Verify file paths, subprocess permissions, FFmpeg availability, time limits, and output delivery in the actual Agensi agent.
- [x] Preserve originals and never overwrite source files by default across the implemented local tools.
- [ ] Test malformed media, missing codecs/tools, oversized inputs, path edge cases, and interrupted jobs.

## Phase 4 — Local speech-to-text engine (Agensi and real-model verification pending)
- [x] Implement a local Faster-Whisper adapter requiring existing CTranslate2 model files, automatic device/compute selection, optional CPU/CUDA/MPS overrides (MPS experimental), library-managed CPU threads, and offline-only loading.\n- [x] Make local ASR an optional route rather than a mandatory buyer environment; native agent and explicitly approved connected-provider routes are supported by the orchestration design.
- [x] Replace the hardcoded CPU/INT8 default with CTranslate2 `device=auto`/`compute_type=auto`; expose explicit device override and library-managed CPU threading. Real CUDA/MPS/Agensi execution remains unverified.
- [x] Spread OCR frame samples across the selected analysis window and record actual sample coverage; allow a zero duration cap for explicit full-window analysis.
- [x] Expose the 6-hour transcription duration and 1,000-chunk safeguards as independent CLI options; explicit zero disables either cap and the processing report records the selected limits.
- [ ] Establish whether Faster-Whisper/PyAV can run in the actual Agensi script environment; do not infer this from ordinary Python CI.
- [ ] Require explicit consent before installing packages or downloading model weights; do not bundle binaries or model weights.
- [ ] Define a clearly disclosed optional online transcription path only if necessary and permitted; never silently upload media or imply it is free/private.
- [x] Produce SRT/WebVTT cues from engine timestamps, with per-chunk language metadata and a truthful processing report.
- [x] Request genuine word-level timestamps and segment cues using sentence boundaries, pauses, maximum cue duration, CPL/line limits, and optional locale-specific CPS; fall back to segment times when word alignment is unavailable and report fallback counts.
- [x] Add an A32 per-cue report of Faster-Whisper's native word probabilities (mean/min only when every word is valid); missing and segment-fallback scores stay unavailable and are explicitly uncalibrated.
- [ ] Validate A32 score calibration/usefulness against human-labelled multilingual anime audio; these are triage indicators, not correctness percentages.
- [ ] Verify transcription accuracy, timestamp quality, model confidence interpretation, and resource limits using real representative media.
- [ ] Test representative Japanese, English, Persian, and multilingual anime audio; automated tests do not prove semantic accuracy.
- [ ] Benchmark realistic file sizes, duration, memory, timeouts, and chunk-boundary behavior.
- [ ] Add automatic language detection and multilingual/code-switch handling where the chosen engine supports them.
- [ ] Benchmark optional local pyannote and approved provider diarization separately from ASR; measure speaker-turn error, overlap recovery, speaker consistency and uncertainty on licensed, human-labelled anime samples.
- [ ] Evaluate music and sound-event detection as a separate optional pipeline.

## Phase 5 — Subtitle generation and localization workflow
- [x] Reconcile exact-text, high-overlap duplicates from adjacent chunks conservatively; preserve non-matching cues.
- [x] Generate SRT and WebVTT files from actual timestamped model segments.
- [x] Add a localization Skill plus stable cue-ID/fingerprint, protected-markup and timing-preservation workflow. Semantic translation quality remains unverified.
- [x] Add a deterministic A26 command to compare two subtitle versions against the source by cue position, including literal text and timing differences; semantic quality review remains pending.
- [x] Add an A31 local comparator for two existing SRT/WebVTT engine outputs, including temporal-overlap alignment, split/merged segmentation and bounded provenance reporting; real two-engine benchmarking remains pending.
- [x] Add an A30 local JSON preference manager with explicit opt-in, revision history, default/per-project overrides and reset; real Skill/Agensi preference application remains unverified.
- [x] Add approved-only glossary and character-reference integration plus configurable structural readability checks. Linguistic style profiles and semantic localization QA remain pending.
- [ ] Add human-review flags for uncertain speech, names, songs, overlapping speakers, and low-confidence segments.
- [x] Add a unified stage-report utility and sequential selected-file batch processing with file-boundary checkpoints and strict resume validation; live-Agent delivery and interruption tests remain pending.
- [ ] Add cautious character-to-voice association only when contextual evidence supports it.
- [x] Implement local FFmpeg scene-change candidate sampling and Tesseract OCR with uniform full-window frame distribution, configurable frame caps, accurate coverage reporting, installed-language checks and no auto-download.
- [x] Add signal-level audio preflight for mean/peak volume and silence regions; do not claim music/speech/effect classification from these statistics.
- [ ] Verify the media-analysis script, frame access, OCR languages, and generated-report delivery in a real Agensi agent.
- [ ] Add semantic visual-text classification and visual synchronization only when the agent can inspect retained sampled frames.
- [x] Add an opt-in offline pyannote speaker-turn adapter that preserves overlap and uses only a user-selected existing local model; C03/A08 remain partial pending accuracy benchmarks.
- [ ] Validate sound-event classification beyond generic candidate scores and speech/music source separation only if a compatible, licensed, demonstrably available route is found; do not claim isolation from generic event labels.
- [ ] Add story-context-aware localization without inventing unavailable plot facts.
- [x] Add explicit file-based project context with evidence-linked facts, episode summaries, character facts, terms and human-approved relationships; cross-episode reuse and conflict behavior remain to be validated.
- [x] Add a local WebVTT style inspector and three allowlisted presentation profiles; preserve existing custom style blocks and cue settings.
- [ ] Verify font availability, rendering, color contrast, and cue placement in representative subtitle players; global embedded styling remains unavailable in SRT.
- [ ] Add iterative correction with traceable changes and uncertainty-based human-review flags.
- [ ] Expand reports to include engine/model, detected languages, completed/unsupported stages, warnings, confidence limitations, QA findings, and transfer/privacy disclosures.

## Phase 6 — Unified Agensi Skill experience
- [x] Add `skills/anime-subtitle/SKILL.md` as the single user-facing workflow entry point, with explicit capability gates and truthful stop conditions.
- [x] Implement the local FFprobe/FFmpeg/Faster-Whisper video-to-timestamped-subtitle path and connect it to the primary Skill orchestrator; actual model inference, accuracy, and Agensi execution remain release gates.
- [ ] Keep supporting Skills/tools only where they materially improve the main job; avoid presenting a collection of utilities as the finished product.
- [x] Make capability detection, consent, stop conditions, partial/failure reporting and output-delivery limits explicit in the primary Skill; actual agent delivery is unverified.
- [ ] Test the complete workflow with a real compatible Agensi-connected agent from video input to downloadable subtitle output.
- [ ] Validate packaged scripts in the same standalone temporary-file execution mode Agensi uses.

## Phase 7 — Quality, security, and release readiness
- [x] Deterministic ZIP builder validates required files/frontmatter, rejects symlinked sources/outputs, enforces script sizes, verifies each ZIP entry against the SHA-256 manifest, checks ZIP integrity and the platform file-size limit.
- [x] Latest validated package-input commit `75014b2512247276803777abdc86404f496f2299` passed CI run [52163186665](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/52163186665): 199 tests + 62 subtests on Python 3.11, 3.12 and 3.13, plus package validation. The final 84,708-byte Skill ZIP has 6 Skills, 12 scripts, 20 ZIP entries and passing CRC/manifest checks.
- [ ] Run integration, round-trip, cross-platform, adversarial, malformed-media, and large-file tests.
- [x] Review subprocess argument construction, path handling, external URLs, environment-variable use, credential handling, and file-write behavior; the packaged Python scripts have no shell=True, eval/exec, direct network-call or environment-harvesting patterns in the static review.
- [ ] Verify every product claim against implemented and tested behavior.
- [ ] Recheck current Agensi terms, packaging, security rules, creator eligibility, and payout requirements.
- [ ] Submit only after end-to-end agent testing and internal release gates pass.

## Capability status reference
`CAPABILITY_STATUS.md` is the canonical ledger for all core and supplementary approved requirements. It distinguishes a partial local foundation from a complete feature and from real Agensi verification. Update that ledger whenever implementation evidence or a release gate changes.

## Release gate
A phase is not complete because files or Skill instructions exist. It is complete only when acceptance criteria are implemented, tested, reviewed, and documented. “Implemented locally” is not “verified in Agensi.” The release's defining acceptance test is: users on different operating systems, hardware, and connected-agent configurations can be routed to a compatible transcription or subtitle workflow and receive an actual output plus an honest QA report, with privacy, cost, prerequisites, and limitations handled correctly.

## Additional approved scope
- [x] Record owner approval for 38 additional capabilities; bilingual subtitle output and SDH subtitle output are explicitly excluded.
- [x] Convert the 38 additional approvals into explicit statuses, local evidence and next acceptance gates in `CAPABILITY_STATUS.md`.
- [ ] Evaluate character/relationship continuity, figurative-language and vocal-event interpretation, off-screen and overlapping dialogue, and cross-episode project context using existing Agensi models/tools only.
- [x] Implement signal-level audio preflight and scene-change candidates; add bounded sampled-frame OCR. Noise reduction, music/effect separation, visible-character recognition and animated-text tracking remain pending.
- [x] Add Unicode bidirectional direction profiling to subtitle QA for RTL/LTR/mixed/neutral cue content; preserve source characters unchanged.
- [ ] Verify actual Persian/RTL rendering in representative subtitle players; direction metadata is not a rendering test.
- [x] Add partial A22 WebVTT style preservation/configuration: inspect STYLE/REGION metadata, cue settings/IDs and inline markup; apply standard, high-contrast or compact profile without replacing custom style blocks.
- [ ] Verify A22 visual results across target players and available font families; SRT supports preserved inline markup only.
- [x] Add standalone SRT/WebVTT collision detection and conservative repair: trim earlier cue ends only when minimum duration is preserved; report unresolved collisions.
- [ ] Verify collision repair on representative anime subtitles, including intentional simultaneous dialogue and source-audio synchronization.
- [x] Add basic ASS export and a human-completable dubbing CSV worksheet; advanced ASS styling, pronunciation/delivery data and player compatibility remain unverified.
- [x] A23 partial local foundation — maintain a portable series glossary with stable IDs, canonical terms, aliases, accepted target aliases, notes, category, and candidate/approved/rejected review state; only approved terms enter glossary QA, and all edits write new versions.
- [ ] Verify multi-episode glossary continuity in a real agent workflow and add optional safe import/export/merge with conflict review.
- [x] A24 partial local foundation — maintain portable, human-reviewed character records with stable IDs, per-language canonical names/aliases, kind, description, notes and candidate/approved/rejected states; exact resolution uses approved records only and candidate matches require review.
- [ ] Verify explicit character-database reuse across multiple episodes in a real agent workflow; do not infer visible-character identity or voice association from these records.
- [x] Add partial local foundations for A25 project context, A26 translation comparison, A27 targeted reprocessing, A28 file-boundary recovery, A29 sequential batch processing and A30 opt-in preference profiles; real-agent workflows and acceptance tests remain pending.
- [x] Implement local intelligent cue segmentation using genuine word timestamps; segment-time fallback is truthful but may exceed word-level duration/layout limits and is explicitly reported (A19).
- [x] Add partial local foundations for A31 comparison, A32 uncalibrated per-cue indicators, A33 temporal coverage flags against an independent transcript, A34 human-reviewed visible/off-screen evidence, A35 preview, A36 hash-locked editing, A37 hard-burn and A38 mux. Semantic omission certainty, automatic lip-sync and quality/playback validation remain pending.
- [ ] Ensure every stage uses existing permitted Agensi capabilities; do not build/train a model, introduce paid services without buyer disclosure and explicit approval, or claim unsupported functionality.


## Phase 0A — Agensi runtime evidence and live probe
- [x] Review current public documentation for Skill loading, script execution, package rules, media tools, file limits, and tool billing.
- [x] Record findings and source URLs in AGENSI_CAPABILITY_MATRIX.md.
- [x] Confirm the published local Video Transcriber Skill is evidence of a local FFmpeg/Whisper workflow in at least one command-capable setup, not a universal runtime guarantee.
- [x] Establish the initial local-first prototype; this is no longer a universal buyer constraint.
- [x] Generalize the product architecture to adaptive native-agent/local/connected-provider routing, with buyer-directed privacy and cost consent and no creator-device assumptions.
- [x] Add an offline runtime-probe Skill and standalone diagnostic script, with tests and package inclusion.
- [ ] Execute the runtime-probe Skill in the actual Agensi-connected agent; record its output and test blockers.
- [ ] Verify file access, Python, subprocess permissions, FFmpeg/FFprobe, ASR prerequisites, output delivery, and runtime limits using a small user-approved sample.
- [x] Implement a local-first pipeline with explicit runtime/model gates and no install/download behavior.
- [ ] Do not claim Agensi compatibility or run the pipeline there until the live probe determines which capabilities actually work.


## Phase 8 — Integrated local workflow suite (v0.2.1)

- [x] Integrate the tested standalone subtitle-delivery toolkit (ASS export, dubbing CSV, mux, hard-burn and short preview) without replacing the adaptive primary Skill.
- [x] Add hash-locked human cue-edit prepare/apply flow with source preservation and regression coverage.
- [x] Add evidence-backed revisioned project-context JSON with candidate/approved/rejected states and duplicate-key rejection.
- [x] Add unified stage report with explicit not-run/unreported/partial/failed states and hashes of selected artifacts.
- [x] Add sequential selected-file batch workflow with file-boundary checkpoints and exact-selection resume validation.
- [x] Add selected time-range re-transcription with source-timeline offset restoration; keep range output separate for human merge review.
- [x] Add opt-in FFmpeg FFT denoising that writes a new audio copy and is explicitly not marketed as AI separation.
- [x] Add strict `subtitlecraft.transcript.v1` to SRT/WebVTT conversion with duplicate-key, timestamp, cue-ID and word-bound checks.
- [x] Add optional read-only CTranslate2 compute-backend discovery to the local runtime probe.
- [x] Add opt-in local YAMNet-compatible TFLite event scoring with explicit model/class-map paths, contiguous output-index validation, bounded windows and no download/install fallback; A11 remains partial because generic music scores do not isolate background music.
- [x] Add opt-in YOLOX-s generic character-presence and subtitle cue-midpoint visual review with exact 1x3x640x640 input validation; A14/A34 remain partial and do not infer names, speakers or lip-sync.
- [x] Add four optional model adapters plus temporal-coverage and human-reviewed visibility tools to the 27-script packer, standalone `--help` checks and usage/limits/compatibility documentation.
- [x] Extend the FFmpeg-enabled security regression to reject HLS/playlist references in diarization, range reprocessing and burn/preview paths while preserving normal MP4/SRT processing.
- [x] Run the earlier 21-script candidate through CI and independently inspect its archive (historical evidence only; it predates the current multimodal adapters and evidence tools).
- [x] Pass full CI on Python 3.11, 3.12 and 3.13 plus the FFmpeg-enabled security job for exact buyer-package source head `5cd2991db2b407567b49b576fbbbbc12f66eb74c`; run [53206062994](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/53206062994) passed with 382 tests + 65 subtests per Python job (four FFmpeg-dependent skips in each matrix job) and 386 tests + 65 subtests in the FFmpeg-enabled job. Independently inspect the exact 37-entry inner ZIP: CRC and all 36 manifest hashes passed, six Skill versions are 0.2.1, all 27 scripts compile and pass isolated `--help`, no symlinks or forbidden binaries, maximum script 19,844 bytes. Inner ZIP SHA-256: `31d22a163474ac5f21d912759cdc3ba24106ea33c29b7cff31be8e46b33c9d14`; size 168,730 bytes. Includes Demucs model-repository/YAML hard caps, trusted-checkpoint and PyTorch-version warnings, diarization truncation status, and subtitle input pre-read caps. This is not Agensi runtime or anime-quality validation.
- [ ] Complete a controlled connected-Agent capability probe, including script execution, selected-file access, native/optional route availability and actual output attachment delivery.
- [ ] Verify quality on user-permitted anime audio/video with Japanese dialogue and Persian localization/RTL review; do not substitute English audiobook benchmark results.
- [ ] Test audio/video timing and rendered subtitles on representative target players/codecs and resource-constrained runtimes.
- [ ] Confirm remaining 54-capability acceptance gates; do not announce full product completion while any required capability remains planned or unverified.
- [ ] Submit the 0.2.1 Agensi update only after repo CI/package/security review; keep the currently live 0.2.0 version serving buyers until Agensi approves 0.2.1.


## A12 — optional local source-separation foundation

- [x] Add an offline-only Demucs adapter requiring the exact pre-installed package and explicitly selected local `.th`/`.yaml` repository; prohibit download/install/network fallback and keep output separate.
- [x] Add unit coverage for local repository routing, symlinks, no-overwrite, timeout and failure behavior.
- [ ] Evaluate stem leakage, speech preservation and transcription impact on licensed human-labelled anime clips. Generic Demucs stems are not a validated dialogue/music/effect separator.


