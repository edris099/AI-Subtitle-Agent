# Roadmap

Status labels: **Planned** · **In progress** · **Implemented** · **Verified**

## Phase 0 — Foundation
- [x] Confirm repository separation and target marketplace.
- [x] Record zero-paid-cost and quality principles.
- [x] Research current Agensi packaging and security constraints.
- [x] Identify direct marketplace competitors and product differentiation.
- [ ] Complete initial architecture review and freeze MVP acceptance criteria.

## Phase 1 — Core subtitle engine
- [ ] Implement a self-contained SRT/WebVTT parser and writer.
- [ ] Preserve Unicode text, cue ordering, and supported WebVTT metadata.
- [ ] Validate timestamps, malformed cues, duplicate cues, overlaps, empty text, and sequence integrity.
- [ ] Implement deterministic timecode operations: offset, rate scale, clipping, and safe reindexing.
- [ ] Add language-aware reading-speed and line-layout profiles; do not apply English limits blindly to every language.
- [ ] Create machine-readable JSON and human-readable Markdown audit reports.
- [ ] Add regression fixtures for malformed, mixed-encoding, large, and adversarial input files.

## Phase 2 — Agent localization workflow
- [ ] Design a stable cue-ID exchange format for translation batches.
- [ ] Extract source cues with limited neighboring context for the agent.
- [ ] Apply user-provided glossary, character names, terminology, tone, and locale guidance.
- [ ] Re-import translated cues and reject missing, duplicate, reordered, or altered IDs.
- [ ] Verify that timing and structural metadata remain unchanged unless the user requests edits.
- [ ] Add a bilingual review report for untranslated text, glossary mismatches, placeholders, and cue-count differences.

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
- [ ] Create focused SKILL.md files for localization, QA, timing/format, and optional transcription.
- [ ] Keep each script self-contained; target less than 20 KB of logic per script.
- [ ] Use only text/code files accepted by Agensi; no bundled binaries or dependency directories.
- [ ] Validate frontmatter, archive structure, file count, ZIP size, dependency declarations, and security-sensitive patterns.
- [ ] Test with a real compatible agent before submission.
- [ ] Prepare accurate listing copy, usage examples, permission disclosures, and limitations.

## Phase 6 — Release readiness
- [ ] Run unit, integration, round-trip, cross-platform, and security tests.
- [ ] Review all paths, subprocess calls, external URLs, environment-variable use, and file-write behavior.
- [ ] Confirm every claimed feature exists and has tests.
- [ ] Recheck current Agensi terms, packaging, pricing guidance, and competing listings.
- [ ] Submit only after the package and listing have passed the internal release checklist.

## Release gate

A phase is not complete because its files exist. It is complete only when its acceptance criteria are implemented, tested, reviewed, and documented.
