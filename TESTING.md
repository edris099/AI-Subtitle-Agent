# Testing and Verification

The canonical requirement-by-requirement implementation state is in `CAPABILITY_STATUS.md`; this document records test coverage and verification evidence, not feature-completion claims.

## Local baseline

The project targets Python 3.11+ and has no third-party runtime dependencies. Tests use pytest.

    python -m compileall -q scripts tests tools
    python -m pip install pytest
    python -m pytest -q
    python tools/build_skill_pack.py --output dist/subtitlecraft-suite.zip

## Current test coverage

- Timestamp parsing and formatting, including short WebVTT timestamps.
- SRT/WebVTT parsing, malformed timing, BOM, multiline cues, cue identifiers/settings, WebVTT notes, and reserved/prefix cue IDs (`NOTE`, `STYLE`, `REGION`, `NOTEBOOK`, `STYLEGUIDE`, `REGION_NAME`).
- Structural audits for sequence anomalies, ordering, overlaps, empty cues, duplicate text, and optional CPL/CPS/line-count limits.
- Warnings when converting WebVTT features that SRT cannot represent.
- Shift CLI behavior and file safety (no in-place output and no silent overwrite).
- Collision audit and repair: read-only conflict detection, safe prior-cue trimming, minimum-duration protection, explicit forward-shift behavior, chronology preservation, WebVTT metadata retention, unresolved-conflict reporting, output safety, and CLI exit states.
- Style metadata: WebVTT STYLE/REGION/NOTE and cue ID/settings inspection, allowlisted profile application, idempotent managed block replacement, preservation of existing custom CSS and inline markup, SRT global-style limitation, and symlink/no-overwrite output safety.
- Stable translation IDs, contextual batches, source fingerprints, exact cue coverage, duplicate/missing/extra translations, CLI prepare/apply round trips, and reserved-prefix WebVTT cue identifiers.
- A26 translation comparison: positional SRT/WebVTT alignment, literal text differences, missing/extra cues, configurable source-timing tolerance, input-path separation, report output safety, and preview/detail limits.
- A31 ASR output comparison: SRT/WebVTT parsing, temporal-overlap matching, split/merged cues, unmatched-output semantics, tolerance, selected intervals, metadata provenance and validation, CPU/time/memory deltas, pair-check limits, long-report limits, symlink rejection and no-overwrite report output.
- A30 preference profiles: schema/field validation, unique JSON keys, revision increments, default/project precedence, reset scopes, project count/ID limits, CLI lifecycle, path alias/no-overwrite rules, and symlink protection.
- Preservation of timing and WebVTT metadata during translation.
- Rejection of changed protected tags and placeholders.
- Legacy and series-glossary schema validation, target-language mismatch, required-term checks, source/target alias handling, approved-only enforcement, Latin whole-word boundaries and CJK exact-substring matching (without morphological word-boundary detection), cue-count limits, symlink rejection, and exact timecode preservation.
- Series glossary lifecycle: create/validate, add candidate terms, explicit approval/rejection states, stable IDs, ambiguity/alias checks, field limits, serialized-size caps, safe versioned output, no-overwrite behavior, and symlink protection.
- Character database lifecycle: create/validate, multilingual names and aliases, candidate-only insertion, explicit approval/rejection, missing legacy status defaults, record updates that preserve review state, exact Unicode-normalized resolution, candidate review flags, approved-name ambiguity rejection, serialized-size caps, safe versioned output, no-overwrite behavior, and symlink protection.
- Offline Agensi runtime probe: module discovery without package imports, subprocess invocation with shell disabled, timeout handling, temp-directory checks, media path access and one-call ffprobe metadata parsing, privacy/cost flags, and JSON CLI output.
- Media subprocess execution uses disk-backed temporary files for stdout/stderr capture. This bounds in-memory buffering; the combined output-size limit is checked after each child exits, not enforced as a real-time disk quota. Subprocess timeouts are enforced. Faster-Whisper model inference itself still has no internal hard timeout.
- Media analysis: stream metadata, invalid media, safe path and subprocess rules, volume/silence parsing, scene timestamp de-duplication, bounded frame extraction, uniform full-window OCR sampling, effective-interval/coverage reporting, positive caller-selected frame/sample/scene parameters, short-media and unlimited-duration options, OCR grouping, installed-language checks, explicit frame retention, and report privacy flags.
- Subprocess hardening: reject embedded NUL characters before invoking child processes; collapse multiline child-process error detail; recognize WebVTT NOTE/REGION tab separators as metadata.
- Package builder validation of all Skill frontmatter, unique names, required package files, source/output symlink rejection, per-script size limits, ZIP paths/CRC, per-entry SHA-256 verification against the manifest, and atomic output replacement behavior.

