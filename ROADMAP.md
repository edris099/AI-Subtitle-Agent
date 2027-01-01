# Roadmap — Anime-Subtitle for Agensi

Status labels: **Planned** · **In progress** · **Implemented locally** · **Verified in CI / Agensi**

## Phase 0 — Correct product direction and feasibility
- [x] Keep the Windows desktop repository separate and unchanged.
- [x] Identify the original product's actual workflow and engine capabilities from its README and architecture.
- [x] Correct this repository's mission: build the Agensi-native version of Anime-Subtitle, not a generic subtitle utility pack.
- [ ] Verify Agensi runtime capabilities with a real connected agent: media attachments, file access, script execution, subprocesses, installed packages, output-file delivery, time/memory/file limits. This probe is intentionally deferred until the local product scope is implemented and reviewed.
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
- [x] Implement a zero-paid-cost local Faster-Whisper adapter requiring existing CTranslate2 model files, automatic device/compute selection, explicit CPU/CUDA/MPS overrides (MPS experimental), library-managed CPU threads, and offline-only loading.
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
- [ ] Evaluate speaker diarization separately from speech recognition; preserve uncertainty labels.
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
- [x] Add sequential explicit-input batch orchestration with file-level SHA-256 checkpoints and same-input/order/options resume; live-Agent execution and output delivery remain release gates.
- [ ] Add cautious character-to-voice association only when contextual evidence supports it.
- [x] Implement local FFmpeg scene-change candidate sampling and Tesseract OCR with uniform full-window frame distribution, configurable frame caps, accurate coverage reporting, installed-language checks and no auto-download.
- [x] Add signal-level audio preflight for mean/peak volume and silence regions; do not claim music/speech/effect classification from these statistics.
- [ ] Verify the media-analysis script, frame access, OCR languages, and generated-report delivery in a real Agensi agent.
- [ ] Add semantic visual-text classification and visual synchronization only when the agent can inspect retained sampled frames.
- [ ] Implement speaker diarization, music/effect classification and speech/music separation only through existing, demonstrably available local models/tools.
- [ ] Add story-context-aware localization without inventing unavailable plot facts.
- [ ] Preserve series-level names, terminology, character, and style continuity across episodes using explicit project state.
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
A phase is not complete because files or Skill instructions exist. It is complete only when acceptance criteria are implemented, tested, reviewed, and documented. “Implemented locally” is not “verified in Agensi.” The release's defining acceptance test is: a user gives the Agensi agent an anime/video file and receives a timestamped subtitle file plus an honest QA report, with all prerequisites, consent, and limitations handled correctly.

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
- [x] Add partial local ASS export, timed dubbing worksheet, subtitle-track mux, burn-in and preview; target-player and broad codec/font compatibility validation remain open.
- [x] A23 partial local foundation — maintain a portable series glossary with stable IDs, canonical terms, aliases, accepted target aliases, notes, category, and candidate/approved/rejected review state; only approved terms enter glossary QA, and all edits write new versions.
- [ ] Verify multi-episode glossary continuity in a real agent workflow and add optional safe import/export/merge with conflict review.
- [x] A24 partial local foundation — maintain portable, human-reviewed character records with stable IDs, per-language canonical names/aliases, kind, description, notes and candidate/approved/rejected states; exact resolution uses approved records only and candidate matches require review.
- [ ] Verify explicit character-database reuse across multiple episodes in a real agent workflow; do not infer visible-character identity or voice association from these records.
- [x] Add explicit file-based A25 project-context records with evidence and human review; automatic Agent persistence remains unsupported.
- [x] Implement local selected-range reprocessing with source-timeline timestamp restoration and separate range output.
- [x] Implement sequential multi-file batch processing with file-level checkpoint/resume and changed-input rejection.
- [x] Implement optional FFmpeg afftdn noise cleanup to a new WAV copy; AI speech/music separation remains pending.
- [x] Implement source-hash-locked subtitle review/apply with configurable input and cue caps.
- [ ] Validate process-kill recovery, target-range accuracy, batch stress behavior, connected-Agent execution and output delivery.
- [x] Implement local intelligent cue segmentation using genuine word timestamps; segment-time fallback is truthful but may exceed word-level duration/layout limits and is explicitly reported (A19).
- [x] Add partial local A31 transcript-output comparison and A32 uncalibrated per-cue word-probability reporting; add partial A35–A38 delivery/edit/render/mux tooling.
- [ ] Validate all partial components against representative anime/reference media, and implement omission detection, visual sync, interactive editor and true multi-engine ASR execution.
- [ ] Ensure every stage uses existing permitted Agensi capabilities; do not build/train a model, introduce paid services, or claim unsupported functionality.


