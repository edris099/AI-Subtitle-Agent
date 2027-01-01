# Testing and release verification

Last reviewed: 2027-01-01

## Historical 0.2.1 audit CI

GitHub Actions run [53163529949](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/53163529949), commit `01a36ffca3e72246dc8a41af13ca391e0c1cf6b0`:

- Python 3.11, 3.12 and 3.13 matrix passed.
- **277 tests passed, 1 skipped, 65 subtests passed**.
- The skipped integration test required FFmpeg, which was unavailable on the runner.
- The package builder produced a 20-script, 6-Skill ZIP of 129,041 bytes; ZIP integrity passed and the archive contained 30 entries.
- GitHub artifact [18411750276](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/53163529949) was 127,384 bytes; outer artifact SHA-256: `924984625d246063af0f106a434afa5bdcdd1e7b7d63aa878240d5447dc14c2a`.

This is historical evidence for the earlier audit revision only. It predates the latest duplicate-key/path-privacy commits, transcript validation fixes, and explicit zero-cost resource-cap overrides. It is not the final release validation.

## Current 0.2.1 candidate coverage

The final zero-cost branch adds or integrates tests for:

- Duplicate JSON-key rejection in batch manifests, pipeline/stage reports, character databases, project updates and delivery/edit patches.
- Filename-only user-facing reports, safe path handling, source immutability and cleanup of partial outputs.
- WebVTT-only reserved metadata handling, SRT text that resembles WebVTT metadata, blank cue-line rejection, cue-ID validation and edit rollback.
- Explicit zero-valued overrides for local input, cue, manifest, record, patch, diagnostic and timeout caps.
- Project relationship approval against explicitly selected, approved character records.
- Normalized transcript JSON validation, finite/sorted segment and word times, duplicate IDs, safe speaker labels, blank-line rejection, and SRT/WebVTT export.
- FFmpeg zero-timeout and unbounded-diagnostic modes when explicitly requested.

## Required final verification

Before release, run the complete CI matrix and package builder on the final branch:

1. Python 3.11, 3.12 and 3.13: compile, full pytest suite, security/regression tests.
2. Verify all 20 standalone scripts are below 20,000 UTF-8 bytes with at least 100 bytes of headroom.
3. Build the 0.2.1 Skill ZIP; verify six Skill files, 20 scripts, manifest/checksums, expected archive entries, and ZIP integrity.
4. Review the complete Git diff, script list, package manifest and generated archive checksum.
5. Run a controlled zero-cost Agensi test with the updated Skill and an explicitly selected small media/transcript sample. Verify actual script fetch/execute behavior and output delivery; do not call paid tools or APIs.

## Known limits and honest status

- No live Agensi end-to-end run has yet verified the 0.2.1 Skill.
- The normalized transcript converter accepts already-timestamped JSON; it does not transcribe raw audio or infer timestamps.
- Raw-audio ASR requires an already-installed local model/runtime or a native Agent capability already included in the user's current access. No model weights are bundled and no paid provider route is permitted.
- Anime-domain ASR accuracy, diarization, voice/character matching, music/effect classification, source separation, visual character recognition, and verified RTL rendering remain partial or planned as recorded in `CAPABILITY_STATUS.md`.
- FFmpeg/Tesseract features depend on locally installed binaries and language data. Missing dependencies must be reported, never downloaded automatically.
- The previous CI artifact is a historical test artifact, not a release package. Do not hand over any ZIP until the current branch passes every gate above.

No paid Agensi tools, paid APIs, subscriptions, hosted inference, or external media-transfer services are used by this product baseline.
