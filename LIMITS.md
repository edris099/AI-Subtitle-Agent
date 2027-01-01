# Resource and input limits

Last reviewed: 2027-01-01

## Hardware selection is not tied to the creator's computer

The local ASR pipeline uses CTranslate2 device=auto and compute_type=auto by default. CPU threads default to library-managed sizing (--cpu-threads 0). Explicit CPU/CUDA/MPS selection is available, but MPS is experimental and must be selected deliberately. No specific GPU model or creator-device specification is imposed on all users.

A Skill cannot override limits imposed by the connected Agent host: execution time, memory, disk quota, shell permissions, file access, model cache, or output delivery. These differ between Agent providers and deployment plans. A package/module presence check is not proof that the model weights exist or that inference fits.

## Configurable workload limits

| Component | Default | Override |
|---|---:|---|
| media_pipeline.py media duration | 21,600 seconds (6 h) | --max-duration 0 disables the pipeline duration cap |
| media_pipeline.py chunk count | 1,000 | --max-chunks 0 disables the chunk-count cap |
| media_pipeline.py chunk size | 300 seconds | Any finite positive --chunk-seconds; --overlap-seconds must be finite, non-negative and smaller than chunk size |
| media_pipeline.py FFmpeg timeout | 900 seconds | Any finite non-negative --ffmpeg-timeout; 0 disables the inner timeout. The outer Agent may still stop the job. |
| media_pipeline.py CPU threads | auto/library-managed | --cpu-threads 0 or an explicit supported count |
| media_analysis.py analysis duration | 1,800 seconds (30 min) | --max-duration 0 analyses the full selected input |
| media_analysis.py OCR frame count | 30 frames | --max-frames |
| media_analysis.py scene candidate count | 500 | --max-scenes |
| subtitle_delivery.py subtitle input | 100 MiB | --max-input-bytes 0 disables the byte cap |
| subtitle_delivery.py cue count | 250,000 | --max-cues 0 disables the cue cap |
| subtitle_delivery.py JSON patch | 5 MiB | `edit --max-patch-bytes 0` disables the byte cap |
| subtitle_edit.py JSON review patch | 5 MiB | `apply --max-patch-bytes 0` disables the byte cap |
| subtitle_delivery.py FFmpeg timeout | 3,600 seconds | `--timeout 0` disables the inner timeout; the outer Agent may still stop the job |
| subtitle_project.py project JSON | 10 MiB | `--max-file-bytes 0` disables the file cap |
| subtitle_job_report.py each stage report | 20 MiB | --max-stage-bytes 0 disables the per-report cap |
| media_event_detect.py audio window count | 10,000 windows | `--max-windows 0` disables the local window cap; Agent quotas still apply |
| media_event_detect.py duration | 21,600 seconds | `--max-duration 0` analyzes the full prepared audio |
| media_visual_review.py duration | 1,800 seconds | `--max-duration 0` selects through video end |
| media_visual_review.py frame count | 30 | `--max-frames 0` removes the script frame cap; use caution with long videos |
| media_visual_review.py FFmpeg/FFprobe timeout | 900 seconds per command | `--ffmpeg-timeout 0` disables the inner timeout |
| subtitle_visibility_map.py JSON | 2 MiB per map and selected A24/speaker map | `--max-file-bytes 0` disables the map limit; `--max-character-file-bytes 0` disables the character/speaker-map file cap |
| subtitle_coverage_audit.py input JSON/SRT/VTT | 50 MiB per input | `--max-bytes 0` disables the byte cap |
| subtitle_coverage_audit.py cue/segment count | 250,000 | `--max-segments 0` disables the count cap |
| transcript_to_subtitle.py normalized JSON | 50 MiB | `--max-input-bytes 0` disables the byte cap |
| transcript_to_subtitle.py segment count | 250,000 | `--max-segments 0` disables the count cap |

Disabling a cap can increase memory, disk and execution-time use. The host Agent may still stop the job. It does not make an unsupported model/backend available.