## Phase 0A — Agensi runtime evidence and live probe
- [x] Review current public documentation for Skill loading, script execution, package rules, media tools, file limits, and tool billing.
- [x] Record findings and source URLs in AGENSI_CAPABILITY_MATRIX.md.
- [x] Confirm the published local Video Transcriber Skill is evidence of a local FFmpeg/Whisper workflow in at least one command-capable setup, not a universal runtime guarantee.
- [x] Establish the baseline architecture: local-first, zero paid Agensi tools, no hidden media transfer, and no new model training.
- [x] Add an offline runtime-probe Skill and standalone diagnostic script, with tests and package inclusion.
- [ ] Execute the runtime-probe Skill in the actual Agensi-connected agent; record its output and test blockers.
- [ ] Verify file access, Python, subprocess permissions, FFmpeg/FFprobe, ASR prerequisites, output delivery, and runtime limits using a small user-approved sample.
- [x] Implement a local-first pipeline with explicit runtime/model gates and no install/download behavior.
- [ ] Do not claim Agensi compatibility or run the pipeline there until the live probe determines which capabilities actually work.

## Phase 7A — Delivery and project continuity extension (draft PR #6)
- [x] Add ASS export, dubbing worksheet, explicit cue patching, mux, burn-in and bounded preview in a standalone delivery script.
- [x] Add evidence-linked, human-reviewed, versioned project context with update/remove operations.
- [x] Query CTranslate2-supported CPU/CUDA/MPS backend capabilities without model loading.
- [x] Add a unified report aggregator for selected stage reports, input/output hashes, limitations and honest overall status.
- [x] Integrate new scripts in the builder, package manifest, tests and primary Skill.
- [x] Full CI run 648 passed after the parser, path-redaction, project-lifecycle and unified-report changes (243 tests plus 65 subtests per Python version).
- [ ] Run the real connected-Agent runtime probe, model load/inference, and output-file delivery test.
- [ ] Benchmark Japanese/English/Persian/multilingual anime audio; verify OCR, RTL, player styling, speaker/sound events and visual synchronization using trusted references.
- [ ] Resolve all remaining capability acceptance gates before calling the product complete or updating the live Agensi Skill.


## 0.2.1 candidate integrated work

The 15-script PR #6 foundation is preserved and extended by four standalone scripts. Local implementation coverage now includes sequential batch/resume, selected-range re-transcription, optional FFmpeg FFT denoising, and hash-locked human cue editing. The package builder/test suite now targets 20 scripts. This does not close the final release gate: one real compatible Agensi-connected Agent must pass the runtime probe, a short user-approved ASR inference, actual subtitle/report delivery and resource/privacy checks. Trusted Japanese/English/Persian anime evaluation and RTL/player rendering also remain required.


## Phase 8 — Integrated zero-cost SubtitleCraft 0.2.1 candidate

- [x] Add normalized timestamped-transcript conversion to SRT/WebVTT without inventing timing.
- [x] Integrate duplicate-JSON-key rejection, path privacy in reports, rollback of partial outputs, and cue/speaker validation.
- [x] Expose explicit local resource-cap overrides while preserving path, schema and source-protection checks.
- [ ] Run fresh CI on the final integrated branch across Python 3.11, 3.12 and 3.13.
- [ ] Verify the exact Agensi Skill update with a controlled, zero-cost connected-Agent run; keep 0.1.1 live until approval.