A repeatable local integration smoke test generated a 5-second synthetic MP4 with a 440 Hz tone and a visible `HELLO WORLD` label, then ran the packaged media-analysis CLI with FFmpeg, FFprobe and Tesseract. It verified H.264/AAC stream metadata, audio statistics (mean -21.1 dB, peak -17.7 dB), scene-candidate extraction, OCR recognition in all 3 sampled frames, JSON report creation, and no source modification or upload. Temporary frames were cleaned up. This validates only the local media-analysis stage, not speech recognition, synchronization accuracy, or Agensi runtime.

A bounded real-model smoke benchmark used 20 public LibriSpeech test-clean clips (164.5 seconds, 441 reference words) with `Systran/faster-whisper-tiny`, CPU/int8, and word timestamps. Direct inference measured 5.22% corpus WER and 1.88% CER; the exact repository pipeline on the same samples produced 3.85% WER when processed as one chunk. A concatenated 173.985-second reference recording exposed overlapping-chunk duplicate words: 30-second chunks measured 13.61% WER before the fix. After assigning each overlap word/segment to the chunk whose core window contains its midpoint, 30/60/90-second chunk runs measured 6.58%/4.99%/4.76% WER; one-chunk output remained 3.85%. A 349-second repeated reference recording processed with the 300-second default measured 5.44% WER after the fix. These are English audiobook smoke tests, not anime-domain quality evidence, and do not establish Japanese/Persian accuracy or dialogue/noise robustness. The confidence values remain uncalibrated. The segment-level-only fallback path was separately regression-tested; it was less accurate than word timestamps on this sample.


## Latest verified code and documentation CI

The current test commit `ce405e3b7774602547061803f8beac321759420a` passed GitHub Actions run [**52796822472**](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/52796822472) on Python 3.11, 3.12 and 3.13. Every job completed compilation, **205 tests plus 62 subtests per job**, and Agensi package validation successfully.

The CI artifact is **18261050297** (83,808 bytes; wrapper SHA-256 `cc145076ad2ee75457032e6532d847d0e75761c67302d164afd04fe9adcf37b0`; expires 2027-01-06 16:56:35 UTC). Its inner `subtitlecraft-suite.zip` is **84,896 bytes**, SHA-256 `d5c52801c66d1abfbc10dce34034ca202d347ead0291a4364de7b915707d3595`. Independent verification passed: 20 ZIP entries, 19 manifest entries, valid CRCs and no SHA-256 mismatches; 6 Skills are version 0.1.1 and all 12 scripts are below 20,000 bytes. `media_pipeline.py` is **19,809 bytes**, leaving **191 bytes**; the builder enforces at least 150 bytes for this script and 100 bytes for the others.

The ZIP verifies source and packaging only; it is not an Agensi runtime or anime-quality acceptance test.

## 2027-01-01 — 0.2.1 integrated candidate

The new candidate adds regression suites for batch/resume, range reprocessing, optional noise reduction, hash-locked edits, project context, stage-report aggregation, subtitle delivery and normalized transcript conversion. It also expands the builder's expected package to 6 Skills, 20 standalone scripts, 3 shared root documents and a SHA-256 manifest (32 ZIP entries total).