## Fixed safety and complexity bounds

These bounds are not hardware profiles and are not silently adjusted by the creator's machine. Some protect algorithmic complexity or package/diagnostic parsing. Where a user-facing override exists, it is listed below; the remaining fixed limits are explicit release debt, not requirements imposed by the creator's hardware. The outer Agent may enforce separate execution, memory and storage quotas.

| Component | Default limits | Explicit override |
|---|---|---|
| subtitle_localize.py | 20 MiB input/report; 100,000 cues | global `--no-safety-limits` disables both |
| subtitle_qc.py | 20 MiB input; 100,000 cues | global `--no-safety-limits` |
| subtitle_collision.py | 20 MiB input; 100,000 cues; 200 active cues | global `--no-safety-limits` |
| subtitle_glossary.py | 20 MiB input; 100,000 cues | global `--no-safety-limits` |
| subtitle_style.py | 20 MiB input; 100,000 cues | global `--no-safety-limits` |
| subtitle_engine_compare.py | 20 MiB inputs; 64 KiB metadata; 20,000 cues; 250,000 pair checks; 1,000 detail records; 10 MiB report | global `--no-safety-limits` |
| subtitle_glossary_store.py | 2 MiB file; 500 terms; 20 aliases/term | global `--no-safety-limits` |
| subtitle_character_store.py | 2 MiB file; 300 records; 20 aliases/record; 12 language names/character | global `--no-safety-limits` |
| subtitle_preferences.py | 1 MiB file; 500 project profiles | global `--no-safety-limits` |
| subtitle_batch.py | 50 MiB manifest; 10,000 files; 2 MB child diagnostics | global `--no-safety-limits` or individual byte/file options |
| agensi_runtime_probe.py | 1 MiB combined subprocess diagnostic output | Fixed in this release; bounds untrusted subprocess output |

`--no-safety-limits` is a buyer-controlled opt-out for processing-size/count/diagnostic caps. It does **not** disable path validation, symlink rejection, source/output separation, no-overwrite rules, JSON/schema validation, finite timestamp checks, or the hosting Agent's own memory/time quotas. Place the flag before the subcommand (for example `python subtitle_qc.py --no-safety-limits audit input.srt`).

## Important distinctions

- Cue readability settings such as CPL, CPS, line count and cue duration are editorial defaults, not hard hardware requirements.
- A default sample interval or frame count affects analysis coverage and must be reported. OCR is sampling, not continuous text tracking.
- An installed package does not prove that its model files are locally available.
- A local model being loadable does not prove it is accurate for anime, Japanese dialogue, overlapping voices, music, Persian translation or RTL rendering.
- Paid hosted processing, network media transfer, package installation and model downloads are not automatic fallbacks.


## 0.2.1 additional workflow controls

| Component | Default | Override / behavior |
|---|---:|---|
| subtitle_batch.py manifest | 50 MiB; 10,000 file records | `--max-manifest-bytes 0` and `--max-files 0` disable the corresponding metadata caps; this does not make jobs parallel or add mid-file checkpoints |
| subtitle_speaker_map.py map JSON | 2 MiB; selected A24 DB 2 MiB / 300 characters | `--max-file-bytes 0`, `--max-character-file-bytes 0`, and `--max-characters 0` disable the respective caps |
| subtitle_batch.py per-file timeout | No wrapper timeout (0) | --job-timeout in seconds; zero disables this wrapper timeout, but the Agent host may still stop execution |
| subtitle_reprocess.py time range | No fixed range ceiling | --start and --end must be finite, positive-order values inside the selected media duration |
| media_enhance.py timeout | No wrapper timeout (0) | --timeout; zero disables the subprocess timeout, subject to outer Agent execution limits |
| media_enhance.py denoise strength | 12 dB reduction; -50 dB floor | --noise-reduction and --noise-floor tune FFmpeg afftdn; high reduction can damage speech |
| subtitle_edit.py input bytes | 20 MiB | --max-input-bytes 0 disables the local byte cap |
| subtitle_edit.py cue count | 100,000 | `--max-cues 0` disables the local cue cap |

