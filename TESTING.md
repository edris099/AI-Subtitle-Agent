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
- Speaker-map lifecycle: per-recording speaker IDs, A24 approved-character validation, candidate/approved/rejected states, cue/frame evidence references, path privacy, duplicate JSON rejection, uncalibrated provider confidence and explicit file-size override.
- Local diarization: forced-offline pyannote loading, model-directory containment/symlink checks, overlap-preserving turns, timestamp/duration validation, no-overwrite/private output permissions and FFmpeg allowlists.
- Temporal omission audit and visibility map: reference schema/duplicate-key validation, interval union for overlapping cues, coverage thresholds, owner-only report mode, speaker/character map isolation, frame-evidence validation and explicit human approval.
- Offline Agensi runtime probe: module discovery without package imports, subprocess invocation with shell disabled, timeout handling, temp-directory checks, media path access and one-call ffprobe metadata parsing, privacy/cost flags, and JSON CLI output.
- Optional source separation: the Demucs adapter requires an explicitly selected local model repository, always supplies `--repo`, forces offline environment flags, rejects symlinked model files, keeps output separate, and reports timeout/nonzero exits without claiming successful stems. Model inference is mocked in unit tests; no real Demucs model or anime audio is bundled or benchmarked.
- Media subprocess execution uses disk-backed temporary files for stdout/stderr capture. This bounds in-memory buffering; the combined output-size limit is checked after each child exits, not enforced as a real-time disk quota. Subprocess timeouts are enforced. Faster-Whisper model inference itself still has no internal hard timeout.
- Media analysis: stream metadata, invalid media, safe path and subprocess rules, volume/silence parsing, scene timestamp de-duplication, bounded frame extraction, uniform full-window OCR sampling, effective-interval/coverage reporting, positive caller-selected frame/sample/scene parameters, short-media and unlimited-duration options, OCR grouping, installed-language checks, explicit frame retention, and report privacy flags.
- Subprocess hardening: reject embedded NUL characters before invoking child processes; collapse multiline child-process error detail; recognize WebVTT NOTE/REGION tab separators as metadata.
- Package builder validation of all Skill frontmatter, unique names, required package files, source/output symlink rejection, per-script size limits, isolated temporary-file `--help` execution of every shipped script (with no sibling files or repository PYTHONPATH), ZIP paths/CRC, per-entry SHA-256 verification against the manifest, and atomic output replacement behavior.

A repeatable local integration smoke test generated a 5-second synthetic MP4 with a 440 Hz tone and a visible `HELLO WORLD` label, then ran the packaged media-analysis CLI with FFmpeg, FFprobe and Tesseract. It verified H.264/AAC stream metadata, audio statistics (mean -21.1 dB, peak -17.7 dB), scene-candidate extraction, OCR recognition in all 3 sampled frames, JSON report creation, and no source modification or upload. Temporary frames were cleaned up. This validates only the local media-analysis stage, not speech recognition, synchronization accuracy, or Agensi runtime.

A bounded real-model smoke benchmark used 20 public LibriSpeech test-clean clips (164.5 seconds, 441 reference words) with `Systran/faster-whisper-tiny`, CPU/int8, and word timestamps. Direct inference measured 5.22% corpus WER and 1.88% CER; the exact repository pipeline on the same samples produced 3.85% WER when processed as one chunk. A concatenated 173.985-second reference recording exposed overlapping-chunk duplicate words: 30-second chunks measured 13.61% WER before the fix. After assigning each overlap word/segment to the chunk whose core window contains its midpoint, 30/60/90-second chunk runs measured 6.58%/4.99%/4.76% WER; one-chunk output remained 3.85%. A 349-second repeated reference recording processed with the 300-second default measured 5.44% WER after the fix. These are English audiobook smoke tests, not anime-domain quality evidence, and do not establish Japanese/Persian accuracy or dialogue/noise robustness. The confidence values remain uncalibrated. The segment-level-only fallback path was separately regression-tested; it was less accurate than word timestamps on this sample.


## 0.2.1 exact-head release verification — 2027-01-01

The exact buyer-package source head `5cd2991db2b407567b49b576fbbbbc12f66eb74c` passed GitHub Actions run [**53206062994**](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/53206062994). Python 3.11, 3.12 and 3.13 each passed compilation, **382 tests + 65 subtests**, with four FFmpeg-dependent tests skipped in each non-FFmpeg job. The dedicated FFmpeg-enabled security job passed **386 tests + 65 subtests** and completed package build/validation. All four jobs reported success.

