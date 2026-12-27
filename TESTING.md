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
- Collision audit and repair: read-only conflict detection, safe prior-cue trimming, minimum-duration protection, explicit forward-shift behavior, chronology preservation, WebVTT metadata retention, unresolved-conflict reporting, output safety, and CLI exit states.
- Style metadata: WebVTT STYLE/REGION/NOTE and cue ID/settings inspection, allowlisted profile application, idempotent managed block replacement, preservation of existing custom CSS and inline markup, SRT global-style limitation, and symlink/no-overwrite output safety.
- Stable translation IDs, contextual batches, source fingerprints, exact cue coverage, duplicate/missing/extra translations, and CLI prepare/apply round trips.
- Preservation of timing and WebVTT metadata during translation.
- Rejection of changed protected tags and placeholders.
- Legacy and series-glossary schema validation, target-language mismatch, required-term checks, source/target alias handling, approved-only enforcement, whole-word matching, cue-count checks, and exact timecode preservation.
- Series glossary lifecycle: create/validate, add candidate terms, explicit approval/rejection states, stable IDs, ambiguity/alias checks, field limits, safe versioned output, no-overwrite behavior, and symlink protection.
- Character database lifecycle: create/validate, multilingual names and aliases, candidate-only insertion, explicit approval/rejection, record updates that preserve review state, exact Unicode-normalized resolution, candidate review flags, approved-name ambiguity rejection, safe versioned output, no-overwrite behavior, and symlink protection.
- Offline Agensi runtime probe: module discovery without package imports, subprocess invocation with shell disabled, timeout handling, temp-directory checks, media path access and one-call ffprobe metadata parsing, privacy/cost flags, and JSON CLI output.
- Media analysis: stream metadata, invalid media, safe path and subprocess rules, volume/silence parsing, scene timestamp de-duplication, bounded frame extraction, OCR grouping, installed-language checks, explicit frame retention, and report privacy flags.
- Package builder validation of all Skill frontmatter, unique names, required package files, per-script size limits, ZIP paths/CRC, SHA-256 manifest, and output replacement behavior.

A local integration smoke test generated a short synthetic MP4 with FFmpeg and ran the media-analysis CLI using the installed FFmpeg/Tesseract executables. It verified audio statistics, scene-candidate extraction, OCR of a visible `HELLO WORLD` label, JSON report creation, and temporary-frame cleanup. This is not an Agensi runtime test or a speech-recognition accuracy test.

## Latest verified CI

GitHub Actions PR run **52092710833** passed on product commit `566b968f1fb3d4d71f292b8ff790a68d01dfbc34` across Python 3.11, 3.12 and 3.13. Each matrix job compiled the project, ran **124 tests** (plus four parameterized subtests), and built/verified the package successfully.

The Python 3.13 package build reported:
- 6 Skills: one primary Anime-Subtitle orchestrator and five supporting Skills;
- 10 standalone scripts;
- 18 ZIP entries, including README and `MANIFEST.sha256`;
- 69,829 bytes for the built Skill ZIP;
- script sizes: 14,743; 19,149; 14,777; 8,466; 19,902; 17,886; 19,191; 17,831; 11,339; and 16,740 bytes (all below the project's enforced 20,000-byte per-script limit);
- ZIP integrity and SHA-256 manifest inclusion passed.

The uploaded GitHub Actions artifact is `subtitlecraft-agensi-pack` (artifact ID `17969895337`, 68,858 bytes; expires 2027-01-03). CI validates code, package structure, ZIP integrity and packaging limits. It does not prove real Faster-Whisper accuracy, target-agent runtime compatibility, subtitle delivery in Agensi, actual visual RTL rendering, audio synchronization of collision-repaired subtitles, target-player rendering/font availability for WebVTT style profiles, automatic persistent project memory, visual character identification, or voice-to-character association. A23 and A24 continuity is file-based and requires explicitly retaining and reusing each project JSON file.

## Not covered yet

- Comparative semantic translation accuracy.
- Full Unicode grapheme segmentation and rendered pixel widths.
- Every WebVTT edge case and all nonstandard SRT dialects.
- High-volume stress tests, fuzzing, and exhaustive malicious-input behavior.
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
- Symbolic-link rejection for input/output/model paths; subprocess calls are shell-free and timeout-bounded.
- Offline model asset checks and CPU/int8 `local_files_only` constructor arguments.
- Chunk range/overlap validation, timestamp rebasing/clamping, exact-text overlap reconciliation, SRT/VTT rendering, and no-overwrite output.
- Genuine word-time capture, sentence/pause-aware cue segmentation, line wrapping, fallback to segment times when alignment is missing, and truthful fallback counters.
- Success, partial and failed chunk outcomes; failed transcription never creates a fabricated subtitle.

The pipeline's FFmpeg and Faster-Whisper integration is mocked in unit tests. A local synthetic FFmpeg/Tesseract smoke test validates only the media-analysis stage. Real Faster-Whisper inference, subtitle accuracy, and Agensi execution remain unverified.
