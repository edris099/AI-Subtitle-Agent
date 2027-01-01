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
- A30 preference profiles: schema/field validation, unique JSON keys, revision increments, default/project precedence, reset scopes, project count/ID limits, CLI lifecycle, explicit `--max-projects 0`/`--max-file-bytes 0` overrides, path alias/no-overwrite rules, and symlink protection.
- Subtitle delivery and human editing: source-hash locking, duplicate-key patch rejection, input/cue/patch-size CLI overrides (including explicit 0 opt-out), SRT/VTT conversion, and FFmpeg mux/burn/preview safety.
- Preservation of timing and WebVTT metadata during translation.
- Rejection of changed protected tags and placeholders.
- Legacy and series-glossary schema validation, target-language mismatch, required-term checks, source/target alias handling, approved-only enforcement, Latin whole-word boundaries and CJK exact-substring matching (without morphological word-boundary detection), cue-count limits, symlink rejection, and exact timecode preservation.
- Series glossary lifecycle: create/validate, add candidate terms, explicit approval/rejection states, stable IDs, ambiguity/alias checks, field limits, serialized-size caps, explicit `--max-file-bytes 0`/`--max-entries 0`/`--max-aliases 0` overrides, safe versioned output, no-overwrite behavior, and symlink protection.
- Character database lifecycle: create/validate, multilingual names and aliases, candidate-only insertion, explicit approval/rejection, missing legacy status defaults, record updates that preserve review state, exact Unicode-normalized resolution, candidate review flags, approved-name ambiguity rejection, serialized-size caps, explicit `--max-file-bytes 0`/`--max-characters 0`/`--max-aliases 0`/`--max-languages 0` overrides, safe versioned output, no-overwrite behavior, and symlink protection.
- Safety-cap opt-outs: global `--no-safety-limits` and per-cap `--max-... 0` handling for subtitle parsing, batch manifests, glossary/character/preference stores, comparison reports, runtime-probe output and edit patches; module defaults are restored after each invocation, and batch resume metadata records the selected mode.
- Speaker-map lifecycle: per-recording speaker IDs, A24 approved-character validation, candidate/approved/rejected states, cue/frame evidence references, path privacy, duplicate JSON rejection, optional uncalibrated confidence fields are not accepted and explicit file-size override.
- Offline Agensi runtime probe: module discovery without package imports, subprocess invocation with shell disabled, timeout handling, temp-directory checks, media path access and one-call ffprobe metadata parsing, privacy/cost flags, and JSON CLI output.
- Media subprocess execution uses disk-backed temporary files for stdout/stderr capture. This bounds in-memory buffering; the combined output-size limit is checked after each child exits, not enforced as a real-time disk quota. Subprocess timeouts are enforced. Faster-Whisper model inference itself still has no internal hard timeout.
- Media analysis: stream metadata, invalid media, safe path and subprocess rules, volume/silence parsing, scene timestamp de-duplication, bounded frame extraction, uniform full-window OCR sampling, effective-interval/coverage reporting, positive caller-selected frame/sample/scene parameters, short-media and unlimited-duration options, OCR grouping, installed-language checks, explicit frame retention, and report privacy flags.
- Subprocess hardening: reject embedded NUL characters before invoking child processes; collapse multiline child-process error detail; recognize WebVTT NOTE/REGION tab separators as metadata.
- Package builder validation of all Skill frontmatter, unique names, required package files, source/output symlink rejection, per-script size limits, isolated temporary-file `--help` execution of every shipped script (with no sibling files or repository PYTHONPATH), ZIP paths/CRC, per-entry SHA-256 verification against the manifest, and atomic output replacement behavior.

A repeatable local integration smoke test generated a 5-second synthetic MP4 with a 440 Hz tone and a visible `HELLO WORLD` label, then ran the packaged media-analysis CLI with FFmpeg, FFprobe and Tesseract. It verified H.264/AAC stream metadata, audio statistics (mean -21.1 dB, peak -17.7 dB), scene-candidate extraction, OCR recognition in all 3 sampled frames, JSON report creation, and no source modification or upload. Temporary frames were cleaned up. This validates only the local media-analysis stage, not speech recognition, synchronization accuracy, or Agensi runtime.

