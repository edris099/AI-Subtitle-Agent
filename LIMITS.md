# Runtime and packaging limits

Last reviewed: 2027-01-01

The defaults below protect memory, disk and CPU on unknown Agent runtimes. Version 0.2.1 contains 20 standalone scripts. They are not user-personalization restrictions. Explicit opt-outs are available where removing a local cap is safe to expose. The connected Agent may still impose its own execution limits.

## Explicit opt-outs

Pass `--no-safety-limits` **before the subcommand** for these standalone tools:

- `subtitle_localize.py`: input bytes, cue count and translation-report size.
- `subtitle_qc.py`, `subtitle_collision.py`, `subtitle_glossary.py`, `subtitle_style.py`: input bytes and cue count; collision analysis also disables the active-cue cap.
- `subtitle_engine_compare.py`: input/metadata bytes, cue count, pair checks, detail count, preview length and report size.
- `subtitle_glossary_store.py`, `subtitle_character_store.py`, `subtitle_preferences.py`: file-size and record/alias/profile counts.
- `subtitle_batch.py`: manifest bytes, file count and captured diagnostic bytes.

For the other utilities, use their explicit zero-valued overrides:

- `subtitle_delivery.py`: `--max-input-bytes 0 --max-cues 0 --max-patch-bytes 0 --max-diagnostic-bytes 0`; `--timeout 0` disables its inner FFmpeg timeout.
- `subtitle_edit.py`: `--max-input-bytes 0 --max-cues 0 --max-patch-bytes 0`.
- `transcript_to_subtitle.py`: `--max-input-bytes 0 --max-segments 0`.
- `subtitle_project.py`: root-level `--no-safety-limits` disables the selected character-database byte/record caps; `--max-file-bytes 0` separately disables the project-file cap.
- `subtitle_project.py`: `--max-file-bytes 0`.
- `subtitle_job_report.py`: `--max-stage-bytes 0`.
- `subtitle_reprocess.py`: `--max-file-bytes 0`.
- `media_pipeline.py`: `--max-duration 0 --max-chunks 0 --timeout 0`.
- `media_analysis.py`: `--max-duration 0`.
- `media_enhance.py`: `--timeout 0`.
- `subtitle_batch.py`: `--job-timeout 0 --ffmpeg-timeout 0` disables per-file and FFmpeg timeouts; `--no-safety-limits` separately disables local data caps.

These switches do **not** disable schema validation, timestamp validation, path restrictions, symlink rejection, source-file protection, or no-overwrite behavior. Disabling caps can cause high memory use, long runtimes or disk exhaustion; use it only when explicitly requested and report that it was enabled. An outer Agent timeout or quota can still stop the job.

## Remaining fixed constraints

- Each standalone Python script must remain below 20,000 UTF-8 bytes, with at least 100 bytes of headroom for the packager.
- The Skill ZIP must remain below 50 MiB and contain no more than 100 files.
- The packager validates the script list, metadata, checksums and ZIP integrity before publishing an artifact.
- Some report presentation fields remain intentionally concise (for example, selected evidence excerpts); these are not processing limits.

Do not bypass packaging constraints or weaken path/overwrite protections to process a larger input. If a script approaches its size limit, refactor it without importing sibling scripts; every script must remain independently executable.
