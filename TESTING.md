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
- Package builder validation of all Skill frontmatter, unique names, required package files, per-script size limits, ZIP paths/CRC, SHA-256 manifest, and output replacement behavior.

The current suite has 30 tests. GitHub Actions run 51988559981 completed successfully on Ubuntu 24.04 with Python 3.11, 3.12, and 3.13; every job reported 30 passed, compileall succeeded, and the ZIP build/CRC check succeeded. Each job created a 9-file package (README, four SKILL.md files, three scripts, and MANIFEST.sha256) measuring 23,895 bytes.

## Not covered yet

- Comparative semantic translation accuracy.
- Full Unicode grapheme segmentation and rendered pixel widths.
- Every WebVTT edge case and all nonstandard SRT dialects.
- High-volume stress tests, fuzzing, and exhaustive malicious-input behavior.
- Windows/macOS execution; CI currently targets Ubuntu 24.04 with Python 3.11, 3.12, and 3.13.
- Agensi production execution and marketplace security review.
- Synchronization accuracy against the actual audio/video.

Report the exact interpreter/platform and commands executed. A local pass does not imply Agensi approval or full release readiness.