The first branch CI run **failed**, not passed: 277 tests and 65 subtests passed, 1 skipped; 4 failures were identified (three repeated package-source size failures due to the media pipeline being 2 bytes above the internal 19,850-byte budget, plus one changed character-validation error string). These were corrected in the candidate, and the archive test's manifest initialization order was also fixed before the next run. The updated run is pending verification; do not treat this note as a green CI result.

The 0.2.1 package is not yet validated as a distributable artifact. After the next full CI run, inspect each Python version (3.11/3.12/3.13), compile and test results, builder output, archive CRC, manifest hashes, exact file counts, script-size headroom, and independent script --help checks. No Agensi-connected runtime execution, anime-domain ASR accuracy, provider benchmark, Persian/RTL rendering or actual buyer output attachment has been verified in this candidate.

## Not covered yet

- Comparative semantic translation accuracy.
- Per-cue word-probability calibration against human-labelled audio; raw Faster-Whisper word probabilities are explicitly uncalibrated indicators.
- Full Unicode grapheme segmentation and rendered pixel widths.
- Every WebVTT edge case and all nonstandard SRT dialects.
- High-volume stress tests, fuzzing, and exhaustive malicious-input behavior.
- A hard termination deadline for the Faster-Whisper inference call; subprocess tools are timeout-bounded, but model inference depends on the outer agent/job runtime.
- Whether simultaneous subtitle cues represent intentional overlapping dialogue; collision repair is a timecode-only operation and requires human review for this distinction.
- Synchronization impact of repaired timecodes against representative source audio.
- Windows/macOS execution; CI currently targets Ubuntu 24.04 with Python 3.11, 3.12, and 3.13.
- Agensi production execution and marketplace security review.
- Anime-domain speech accuracy, Japanese/Persian recognition, code-switching, speaker diarization, semantic sound-event classification, and synchronization against representative anime audio/video.
- Output-file delivery, command permissions, file size, memory, or time limits in a real Agensi-connected agent.

See `AGENSI_CAPABILITY_MATRIX.md` for the documented/unknown capability split. The local pipeline and A19 segmentation are implemented and CI-verified; real-model inference and Agensi runtime verification are still pending.

Report the exact interpreter/platform and commands executed. A local pass does not imply Agensi approval or full release readiness.



## Bounded randomized and stress tests

- Deterministic SRT/WebVTT round-trip experiment: 1,200 generated documents; 21,621 cues successfully round-tripped in each format, including multilingual text, markup, placeholders, and line breaks.
- Malformed-input experiment: 8,000 randomized parser inputs across SRT and WebVTT. All rejected inputs raised the expected validation error; no unexpected exception type was observed.
- Large-file parser smoke test: a 1,097,783-byte SRT with 20,000 cues parsed in 0.137 seconds in the temporary sandbox.
- Cross-parser experiment: 800 generated multilingual files produced equivalent cue counts, times, and text in the QC and localization parsers.
- Chunk ownership property experiment: 10,000 random valid duration/chunk/overlap combinations produced core windows that partitioned the full timeline without gaps or overlaps. A seeded version of this invariant is now in the unit suite.
- These are bounded deterministic experiments, not exhaustive fuzzing, coverage-guided fuzzing, or proof against all malformed/adversarial inputs.

## Local media pipeline test coverage

- FFprobe audio stream selection and no-audio failure.
- Symbolic-link rejection for input/output/model paths; subprocess calls are shell-free and timeout-bounded, with file-backed output capture and tested output-size limits.
- Offline model asset checks, requested CTranslate2 backend forwarding (`auto`/CPU/CUDA/MPS), automatic compute type, zero-thread library defaults, configurable duration/chunk caps (including explicit zero/unlimited mode), extended beam/cue/chunk/CPL/line/CPS/word-gap settings, and `local_files_only=True` constructor arguments.
- Chunk range/overlap validation, per-word core-window ownership across overlapping chunks, segment-fallback ownership, timestamp rebasing/clamping, exact-text overlap reconciliation, SRT/VTT rendering, and no-overwrite output.
- Genuine word-time capture, sentence/pause-aware cue segmentation, line wrapping, fallback to segment times when alignment is missing, truthful fallback counters, and an explicit limitation that fallback cues may exceed word-level layout limits.
- Subtitle QA rejects non-finite (NaN/infinite) CPL, line-count and CPS thresholds, including direct API calls.
- A32 per-cue confidence metadata: accept native Faster-Whisper numeric word probabilities (including float-like numeric scalars), compute mean/min only when every word in a cue is valid, keep invalid/missing/segment-fallback values unavailable, and mark scores uncalibrated.
- Success, partial and failed chunk outcomes; failed transcription never creates a fabricated subtitle.

