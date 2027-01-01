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
| subtitle_delivery.py JSON patch | 5 MiB | --max-patch-bytes 0 disables the patch-size cap |
| subtitle_edit.py JSON review patch | 5 MiB | --max-patch-bytes 0 disables the patch-size cap |
| subtitle_delivery.py FFmpeg timeout | 3,600 seconds | --timeout 0 disables the inner timeout; the outer Agent may still stop the job |
| subtitle_project.py project JSON | 10 MiB | --max-file-bytes 0 disables the file cap |
| subtitle_glossary_store.py | 2 MiB; 500 terms; 20 aliases per term | --max-file-bytes 0, --max-entries 0, and --max-aliases 0 disable the JSON, term-count and alias-count caps |
| subtitle_character_store.py | 2 MiB; 300 characters; 20 aliases per language; 12 languages per character | --max-file-bytes 0, --max-characters 0, --max-aliases 0, and --max-languages 0 disable the JSON and record-count caps |
| subtitle_preferences.py | 1 MiB; 500 project profiles | --max-file-bytes 0 and --max-projects 0 disable the JSON and project-override caps |
| subtitle_speaker_map.py JSON | 2 MiB | --max-file-bytes 0 disables the file-size cap |
| subtitle_job_report.py each stage report | 20 MiB | --max-stage-bytes 0 disables the per-report cap |
| transcript_to_subtitle.py normalized JSON | 50 MiB | --max-input-bytes 0 disables the byte cap |
| transcript_to_subtitle.py segment count | 250,000 | --max-segments 0 disables the count cap |

Disabling a cap can increase memory, disk and execution-time use. The host Agent may still stop the job. It does not make an unsupported model/backend available.

## Fixed safety and complexity bounds

These remaining fixed limits protect parser complexity, memory use and diagnostic output; they are not model, plan or creator-hardware restrictions. The glossary, character and preference stores now expose explicit per-command `--max-... 0` overrides for their file/count caps. Parsing and algorithmic-complexity caps remain bounded by default to prevent untrusted inputs from exhausting memory or CPU; any further override must be explicit and covered by regression tests. The outer Agent may enforce separate execution, memory and storage quotas.

| Component | Current fixed bound |
|---|---|
| subtitle_localize.py | 20 MiB input/report; 100,000 cues |
| subtitle_qc.py | 20 MiB input; 100,000 cues |
| subtitle_collision.py | 20 MiB input; 100,000 cues; 200 simultaneously active cues |
| subtitle_glossary.py | 20 MiB input; 100,000 cues |
| subtitle_style.py | 20 MiB input; 100,000 cues |
| subtitle_engine_compare.py | 20 MiB each subtitle input; 64 KiB metadata; 20,000 cues; 250,000 pair checks; 1,000 detail records; 10 MiB report |
| agensi_runtime_probe.py | 1 MiB combined subprocess diagnostic output |

When a fixed bound blocks a legitimate workload, the agent must name the exact bound and stop; it must not silently truncate or fabricate completion. Raising/removing these bounds is a future implementation task that must preserve complexity and memory protections and add boundary tests.

## Important distinctions

- Cue readability settings such as CPL, CPS, line count and cue duration are editorial defaults, not hard hardware requirements.
- A default sample interval or frame count affects analysis coverage and must be reported. OCR is sampling, not continuous text tracking.
- An installed package does not prove that its model files are locally available.
- A local model being loadable does not prove it is accurate for anime, Japanese dialogue, overlapping voices, music, Persian translation or RTL rendering.
- Paid hosted processing, network media transfer, package installation and model downloads are not automatic fallbacks.


## 0.2.0 additional workflow controls

| Component | Default | Override / behavior |
|---|---:|---|
| subtitle_batch.py manifest | 50 MiB; 10,000 file records | Manifest size/count bounds protect resume metadata; batch is sequential and one interrupted file restarts from the beginning |
| subtitle_batch.py per-file timeout | No wrapper timeout (0) | --job-timeout in seconds; zero disables this wrapper timeout, but the Agent host may still stop execution |
| subtitle_reprocess.py time range | No fixed range ceiling | --start and --end must be finite, positive-order values inside the selected media duration |
| media_enhance.py timeout | No wrapper timeout (0) | --timeout; zero disables the subprocess timeout, subject to outer Agent execution limits |
| media_enhance.py denoise strength | 12 dB reduction; -50 dB floor | --noise-reduction and --noise-floor tune FFmpeg afftdn; high reduction can damage speech |
| subtitle_edit.py input bytes | 20 MiB | --max-input-bytes 0 disables the local byte cap |
| subtitle_edit.py cue count | 100,000 | --max-cues 0 disables the local cue cap |

The batch manifest contains absolute file paths, script/model/output locations and SHA-256 fingerprints. Treat it as private. Resume requires the user to re-select the exact same inputs in the original order; changed or missing files are skipped. Batch processing checkpoints after each file, not each chunk. Target-range transcription writes a separate output and does not alter/merge the original full subtitle. afftdn is conventional FFmpeg filtering, not model-based speech/music separation.


## Product and platform limits

The 20,000-byte per-script ceiling and 50 MB package ceiling are Agensi packaging constraints, not requirements derived from the creator's laptop. Agensi also applies package file-count, text-size and file-type checks. A standalone script must contain its own implementation because the agent writes and runs each script as a temporary file; it must not rely on importing a sibling file from the ZIP. These are platform constraints and cannot be removed by the Skill. They are checked by the package builder and CI.
