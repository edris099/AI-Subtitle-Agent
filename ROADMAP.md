# Roadmap

Status labels: **Planned** · **In progress** · **Implemented locally** · **Verified in CI / Agensi**

## Phase 0 — Foundation
- [x] Confirm repository separation and target marketplace.
- [x] Record zero-paid-cost and quality principles.
- [x] Research current Agensi packaging and security constraints.
- [x] Identify direct marketplace competitors and product differentiation.
- [x] Establish project context, architecture, security and decision documents.

## Phase 1 — Core subtitle engine
- [x] Implement standalone SRT/WebVTT parsing and writing.
- [x] Preserve supported WebVTT headers, cue identifiers/settings, and NOTE/STYLE/REGION blocks.
- [x] Validate timestamps, malformed cues, empty cue text, and basic sequence integrity.
- [x] Detect cue order, overlaps, duplicate IDs, and adjacent repeated text.
- [x] Add optional line-count, CPL, and CPS checks without universal language defaults.
- [x] Implement deterministic time offset and scaling operations.
- [x] Implement SRT/WebVTT conversion with metadata-loss warnings.
- [x] Add JSON audit reports and safe output path behavior.
- [x] Add a local unit-test suite for core parser, audit, timing, and file-safety behavior.
- [ ] Expand regression fixtures for malformed, mixed-encoding, large, and adversarial input files.
- [x] Execute the supported Python matrix in GitHub Actions and review all results for the core prototype.

## Phase 2 — Agent localization workflow
- [x] Design a stable cue-ID exchange format for translation batches.
- [x] Include limited neighboring context and project target-language metadata.
- [x] Fingerprint the source file to reject stale translation responses.
- [x] Reject missing, duplicate, extra, or empty translations.
- [x] Preserve source timecodes and supported WebVTT metadata.
- [x] Verify protected tags/placeholders remain intact.
- [x] Add a standalone glossary schema and deterministic term-consistency/timing-integrity audit.
- [ ] Add language/locale style profiles and bilingual review findings.
- [ ] Add batch-size stress tests and large-project behavior tests.

## Phase 3 — Safe repair and production workflows
- [ ] Add dry-run repair plans before applying changes.
- [ ] Add batch folder workflows with explicit file selection and predictable output names.
- [ ] Add project manifests and reproducible reports.
- [ ] Add safe merge/split and duplicate-cue review.
- [ ] Preserve the source file; never overwrite it by default.

## Phase 4 — Optional local transcription
- [ ] Probe FFmpeg/FFprobe and Faster-Whisper prerequisites without installing anything.
- [ ] Support local transcription only when prerequisites are present or explicitly approved.
- [ ] Require explicit consent before downloading model weights.
- [ ] Generate SRT/VTT and carry transcription uncertainty into the QA report.
- [ ] Benchmark model/device choices on representative hardware; do not promise a fixed speed or accuracy.

## Phase 5 — Agensi skill pack
- [x] Create focused SKILL.md files for localization, QA, glossary/timing-integrity audit, and timing/format.
- [x] Keep each standalone script under Agensi's recommended 20 KB guideline.
- [x] Use standard-library scripts; no bundled dependencies, binaries, or model weights.
- [x] Document Agensi script execution and package constraints.
- [x] Add a deterministic ZIP builder that validates required files/frontmatter, per-script size, paths, manifest, ZIP integrity, and the 50 MB limit.
- [x] Verify the builder and expanded 30-test suite in GitHub Actions on Python 3.11, 3.12, and 3.13.
- [ ] Test all four skills with a real compatible Agensi-connected agent.
- [ ] Prepare final listing copy, usage examples, permission disclosures, and limitations.

## Phase 6 — Release readiness
- [x] Run the automated 30-test unit suite, compile checks, and package build across Python 3.11, 3.12, and 3.13 on Ubuntu 24.04.
- [ ] Run broader integration, round-trip, cross-platform, and adversarial security tests.
- [ ] Review all paths, subprocess calls, external URLs, environment-variable use, and file-write behavior.
- [ ] Confirm every claimed feature exists and has tests.
- [ ] Recheck current Agensi terms, packaging, pricing guidance, and competing listings.
- [ ] Submit only after the package and listing have passed the internal release checklist.

## Release gate

A phase is not complete because its files exist. It is complete only when its acceptance criteria are implemented, tested, reviewed, and documented. “Implemented locally” is not the same as “verified by Agensi” or “verified in all supported Python versions.”