The pipeline's FFmpeg and Faster-Whisper integration is mocked in unit tests. A bounded external smoke benchmark ran real tiny-model inference on 20 public English audiobook clips and exercised the exact pipeline on concatenated reference audio. This is not anime-domain quality evidence. Real anime subtitle accuracy and Agensi execution remain unverified.


## Demucs and optional TTS adapters

`media_separate.py` has unit tests using mocked Demucs/PyTorch imports. They verify the exact user-selected local repository is passed into both model listing and separator construction, a missing local model fails before the separator is constructed, no existing output directory is overwritten, symlinked input is rejected, and invalid device/resource parameters are refused. The tests do **not** load a real checkpoint, run separation, validate audio quality, or prove that anime dialogue is isolated. Real Demucs test requires trusted local weights and user-approved audio.

The two newly documented TTS adapters (Fish Audio Speech with Word Timings and ElevenLabs Text to Dialogue) have not been run, quoted for a real request, attached to the Agensi listing or quality-tested. Their live provider schemas were inspected; no paid request or voice upload was made.


## Human-reviewed speaker mapping and private batch manifests

The `subtitle_speaker_map.py` unit suite verifies that mapping starts as candidate, candidates do not resolve, approval requires a currently approved A24 character, only one character can be approved per speaker per recording, absolute local paths are rejected in evidence, duplicate JSON keys are rejected, file/character limits are configurable, and new mapping files use owner-only POSIX permissions. Batch workflow tests also verify that newly created manifests are private on POSIX. These tests do not prove diarization accuracy or automatic speaker-to-character recognition.


## 0.2.1 final integration update

The preceding 22-script baseline contained six Skills and three shared root documents; it was superseded by the 26-script multimodal-review candidate documented below. The added `subtitle_speaker_map.py` suite checks candidate-only behavior, current A24 approval, duplicate speaker approval prevention, evidence-path rejection, duplicate-key parsing, configurable map/character limits, and POSIX mode-0600 creation. Batch tests now verify private POSIX manifest creation. A new complete CI run and artifact inspection are required after these final changes; previous successful CI runs predate the speaker-map integration.


## 0.2.1 multimodal review integration — final candidate

The current candidate has **26 standalone scripts**, six Skills and three shared root documents. With `MANIFEST.sha256`, the expected inner archive contains **36 entries** (35 source files plus the manifest). The package builder test asserts all 26 script names, size headroom and archive membership.

New tests cover: TFLite class-map index ordering/contiguous IDs, local interpreter interface and event-window merging; YOLOX raw output decoding, cue-midpoint frame sampling, selected local model/path safety and private output-directory mode; per-cue visibility review with same-recording and same-series speaker-map checks, current A24 approval, exact cue/frame reference formats and unresolved candidates; and independent timed-transcript coverage, cue interval union, duplicate JSON keys, bad thresholds and private reports. All model runtimes are mocked or optional in unit tests; no real TFLite/ONNX/Demucs checkpoint is loaded, and no anime media benchmark has been run.

The latest code changes require a new CI matrix run on Python 3.11/3.12/3.13 plus independent inspection of the 36-entry artifact, CRC, SHA-256 manifest, per-script size headroom and standalone `--help` execution. The earlier 22-script CI artifact is stale and cannot validate the current package. No package has been submitted to Agensi and no deliverable is being handed to the user.
