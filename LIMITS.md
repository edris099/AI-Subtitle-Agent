# Resource and input limits

Last reviewed: 2026-12-31

## Hardware selection is not tied to the creator's computer

The local ASR pipeline uses CTranslate2 device=auto and compute_type=auto by default. CPU threads default to library-managed sizing (--cpu-threads 0). Explicit CPU/CUDA/MPS selection is available, but MPS is experimental and must be selected deliberately. No specific GPU model or creator-device specification is imposed on all users.

A Skill cannot override limits imposed by the connected Agent host: execution time, memory, disk quota, shell permissions, file access, model cache, or output delivery. These differ between Agent providers and deployment plans. A package/module presence check is not proof that the model weights exist or that inference fits.

## Configurable workload limits

| Component | Default | Override |
|---|---:|---|
| media_pipeline.py media duration | 21,600 seconds (6 h) | --max-duration 0 disables the pipeline duration cap |
| media_pipeline.py chunk count | 1,000 | --max-chunks 0 disables the chunk-count cap |
| media_pipeline.py chunk size | 300 seconds | --chunk-seconds from 30 to 1,800 seconds |
| media_pipeline.py FFmpeg timeout | 900 seconds | --ffmpeg-timeout up to 3,600 seconds |
| media_pipeline.py CPU threads | auto/library-managed | --cpu-threads 0 or an explicit supported count |
| media_analysis.py analysis duration | 1,800 seconds (30 min) | --max-duration 0 analyses the full selected input |
| media_analysis.py OCR frame count | 30 frames | --max-frames |
| media_analysis.py scene candidate count | 500 | --max-scenes |
| subtitle_delivery.py subtitle input | 100 MiB | --max-input-bytes 0 disables the byte cap |
| subtitle_delivery.py cue count | 250,000 | --max-cues 0 disables the cue cap |
| subtitle_project.py project JSON | 10 MiB | --max-file-bytes 0 disables the file cap |
| subtitle_job_report.py each stage report | 20 MiB | --max-stage-bytes 0 disables the per-report cap |

Disabling a cap can increase memory, disk and execution-time use. The host Agent may still stop the job. It does not make an unsupported model/backend available.

## Fixed safety and complexity bounds

These current caps are not hardware profiles and are not silently adjusted by the creator's machine. They are safeguards against oversized text inputs, unbounded matching loops, excessive project payloads and oversized subprocess diagnostics. Some are not yet user-configurable in this release.

| Component | Current fixed bound |
|---|---|
| subtitle_localize.py | 20 MiB input/report; 100,000 cues |
| subtitle_qc.py | 20 MiB input; 100,000 cues |
| subtitle_collision.py | 20 MiB input; 100,000 cues; 200 simultaneously active cues |
| subtitle_glossary.py | 20 MiB input; 100,000 cues |
| subtitle_style.py | 20 MiB input; 100,000 cues |
| subtitle_engine_compare.py | 20 MiB each subtitle input; 64 KiB metadata; 20,000 cues; 250,000 pair checks; 1,000 detail records; 10 MiB report |
| subtitle_glossary_store.py | 2 MiB file; 500 terms; 20 aliases per term |
| subtitle_character_store.py | 2 MiB file; 300 character records; 20 aliases per record; 12 language-name entries per character |
| subtitle_preferences.py | 1 MiB file; 500 project profiles |
| subtitle_delivery.py JSON patch | 5 MiB |
| agensi_runtime_probe.py | 1 MiB combined subprocess diagnostic output |

When a fixed bound blocks a legitimate workload, the agent must name the exact bound and stop; it must not silently truncate or fabricate completion. Raising/removing these bounds is a future implementation task that must preserve complexity and memory protections and add boundary tests.

## Important distinctions

- Cue readability settings such as CPL, CPS, line count and cue duration are editorial defaults, not hard hardware requirements.
- A default sample interval or frame count affects analysis coverage and must be reported. OCR is sampling, not continuous text tracking.
- An installed package does not prove that its model files are locally available.
- A local model being loadable does not prove it is accurate for anime, Japanese dialogue, overlapping voices, music, Persian translation or RTL rendering.
- Paid hosted processing, network media transfer, package installation and model downloads are not automatic fallbacks.
