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
- Package builder validation of all Skill frontmatter, unique names, required package files, per-script size limits, ZIP paths/CRC, SHA-256 manifest, and output replacement behavior.

## Latest verified CI baseline (before primary Skill addition)

GitHub Actions run 51994237827 completed successfully on Python 3.11, 3.12 and 3.13. All three jobs completed compileall, unit tests, and package validation successfully. Each job reported **40 passed**.

The Python 3.13 package build reported:
- 6 Skills (one primary orchestrator plus five supporting Skills) and 4 standalone scripts;
- 11 ZIP entries including MANIFEST.sha256;
- 28,851 bytes total;
- all four scripts below Agensi's 20 KB target;
- ZIP CRC check passed.

The artifact upload succeeded on Python 3.13 and was skipped on 3.11/3.12 by workflow conditions. CI validates the current supporting scripts and package structure only; it is not an Agensi live-agent or transcription-accuracy test.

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


## Primary Skill packaging change

The primary user-facing entry point is `skills/anime-subtitle/SKILL.md`. The package builder discovers Skill files automatically; its automated assertions now require this primary Skill to be included. The CI result for this change is pending and must be checked before treating the package update as validated.
