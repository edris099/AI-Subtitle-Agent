# Testing and Verification

## Local baseline

The project targets Python 3.11+ and has no third-party runtime dependencies. Tests use pytest.

    python -m compileall -q scripts tests tools
    python -m pip install pytest
    python -m pytest -q
    python tools/build_skill_pack.py --output dist/subtitlecraft-suite.zip

## Current test coverage

- Timestamp parsing and formatting, including short WebVTT timestamps.
- SRT/WebVTT parsing, malformed timing, BOM, multiline cues, cue identifiers/settings, and WebVTT notes.
- Structural audits for sequence anomalies, ordering, overlaps, empty cues, duplicate text, and optional CPL/CPS/line-count limits.
- Warnings when converting WebVTT features that SRT cannot represent.
- Shift CLI behavior and file safety (no in-place output and no silent overwrite).
- Stable translation IDs, contextual batches, source fingerprints, exact cue coverage, duplicate/missing/extra translations, and CLI prepare/apply round trips.
- Preservation of timing and WebVTT metadata during translation.
- Rejection of changed protected tags and placeholders.
- Glossary schema validation, target-language mismatch, required-term checks, whole-word matching, cue-count checks, and exact timecode preservation.
- Offline Agensi runtime probe: module discovery without package imports, subprocess invocation with shell disabled, timeout handling, temp-directory checks, media path access and one-call ffprobe metadata parsing, privacy/cost flags, and JSON CLI output.
- Media analysis: stream metadata, invalid media, safe path and subprocess rules, volume/silence parsing, scene timestamp de-duplication, bounded frame extraction, OCR grouping, installed-language checks, explicit frame retention, and report privacy flags.
- Package builder validation of all Skill frontmatter, unique names, required package files, per-script size limits, ZIP paths/CRC, SHA-256 manifest, and output replacement behavior.

A local integration smoke test generated a short synthetic MP4 with FFmpeg and ran the media-analysis CLI using the installed FFmpeg/Tesseract executables. It verified audio statistics, scene-candidate extraction, OCR of a visible `HELLO WORLD` label, JSON report creation, and temporary-frame cleanup. This is not an Agensi runtime test or a speech-recognition accuracy test.

## Latest verified CI

GitHub Actions run 51995182480 completed successfully on commit `5ef19ff30213887c28faac04411c6ab290ba311d` across Python 3.11, 3.12 and 3.13. All three jobs completed compilation, unit tests and package validation. Each job reported **40 passed**.

The Python 3.13 package build reported:
- 6 Skills: one primary Anime-Subtitle orchestrator and five supporting Skills;
- 4 standalone scripts;
- 12 ZIP entries including `MANIFEST.sha256`;
- 32,495 bytes total;
- script sizes: 14,743; 17,333; 10,394; and 8,339 bytes (all below 20 KB);
- ZIP CRC passed, and all 11 manifest SHA-256 entries were independently verified.

CI validates the scripts, package structure and deterministic ZIP only. It does not prove that the target Agensi agent can execute the probe, process video, transcribe accurately, or deliver subtitle files.

## Not covered yet

- Comparative semantic translation accuracy.
- Full Unicode grapheme segmentation and rendered pixel widths.
- Every WebVTT edge case and all nonstandard SRT dialects.
- High-volume stress tests, fuzzing, and exhaustive malicious-input behavior.
- Windows/macOS execution; CI currently targets Ubuntu 24.04 with Python 3.11, 3.12, and 3.13.
- Agensi production execution and marketplace security review.
- Video/audio ingestion, speech recognition accuracy, speaker diarization, OCR, sound-event classification, or synchronization against the actual audio/video.
- Output-file delivery, command permissions, file size, memory, or time limits in a real Agensi-connected agent.

See AGENSI_CAPABILITY_MATRIX.md for the documented/unknown capability split and the live-agent probe required before implementing the media pipeline.

Report the exact interpreter/platform and commands executed. A local pass does not imply Agensi approval or full release readiness.



## Local media pipeline test coverage

- FFprobe audio stream selection and no-audio failure.
- Symbolic-link rejection for input/output/model paths; subprocess calls are shell-free and timeout-bounded.
- Offline model asset checks and CPU/int8 `local_files_only` constructor arguments.
- Chunk range/overlap validation, timestamp rebasing/clamping, exact-text overlap reconciliation, SRT/VTT rendering, and no-overwrite output.
- Success, partial and failed chunk outcomes; failed transcription never creates a fabricated subtitle.

The pipeline's FFmpeg and Faster-Whisper integration is mocked in unit tests. Real model inference and Agensi execution remain unverified.
