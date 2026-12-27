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
- Media analysis: stream metadata, invalid media, safe path and subprocess rules, volume/silence parsing, scene timestamp de-duplication, bounded frame extraction, OCR grouping, installed-language checks, explicit frame retention, and report privacy flags.
- Subprocess hardening: reject embedded NUL characters before invoking child processes; collapse multiline child-process error detail; recognize WebVTT NOTE/REGION tab separators as metadata.
- Package builder validation of all Skill frontmatter, unique names, required package files, source/output symlink rejection, per-script size limits, ZIP paths/CRC, per-entry SHA-256 verification against the manifest, and atomic output replacement behavior.

A repeatable local integration smoke test generated a 5-second synthetic MP4 with a 440 Hz tone and a visible `HELLO WORLD` label, then ran the packaged media-analysis CLI with FFmpeg, FFprobe and Tesseract. It verified H.264/AAC stream metadata, audio statistics (mean -21.1 dB, peak -17.7 dB), scene-candidate extraction, OCR recognition in all 3 sampled frames, JSON report creation, and no source modification or upload. Temporary frames were cleaned up. This validates only the local media-analysis stage, not speech recognition, synchronization accuracy, or Agensi runtime.

## Latest verified CI

GitHub Actions run **[52129141455](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/52129141455)** passed on code-bearing `main` commit `fd54291ba686a6c9535223241c5e2df4301f4c5c` across Python 3.11, 3.12 and 3.13. All three matrix jobs completed compilation, **192 tests plus 25 subtests**, and Agensi package validation successfully.

The package contains 6 Skills, 12 standalone scripts and 20 ZIP entries. The built Skill ZIP is **83,888 bytes** (SHA-256 `d100da424b0a61bdb7e6035ebb993365dc585d66798025a5972f444255a12d1b`). Every script is below the builder's strict 20,000-byte rejection threshold; `media_pipeline.py` is **19,986 bytes** (only 14 bytes of headroom). ZIP CRC/path checks passed and all 19 packaged files matched `MANIFEST.sha256`.

The GitHub Actions artifact is `subtitlecraft-agensi-pack` (ID **17984017384**, 82,769 bytes; artifact SHA-256 `70779e76ae6d28f35261fd1b48f4fdab1164b5418a9bd3702eddde545303548d`; expires 2027-01-03 15:19:48 UTC). The artifact download is a wrapper ZIP containing the actual 83,888-byte Skill ZIP.

The exact artifact was independently downloaded, unpacked and checked: 20 ZIP entries, 19 manifest entries, valid CRCs, no SHA-256 mismatches, 6 Skills and 12 scripts. All packaged Python files compiled, and all 12 CLI entry points returned successfully for `--help`. A fresh synthetic local FFmpeg/FFprobe/Tesseract test detected H.264/AAC metadata and `HELLO WORLD` in all 3 sampled frames; the media source hash remained unchanged. A basic SRT audit, SRT-to-WebVTT conversion, WebVTT audit and collision audit also passed.

The runtime probe was exercised in this container only (Linux, CPython 3.13.5, FFmpeg/FFprobe 7.1.5, Tesseract present); Faster-Whisper and CTranslate2 were unavailable. This is not an Agensi-connected agent result.

CI mocks Faster-Whisper and relevant media integrations. Real inference, confidence calibration against human-labelled speech, Agensi runtime compatibility, actual RTL player rendering and end-to-end file delivery remain unverified. See `DEEP_AUDIT_2026-12-27.md` for reproduced issues and the remaining acceptance gates.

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
- Video/audio ingestion, speech recognition accuracy, speaker diarization, OCR, sound-event classification, or synchronization against the actual audio/video.
- Output-file delivery, command permissions, file size, memory, or time limits in a real Agensi-connected agent.

See `AGENSI_CAPABILITY_MATRIX.md` for the documented/unknown capability split. The local pipeline and A19 segmentation are implemented and CI-verified; real-model inference and Agensi runtime verification are still pending.

Report the exact interpreter/platform and commands executed. A local pass does not imply Agensi approval or full release readiness.



## Local media pipeline test coverage

- FFprobe audio stream selection and no-audio failure.
- Symbolic-link rejection for input/output/model paths; subprocess calls are shell-free and timeout-bounded, with file-backed output capture and tested output-size limits.
- Offline model asset checks and CPU/int8 `local_files_only` constructor arguments.
- Chunk range/overlap validation, timestamp rebasing/clamping, exact-text overlap reconciliation, SRT/VTT rendering, and no-overwrite output.
- Genuine word-time capture, sentence/pause-aware cue segmentation, line wrapping, fallback to segment times when alignment is missing, truthful fallback counters, and an explicit limitation that fallback cues may exceed word-level layout limits.
- A32 per-cue confidence metadata: accept native Faster-Whisper numeric word probabilities (including float-like numeric scalars), compute mean/min only when every word in a cue is valid, keep invalid/missing/segment-fallback values unavailable, and mark scores uncalibrated.
- Success, partial and failed chunk outcomes; failed transcription never creates a fabricated subtitle.

The pipeline's FFmpeg and Faster-Whisper integration is mocked in unit tests. A local synthetic FFmpeg/Tesseract smoke test validates only the media-analysis stage. Real Faster-Whisper inference, subtitle accuracy, and Agensi execution remain unverified.
