# Resource limits and explicit overrides

The scripts use conservative defaults to prevent accidental memory, CPU and disk exhaustion. These are **script-level safety caps**, not model, subscription or hardware compatibility restrictions. Where supported, a user can raise a cap or set it to `0` to disable that cap.

## Global opt-out

The following scripts accept `--no-safety-limits` **before the subcommand** (or before positional inputs for single-command scripts):

- `subtitle_localize.py`, `subtitle_qc.py`, `subtitle_collision.py`, `subtitle_glossary.py`, `subtitle_style.py`, `subtitle_engine_compare.py`
- `subtitle_batch.py` — disables manifest-size, file-count and per-file diagnostic-output caps. The choice is recorded in the manifest; use the same flag when resuming.
- `agensi_runtime_probe.py` — disables the combined stdout/stderr cap for each diagnostic command.
- `media_analysis.py` — disables command-output, duration, frame and scene caps.
- `subtitle_glossary_store.py`, `subtitle_character_store.py`, `subtitle_preferences.py` — disables their JSON-size and record-count caps.

The global flag is explicit and opt-in. It does not disable subtitle-format validation, path safety, source-hash checks, review requirements or output-overwrite protections.

## Per-command overrides

For these commands, the listed `--max-...` value can be set to `0` to disable that specific cap. Other caps remain active.

| Script | Default cap | Override |
|---|---:|---|
| `media_pipeline.py` | 6-hour media duration; 1,000 chunks; 900-second FFmpeg timeout | `--max-duration 0 --max-chunks 0 --ffmpeg-timeout 0` |
| `media_analysis.py` | 30-minute duration; 2 MiB diagnostics; 30 frames; 500 scenes | `--no-safety-limits` |
| `media_event_detect.py` | 6-hour audio duration; 10,000 windows; 900-second FFmpeg timeout | `--max-duration 0 --max-windows 0 --ffmpeg-timeout 0` |
| `media_visual_review.py` | 30-minute duration; 30 frames; 900-second FFmpeg/FFprobe timeout | `--max-duration 0 --max-frames 0 --ffmpeg-timeout 0` |
| `media_diarize.py` | 6-hour audio duration; 900-second FFmpeg/FFprobe timeout | `--max-duration 0 --timeout 0` |
| `subtitle_coverage_audit.py` | 50 MiB per input; 250,000 reference segments / subtitle cues | `--max-bytes 0 --max-segments 0` |
| `subtitle_visibility_map.py` | 2 MiB JSON maps; 300 approved characters | `--max-file-bytes 0 --max-character-file-bytes 0 --max-characters 0` |
| `subtitle_reprocess.py` | 6-hour range; 1,000 chunks; 900-second FFmpeg timeout; job timeout defaults to unlimited | `--max-duration 0 --max-chunks 0 --ffmpeg-timeout 0 --job-timeout 0` |
| `subtitle_batch.py` | 6-hour media duration; 1,000 chunks; 900-second FFmpeg timeout; 50 MiB manifest; 10,000 files; 2 MiB diagnostics per file | `--max-duration 0 --max-chunks 0 --ffmpeg-timeout 0 --max-manifest-bytes 0 --max-files 0 --max-diagnostic-bytes 0` |
| `agensi_runtime_probe.py` | 1 MiB combined stdout/stderr per command | `--max-output-bytes 0` |
| `subtitle_edit.py` | 20 MiB input; 100,000 cues; 5 MiB patch | `--max-input-bytes 0 --max-cues 0 --max-patch-bytes 0` |
| `subtitle_delivery.py` | 100 MiB input; 250,000 cues; 5 MiB patch; 1-hour FFmpeg timeout | `--max-input-bytes 0 --max-cues 0 --max-patch-bytes 0 --timeout 0` (timeout 0 disables the child-process timeout) |
| `subtitle_project.py` | 10 MiB project JSON; 2 MiB A24 database; 300 characters | `--max-file-bytes 0 --max-character-file-bytes 0 --max-characters 0` |
| `subtitle_speaker_map.py` | 2 MiB speaker map and A24 database; 300 characters | `--max-file-bytes 0 --max-character-file-bytes 0 --max-characters 0` |
| `subtitle_job_report.py` | 2 MiB per stage report | `--max-stage-bytes 0` |
| `transcript_to_subtitle.py` | 50 MiB input; 250,000 segments | `--max-input-bytes 0 --max-segments 0` |
| `subtitle_glossary.py` | 20 MiB input; 100,000 cues; 500 entries; 20 aliases; 200 characters per term | `--no-safety-limits` |
| `subtitle_glossary_store.py` | 2 MiB JSON; 500 terms; 20 aliases per term | `--max-file-bytes 0 --max-entries 0 --max-aliases 0` |
| `subtitle_character_store.py` | 2 MiB JSON; 300 characters; 20 aliases per name; 12 languages per character | `--max-file-bytes 0 --max-characters 0 --max-aliases 0 --max-languages 0` |
| `subtitle_preferences.py` | 1 MiB JSON; 500 project overrides | `--max-file-bytes 0 --max-projects 0` |

## Remaining execution boundaries

The outer Agensi agent/runtime, operating system and external providers may still enforce their own execution-time, memory, storage, upload, rate and concurrency quotas. Script-level opt-outs cannot override those host limits. Disabling caps on very large or untrusted media can exhaust memory, CPU or disk, produce very long runtimes, or trigger host termination. Use an unlimited mode only when the buyer explicitly requests it and the selected runtime has sufficient resources.

`media_enhance.py` defaults to no child-process timeout (`--timeout 0`); the subtitle-delivery FFmpeg actions default to one hour and now accept `--timeout 0` to disable that timer. `media_pipeline.py`, `media_event_detect.py`, `media_visual_review.py`, `subtitle_batch.py` and `subtitle_reprocess.py` have independent FFmpeg timeouts that also accept zero. These are explicit workload controls, not security bypasses.

The defaults should not be silently raised based on assumptions about the buyer's hardware. If a workload hits a cap, report the exact cap and offer the documented opt-out or a bounded/chunked alternative.
