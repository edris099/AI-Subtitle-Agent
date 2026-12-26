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
- Offline Agensi runtime probe: module discovery without package imports, subprocess invocation with shell disabled, timeout handling, temp-directory checks, media path access and one-call ffprobe metadata parsing, privacy/cost flags, and JSON CLI output.\n- Package builder validation of all Skill frontmatter, unique names, required package files, per-script size limits, ZIP paths/CRC, SHA-256 manifest, and output replacement behavior.

## Latest verified CI

GitHub Actions run 51993406563 completed successfully on commit f07a6c58885dc67972516f7a65cb11db8bc64e93. The Python 3.11, 3.12 and 3.13 jobs all completed the following steps successfully:
- compile scripts, tests and tools;
- run unit tests;
- build and verify the Agensi Skill pack.

The build-artifact upload step succeeded on Python 3.13 and was skipped on 3.11/3.12 by workflow conditions. This CI validates the current supporting scripts, tests and package structure only.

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