The batch manifest contains absolute file paths, script/model/output locations and SHA-256 fingerprints. Its default byte/file-record caps are configurable or can be disabled explicitly. Treat it as private. Resume requires the user to re-select the exact same inputs in the original order; changed or missing files are skipped. Batch processing checkpoints after each file, not each chunk. Target-range transcription writes a separate output and does not alter/merge the original full subtitle. afftdn is conventional FFmpeg filtering, not model-based speech/music separation.


## Product and platform limits

The 20,000-byte per-script ceiling and 50 MB package ceiling are Agensi packaging constraints, not requirements derived from the creator's laptop. Agensi also applies package file-count, text-size and file-type checks. A standalone script must contain its own implementation because the agent writes and runs each script as a temporary file; it must not rely on importing a sibling file from the ZIP. These are platform constraints and cannot be removed by the Skill. They are checked by the package builder and CI.


## Configurable vs. fixed safeguards

The defaults are workload safeguards, not buyer profiles. Where disabling is reasonable, `0` or the global opt-out is explicit. Fixed bounds remain only where needed for untrusted diagnostic output or schema integrity, or where the script does not yet expose an override; these are documented release debt, not hardware assumptions. The media/Agent host's own maximum runtime, memory and file-delivery limits remain outside the Skill's control.

The project context store's selected character database currently uses a fixed 2 MiB / 300-record validation bound. The standalone character database uses a 2 MiB / 300-record schema limit. These are not creator-machine settings; exposing a larger portable schema is separate release work and should include boundary tests.


## 0.2.1 explicit opt-out behavior

The following tools accept `--no-safety-limits` before their subcommand: `subtitle_localize.py`, `subtitle_qc.py`, `subtitle_collision.py`, `subtitle_glossary.py`, `subtitle_style.py`, `subtitle_engine_compare.py`, `subtitle_glossary_store.py`, `subtitle_character_store.py`, `subtitle_preferences.py`, and `subtitle_batch.py`. They disable only documented workload caps; path validation, symlink rejection, source/output separation, no-overwrite rules, schema validation and timestamp checks remain active.


## media_separate.py local-model constraints

`media_separate.py` has no script-level audio duration, source-byte, or stem-count cap. It requires the user-selected local Demucs repository to already contain the requested model; the wrapper has no remote fallback and does not download weights. Processing time and memory are determined by the model, selected CPU/CUDA device, segment length, shifts, overlap, and the connected Agent's host quotas. For memory-constrained devices, choose CPU or a shorter `--segment` where supported, reduce `--shifts`, or do not run the operation. These settings affect output quality; compare artifacts against the original. This tool does not guarantee speech/effect isolation.

The speaker map stores per-recording diarization labels and human-approved character associations. Its evidence field must use subtitle cue/frame references, not absolute local media paths. Keep the file private: it is created with mode 0600 on POSIX systems; Windows access follows the host's user/ACL policy. Batch manifests also use owner-only POSIX mode 0600 because they contain absolute selected paths.


## 26-script multimodal review limits

`media_event_detect.py` uses fixed 16 kHz mono preparation and model-defined window length/hop. Its event score is a generic model output, not calibrated probability or anime-specific classification. `media_visual_review.py` samples at selected intervals or subtitle cue midpoints; its generic character model only proposes bounding boxes. Output directories are created with owner-only POSIX mode 0700; Windows access follows the host's user/ACL policy. Audio-event and transcript-coverage JSON reports use owner-only POSIX mode 0600. `subtitle_visibility_map.py` stores cue/frame review decisions in owner-only files and requires speaker-map recording/series equality. These controls protect user data; they do not imply model quality or guarantee an Agent host will accept an arbitrarily large job.