The exact Actions artifact (ID `18427303998`) was independently unpacked. The inner buyer ZIP is **168,730 bytes** with SHA-256 `31d22a163474ac5f21d912759cdc3ba24106ea33c29b7cff31be8e46b33c9d14`; wrapper artifact is 166,605 bytes with SHA-256 `9f16b31bce454893e3b027c7d4c02168bf0c5eadfef5df931293e660d370d5d1`. It contains 37 entries: six Skills, 27 standalone scripts, three shared root text files and `MANIFEST.sha256`. ZIP CRC passed; all 36 payload hashes match; all six Skills declare version 0.2.1; all 27 scripts compile and pass isolated `--help`; no symlinks or forbidden binary files were present; all scripts are below the 20,000-byte guideline (maximum 19,844 bytes, 156 bytes below the cap). All 27 `--help` commands were independently rerun from isolated temporary files. A limited AST scan found no direct network-library imports or selected dangerous call patterns in shipped scripts. These static checks do not audit third-party dependency behavior or certify security.

Regression coverage includes pre-read rejection of oversized burn/preview and visual-review subtitle inputs, partial diarization reporting when duration-capped, Demucs local model repository size/entry limits, checksum suffix validation, and explicit report/CLI status consistency.

The 0.1.1 baseline commit `ce405e3b7774602547061803f8beac321759420a` passed GitHub Actions run [**52796822472**](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/52796822472) on Python 3.11–3.13 with 205 tests + 62 subtests. Its 20-entry ZIP contained 6 Skills and 12 scripts. This is historical baseline evidence, not validation of the 0.2.1 candidate.

The old baseline wrapper and inner-ZIP hashes are retained in repository history. Current 0.2.1 evidence is recorded below.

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
- Anime-domain speech accuracy, Japanese/Persian recognition, code-switching, speaker-diarization accuracy, semantic sound-event classification, semantic omission recall, and synchronization against representative anime audio/video.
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

Draft PR #11, head `a7a17647628396d3a1fad153e67d2dd51a861347`, passed push run [**53170971344**](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/53170971344) on Python 3.11, 3.12 and 3.13. Every matrix job passed compilation, **324 tests + 65 subtests**, and package build; one FFmpeg-dependent integration test was skipped because FFmpeg was unavailable. The builder independently copied and executed all **21 scripts** from isolated temporary files with no sibling package files or repository `PYTHONPATH`; all `--help` checks passed.

The CI artifact was independently inspected: inner ZIP has 31 entries (21 scripts, 6 Skills, 3 shared root documents and `MANIFEST.sha256`), all 30 manifest entries match, ZIP CRC passed, no symlinks or oversized scripts were found. Artifact **18414133615** outer wrapper: 134,744 bytes, SHA-256 `14d319682fec22ba1a54cc545f053bf293e1c94fbea5db3a63cb310232b89d06`; inner ZIP: **136,486 bytes**, SHA-256 `ce7c771cc2fdeb82ad2bbbd595b4926081da4db0603f324487fc5e56d6df69ae`. This is repository CI and package-integrity evidence only; no Agensi security scan, live buyer-agent execution, anime-domain benchmark, RTL/player validation or end-to-end file-delivery acceptance was performed.

 
## FFmpeg demuxer security regression — 2027-01-01

GitHub Actions run [53172439150](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/53172439150) passed on the security follow-up commit. It includes Python 3.11/3.12/3.13 matrix jobs plus a dedicated Ubuntu job with FFmpeg installed. The dedicated job compiles the repository, runs the full suite with FFmpeg available (so the HLS integration regression is not skipped), and rebuilds the Agensi ZIP.

The regression fixture creates an HLS playlist pointing via `file://` to an MPEG-TS segment outside the user-selected media directory. It verifies that the media probe, local ASR pipeline, media analysis, range reprocessing, audio enhancement and subtitle mux reject the playlist. Burn/preview separately reject playlist content disguised as an SRT subtitle. A normal MP4 with SRT remains supported.

The exact CI artifact was independently checked: 6 Skills, 21 standalone scripts, 31 ZIP entries and 30 SHA-256 manifest entries; outer/inner ZIP CRC checks passed and every manifest hash matched. The inner Skill ZIP is 137,067 bytes. This is code, packaging and FFmpeg-security evidence only. It does not verify execution in a real Agensi-connected buyer agent, model inference there, anime-domain transcription accuracy, or target-player RTL rendering and synchronization.