A bounded real-model smoke benchmark used 20 public LibriSpeech test-clean clips (164.5 seconds, 441 reference words) with `Systran/faster-whisper-tiny`, CPU/int8, and word timestamps. Direct inference measured 5.22% corpus WER and 1.88% CER; the exact repository pipeline on the same samples produced 3.85% WER when processed as one chunk. A concatenated 173.985-second reference recording exposed overlapping-chunk duplicate words: 30-second chunks measured 13.61% WER before the fix. After assigning each overlap word/segment to the chunk whose core window contains its midpoint, 30/60/90-second chunk runs measured 6.58%/4.99%/4.76% WER; one-chunk output remained 3.85%. A 349-second repeated reference recording processed with the 300-second default measured 5.44% WER after the fix. These are English audiobook smoke tests, not anime-domain quality evidence, and do not establish Japanese/Persian accuracy or dialogue/noise robustness. The confidence values remain uncalibrated. The segment-level-only fallback path was separately regression-tested; it was less accurate than word timestamps on this sample.


## Latest verified code and documentation CI

The current test commit `ce405e3b7774602547061803f8beac321759420a` passed GitHub Actions run [**52796822472**](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/52796822472) on Python 3.11, 3.12 and 3.13. Every job completed compilation, **205 tests plus 62 subtests per job**, and Agensi package validation successfully.

The CI artifact is **18261050297** (83,808 bytes; wrapper SHA-256 `cc145076ad2ee75457032e6532d847d0e75761c67302d164afd04fe9adcf37b0`; expires 2027-01-06 16:56:35 UTC). Its inner `subtitlecraft-suite.zip` is **84,896 bytes**, SHA-256 `d5c52801c66d1abfbc10dce34034ca202d347ead0291a4364de7b915707d3595`. Independent verification passed: 20 ZIP entries, 19 manifest entries, valid CRCs and no SHA-256 mismatches; 6 Skills are version 0.1.1 and all 12 scripts are below 20,000 bytes. `media_pipeline.py` is **19,809 bytes**, leaving **191 bytes**; the builder enforces at least 150 bytes for this script and 100 bytes for the others.

The ZIP verifies source and packaging only; it is not an Agensi runtime or anime-quality acceptance test.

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

## 0.2.1 release-audit verification — 2027-01-01

Draft PR #11, head `a846a0833f486654fcfd51016804decd05fa1d34`, passed both push run [**53169251403**](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/53169251403) and pull-request run [**53169256988**](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/53169256988) on Python 3.11, 3.12 and 3.13. Every matrix job passed compilation, **317 tests, 65 subtests**, and the package build; one FFmpeg-dependent integration test was skipped because FFmpeg was unavailable in the hosted runner. The builder independently copied and executed all **23 scripts** from isolated temporary files with no sibling package files or repository `PYTHONPATH`; all `--help` checks passed.

The CI artifact was independently inspected: inner ZIP has 31 entries (23 scripts, 6 Skills, 3 shared root documents and `MANIFEST.sha256`), all 30 manifest entries match the packaged files, ZIP CRC passed, no symlinks or oversized scripts were found. Artifact **18414011430** outer wrapper: 134,561 bytes, SHA-256 `c889007c23862d3b01b59b32d5bab05786b4142d754068df05609ee3ab2f604b`; inner ZIP: **136,296 bytes**, SHA-256 `3551599f0c75caf6c9e48343dd4e6bff6c54dddd6bbf4f3a3e47e26b09fe4767`. `media_pipeline.py` is 19,824 bytes against the repository's 19,850-byte internal budget (26 bytes remaining); `subtitle_delivery.py` is 19,838 bytes (162 bytes below the 20,000-byte ceiling); `subtitle_batch.py` is 19,737 bytes. This is repository CI and package-integrity evidence only; no Agensi security scan, live buyer-agent execution, paid-provider call, anime-domain benchmark, or FFmpeg integration run was performed.


