---
name: Subtitle QA Inspector
description: Audit SRT and WebVTT subtitles for structural errors, timing overlaps, reading speed, line length, duplicate cues, and sequence problems.
summary: A local subtitle quality audit with measurable findings and a machine-readable report.
version: 0.2.1
tags:
  - subtitles
  - quality-assurance
  - video
keywords:
  - subtitle quality control
  - SRT validation
  - WebVTT audit
  - reading speed
  - characters per second
  - subtitle timing
use_cases:
  - Check a subtitle file before publishing or client delivery.
  - Find overlapping, out-of-order, empty, duplicated, or malformed cues.
  - Measure layout and reading speed against a user-selected language profile.
---

# Subtitle QA Inspector

Audit only the user's explicitly selected SRT or VTT file. This skill reports deterministic findings; it does not judge the full meaning or naturalness of a translation.

## Before auditing

Ask which language/locale the subtitles target and whether a client, broadcaster, platform, or project standard applies. Do not apply English CPL/CPS thresholds to every language. Without supplied layout limits, run structural checks only.

When supplied, pass thresholds explicitly. The following are examples, not universal defaults:
- --max-cpl 42: maximum characters per line.
- --max-lines 2: maximum visible lines per cue.
- --max-cps 17: maximum characters per second.

## Run

Fetch scripts/subtitle_qc.py from this skill pack's file index. Agensi supplies the exact script as a temporary file. Run the supplied file with:

audit "INPUT.srt" --report "audit-report.json"

Add only user-approved locale limits, for example:

audit "INPUT.srt" --max-cpl 42 --max-lines 2 --max-cps 17 --report "audit-report.json"

Do not assume the ZIP is unpacked into a persistent scripts folder, retype/modify the script, or import a sibling helper. For local repository tests, prefix with python scripts/subtitle_qc.py.

The script reads UTF-8/UTF-16 text with a 20 MB limit and does not modify the source. Warnings return a non-zero status; inspect the JSON report rather than treating every warning as a fatal parse error.

## Checks currently implemented

- empty cue text and missing cue data;
- malformed/inverted timestamps (rejected during parsing);
- non-sequential SRT indexes;
- out-of-order cues and overlaps;
- duplicate WebVTT cue identifiers;
- adjacent repeated cue text;
- optional line count, characters per line, and characters per second;
- warnings for WebVTT metadata or cue settings that SRT cannot represent.

Character metrics count Unicode code points after removing simple markup tags; they do not measure grapheme clusters or rendered pixel width.

## Optional timing repair

First run the separate, read-only collision audit:

    audit INPUT.srt --report collision-audit.json

Exit code 1 means timing conflicts were found; exit code 0 means the configured spacing check is clean. This audit never changes the source subtitle.

Only after the user explicitly approves a repair, fetch and run the standalone `scripts/subtitle_collision.py` unchanged:

    resolve INPUT.srt --out repaired.srt --report collision-report.json

The default policy trims earlier cue end times only when the configured minimum retained duration is met. It never silently moves a later cue. If a safe trim is impossible, it returns a partial status and lists the unresolved conflict. Use `--allow-shift` only after explicit user approval because shifting later cues may reduce synchronization with source audio. The source subtitle is never overwritten; inspect and re-audit the new output.

## Style metadata inspection

For WebVTT styling evidence, fetch and run `scripts/subtitle_style.py` unchanged:

    inspect INPUT.vtt --report style-report.json

The report lists existing STYLE/REGION blocks, cue identifiers/settings, and inline markup. It does not render the subtitle or guarantee target-player compatibility. SRT can report inline markup only; no global style metadata is embedded by this format.

## Repair policy and interpretation

Show cue number/ID, severity, measured value, and suggested action. Do not modify the input automatically. Apply only user-approved repairs through the separate timing toolkit, write to a new path, and re-audit.

A structural pass does not prove linguistic correctness, synchronization to actual audio, accessibility, or full broadcaster compliance. Semantic review requires the source dialogue and a competent reviewer.


## Optional source-locked human cue review

For user-requested cue edits, fetch \`scripts/subtitle_edit.py\`. First run \`prepare INPUT.srt --out review.json\`, then let the user review/edit that JSON. Apply via \`apply INPUT.srt review.json --out reviewed.srt\`. The edit file is bound to the exact source SHA-256 and all cue IDs/order; stale or structurally changed input is rejected. Run the QA audit again on the newly created subtitle. This is a file-based workflow, not a GUI editor.


The root-level `--no-safety-limits` flag disables local input/cue/active-cue caps when explicitly requested; it does not bypass validation or path protections.