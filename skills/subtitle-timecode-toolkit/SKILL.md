---
name: Subtitle Timing and Format Toolkit
description: Safely convert SRT and WebVTT subtitles and adjust timing with explicit offsets or rate scaling.
summary: Deterministic local subtitle timecode tools that preserve sources and report unsupported metadata loss.
version: 0.2.0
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


## Optional export and video delivery (A17/A37/A38)

Fetch \`scripts/subtitle_delivery.py\` for separate, user-requested operations:

- \`export-ass INPUT.srt --out OUTPUT.ass\`: basic ASS style export. Only basic bold/italic/underline markup maps; player/font appearance still needs review.
- \`mux VIDEO SUBS --out OUTPUT.mkv\`: adds a separate subtitle track to a new MKV using stream copy.
- \`burn VIDEO SUBS --out OUTPUT.mp4\`: burns subtitles into a new H.264/AAC MP4. Requires FFmpeg with libass and suitable installed fonts; this re-encodes the video.
- \`dubbing-json INPUT.srt --out DUBBING.json\`: creates a timing-preserving dubbing worksheet; it does not generate voice audio or infer speakers.

Every output must be new. Explain rendering, codec, font and runtime limits. Never modify the source video.