## Zero-cost scope regression checks

The packager test asserts that the primary buyer Skill advertises the zero-incremental-cost boundary, contains the permitted route set, and does not include paid provider names or quote-tool instructions. Speaker-map tests verify candidate/approval lifecycle against the selected A24 database and reject third-party provider metadata. No live paid call or external media transfer is part of tests or CI.


## 0.2.1 zero-cost scope verification

- Primary Skill package test asserts the strict zero-incremental-cost policy and rejects paid-provider adapter names and quote-tool instructions.
- Speaker-map tests reject third-party provider metadata; the tool only manages human-reviewed mappings against an explicitly selected A24 database.
- The 23-script packager must run every standalone script's `--help` in an isolated temporary directory. A fresh CI run is required after the latest zero-cost, documentation and capability-ledger changes.
- No live Agensi-connected Agent test, raw-media ASR inference, or delivered media artifact has yet been verified.

## Optional audio-event and visual-review tests

Mocked TFLite and ONNX Runtime tests validate output-shape checks, file selection, cue-midpoint sampling, frame caps, local provider allowlists, FFmpeg demuxer restrictions and report creation. These tests do not evaluate the real YAMNet/YOLOX weights or measure anime-domain event/detection accuracy. A representative labelled anime test set remains required.

The 0.2.1 optional local-model test coverage also checks TFLite class-map shape/labels, FFmpeg duration-limited extraction and demuxer allowlists, YOLOX one-class output shape, cue-midpoint sampling, large-interval frame caps, local-only ONNX provider selection, and generic frame/evidence report generation. The test suite mocks inference; it does not validate real YAMNet/YOLOX weights or anime-domain accuracy.

## Latest 23-script verification

A fresh CI run is required after the final audio-event/visual-review integration, documentation updates, and expanded FFmpeg nested-playlist tests. The dedicated FFmpeg job must exercise the same HLS fixture against both newly added scripts.

## Local diarization tests

`test_media_diarize.py` uses a fake pyannote pipeline and synthetic interval annotations. It verifies offline environment flags, local-only pipeline selection, recording-local speaker ID normalization, concurrent interval preservation, duration truncation, symlink rejection, malformed timestamp rejection and output no-overwrite. It does not claim real model accuracy; representative anime/dub evaluation remains a release acceptance task.


## Local diarization tests

`test_media_diarize.py` uses a fake pyannote pipeline and synthetic interval annotations. It verifies offline environment flags, local-only pipeline selection, recording-local speaker ID normalization, concurrent interval preservation, duration truncation, symlink rejection, malformed timestamp rejection and output no-overwrite. It does not claim real model accuracy; representative anime/dub evaluation remains a release acceptance task.


## Local Demucs separation tests

`test_media_source_separate.py` verifies selected local checkpoint presence, model-name/path safety, local `--repo` invocation, offline environment flags, duration truncation, stem/report output, and no-overwrite behavior using a fake Demucs runner. The FFmpeg-enabled HLS security test also verifies that a nested playlist is rejected by the source-separation probe before audio conversion. CI does not benchmark real model quality or anime dialogue separation.


## Local audio-emotion tests

`test_media_emotion_detect.py` uses fake Transformers/PyTorch models and synthetic audio. It verifies local-files-only model loading, isolated empty cache, known-label validation, score ordering, WAV windowing, report output, and symlink/no-overwrite behavior. The FFmpeg-enabled playlist test verifies that the media probe rejects nested HLS inputs. CI does not test a real model's accuracy or claim calibrated emotion detection.


## Output privacy and relationship-edit gates

POSIX-only tests assert that project, subtitle-edit and subtitle-delivery output files do not grant group/other permissions. Project relationship edits require the current approved A24 database and return to candidate review status; no edit preserves approval automatically. These tests complement the existing no-overwrite and source-preservation tests.
