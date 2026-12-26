# Architecture

## Design constraint: Agensi execution model

Agensi delivers text files to the buyer's agent. When a script is used, the agent writes that script unchanged to a temporary file, runs it in the buyer's session, and removes it afterward. A script must not rely on importing a sibling module from the ZIP. Each packaged script is therefore a standalone program with its own small parser/logic or uses only standard-library facilities. Agensi recommends keeping the logic in each script below 20 KB.

The package must not include executables, compiled binaries, model weights, dependency folders, or a Python virtual environment. Dependencies, if any, are declared rather than vendored.

## Three-layer model

### 1. Agent orchestration layer
The SKILL.md instructions guide the agent through:
- understanding the requested task and confirming source/target language and output requirements;
- asking before installation, model downloads, overwrite, or destructive changes;
- selecting the appropriate workflow;
- reading source and reference material only with the user's authorization;
- translating cue text itself with the agent's available model;
- passing structured cue data to deterministic scripts;
- reporting uncertainty, skipped cues, warnings, and output paths.

The agent must not invent that a script performed work it did not perform.

### 2. Deterministic script layer
Small, self-contained command-line scripts perform mechanical operations:
- parse and serialize SRT/WebVTT;
- check timestamp and cue integrity;
- calculate reading speed and layout metrics;
- produce dry-run repair plans;
- shift/scale/clip timecodes;
- create translation batches and validate translated cue IDs;
- write reports and output files without silently replacing sources.

Each script must work independently when copied to a temporary file. No runtime import from another package script is permitted. Shared constants or schemas may be embedded in the relevant script or supplied through an explicit user data file.

### 3. Optional local transcription layer
A separate optional script may use a locally installed FFmpeg/FFprobe and Faster-Whisper runtime. It must:
- detect missing prerequisites and explain them;
- never install packages or download model weights automatically;
- request consent before any download or installation;
- keep media processing local and never upload the recording;
- write outputs to an explicit destination and never replace the source media.

This layer is optional: the localization, QA, and timing workflows must remain useful without it.

## Planned skill pack

The current product concept is a coherent pack of focused skills rather than one oversized instruction file:

1. **Subtitle Localization** — context-aware agent translation with cue-ID integrity, glossary guidance, style instructions, and timing preservation.
2. **Subtitle Glossary and Timing Integrity Auditor** — deterministic terminology mapping checks, cue-count validation, and source/target timestamp comparison.
3. **Subtitle QA Inspector** — structural, timing, reading-speed, line-layout, and localization-integrity auditing.
4. **Subtitle Timing & Format Toolkit** — SRT/VTT conversion and deterministic timing operations.
5. **Local Video Transcriber (optional)** — local transcription where buyer prerequisites exist.

Exact marketplace names and pack composition are provisional until the listing availability and buyer journey are checked.

## Data flow: localization

1. Parse the source subtitle file.
2. Create stable IDs independent of visible SRT cue numbers.
3. Export small JSON batches containing ID, source text, and limited neighboring context.
4. The agent translates text only, applying the user's glossary and locale profile.
5. Validate every returned ID, cue count, and translation field.
6. Reattach the original timestamps and supported metadata.
7. Run QA and produce a bilingual report.
8. Save a new output file; preserve the source.

## Data flow: glossary integrity audit

1. Parse the source and translated subtitle files independently.
2. Validate the user-supplied glossary schema and target-language declaration.
3. Compare cue counts and timestamps by cue order.
4. For source cues containing a required source term, check for the mapped target term in the corresponding translated cue.
5. Emit structured warnings for missing terms and errors for cue-count or timing changes. Do not edit either input.

The glossary checker uses deterministic text matching; it cannot judge semantic equivalence, grammatical inflection, or whether a translation sounds natural.

## Data flow: quality audit and repair

1. Read only the explicitly selected subtitle file(s).
2. Parse into normalized cue records.
3. Run deterministic checks using a selected language/locale profile.
4. Produce a report with severity, cue IDs, measured values, and suggested actions.
5. In dry-run mode, do not modify any file.
6. Apply only user-approved repairs to a new output path.
7. Re-parse and re-audit the result.

## Data flow: timing

Time operations must be explicit and deterministic. A shift adds a constant offset. A scale changes both start and end relative to a user-selected anchor. Clipping and cue deletion require explicit limits and must be reported. The tool must reject negative, non-finite, inverted, or overflowing timestamps.

## Format scope

- **MVP:** SRT and WebVTT.
- **Later:** ASS/SSA after style/event preservation and round-trip tests are defined.
- Unknown or unsupported metadata must be preserved where possible or reported; never silently claim lossless conversion when the target format cannot represent the source metadata.

## Portability

Core scripts should use Python's standard library. Optional local transcription may require external tools. No paid endpoint is part of the core architecture. Translation quality depends on the selected agent model and the user's instructions, not on a hidden translation API.
