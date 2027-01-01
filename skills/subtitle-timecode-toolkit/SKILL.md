---
name: Subtitle Timing and Format Toolkit
description: Safely convert SRT and WebVTT subtitles and adjust timing with explicit offsets or rate scaling.
summary: Deterministic local subtitle timecode tools that preserve sources and report unsupported metadata loss.
version: 0.2.1
tags:
  - subtitles
  - video
  - productivity
keywords:
  - SRT to VTT
  - VTT to SRT
  - subtitle synchronization
  - subtitle time shift
  - subtitle retiming
  - subtitle conversion
use_cases:
  - Shift cues forward or backward by a known offset.
  - Scale subtitle timing relative to a chosen anchor.
  - Convert SRT and WebVTT while receiving metadata-loss warnings.
---

# Subtitle Timing and Format Toolkit

Use this skill for deterministic timing and supported-format operations on user-selected files. This release supports only SRT and WebVTT.

## Safety

- Confirm the operation, numeric parameters, and output path.
- Never overwrite the source. Use --force only after explicit approval to replace an existing output.
- Never infer a synchronization offset; ask for the known offset or evidence.
- Do not delete cues automatically. Stop if a shift creates negative timestamps or scaling creates invalid ranges.
- Explain when the target format cannot represent WebVTT metadata, cue IDs/settings, or NOTE/STYLE/REGION blocks.

## Run

Fetch scripts/subtitle_qc.py from the pack's file index. Agensi supplies the exact script as a temporary file. Do not assume a persistent unpacked scripts folder, retype/modify the script, or import a sibling helper. For local tests, prefix commands with python scripts/subtitle_qc.py.

Convert SRT to VTT:

convert "input.srt" --to vtt --out "output.vtt"

Convert VTT to SRT:

convert "input.vtt" --to srt --out "output.srt"

Shift all cues by a fixed offset:

shift "input.srt" --offset 1.25 --out "shifted.srt"

A negative offset moves cues earlier. The tool rejects any operation that creates a negative start time.

Scale time relative to an anchor:

scale "input.srt" --factor 1.02 --anchor 0 --out "retimed.srt"

A factor above 1 increases distance from the anchor; a factor below 1 reduces it. Confirm the anchor and factor with the user.

## Style preservation and WebVTT profiles

Use `scripts/subtitle_style.py` to inspect or apply supported presentation metadata:

    inspect INPUT.vtt --report style-report.json
    apply INPUT.vtt --profile standard --out styled.vtt --report style-report.json

Available profiles are `standard`, `high-contrast`, and `compact`. The tool preserves existing custom STYLE/REGION blocks, cue identifiers/settings and inline markup; it replaces only its own previous managed profile block and fills only missing cue settings. Applying a profile creates a new file and must follow the user's style selection. SRT inline tags are preserved, but global fonts, colors and positioning cannot be embedded in standard SRT. Player rendering and available fonts must be tested separately.

## After the operation

Run Subtitle QA Inspector on the output. Report operation, input/output format, cue count, and conversion warnings. Never claim an offset is acoustically correct unless verified against actual audio/video.


## Optional video delivery and selected-range repair

For requested ASS styling, dubbing worksheets, subtitle-track mux, hard-burn or short preview, fetch \`scripts/subtitle_delivery.py\` and follow its exact CLI. Output is always a new media file; burn-in requires FFmpeg libass and installed fonts and re-encodes video.

For a requested audio/time segment retry, fetch \`scripts/subtitle_reprocess.py\` together with \`scripts/media_pipeline.py\`. Use the explicitly selected start/end times and output directory. The tool writes a separate subtitle with timestamps rebased to the original source timeline; do not merge it into the full subtitle without review.


For delivery, `subtitle_delivery.py` exposes `--max-patch-bytes 0` and `--max-diagnostic-bytes 0` for explicit user-requested removal of local patch/diagnostic caps; `--timeout 0` disables its inner FFmpeg timeout.