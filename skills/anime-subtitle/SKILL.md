---
name: Anime-Subtitle
description: Turn an anime or video file into timestamped subtitles, with optional localization, quality checks and a transparent processing report.
summary: Main entry point for the complete Anime-Subtitle video-to-subtitle workflow.
version: 0.1.1
tags:
  - anime
  - video
  - subtitles
  - transcription
  - localization
keywords:
  - video to SRT
  - anime subtitles
  - timestamped transcription
  - subtitle translation
use_cases:
  - Generate subtitles from a user-provided anime or video file.
  - Localize and quality-check an existing or newly generated subtitle file.
---

# Anime-Subtitle

## Purpose

This is the primary user-facing workflow. The user provides an anime/video file and receives timestamped subtitles (SRT or WebVTT), optional localization, quality findings, and a truthful processing report. Coordinate the work as one job; do not make the user manually combine the supporting Skills.

Use only capabilities actually available in the connected agent. This Skill does not provide or train an AI model.

## Non-negotiable rules

- Preserve the original media. Never overwrite source files or existing subtitle files.
- Keep processing local by default. Do not upload media or use any external network service by default. Do not invoke paid Agensi tools, paid APIs, subscriptions, or paid hosted services; they are outside this project's zero-cost requirement. Any non-paid external processing or media transfer requires advance disclosure of destination, purpose and privacy implications, plus explicit user consent.
- Do not install packages, download model weights, or fetch binaries without separate explicit consent. A missing dependency is a blocker, not permission to install it.
- Do not search the user's folders. Work only with the media attachment or exact local path the user selected.
- Do not assume Python, shell/subprocesses, FFmpeg, FFprobe, Faster-Whisper, model weights, frame access, OCR, or output-file delivery are available.
- Never fabricate dialogue, speaker identity, language, confidence values, timestamps, or successful processing stages. Approximate timestamps must be labeled as approximate and must not be presented as precise ASR output.
- If no supported, permitted speech-to-text route is available, stop before transcription and explain the blocker. Do not return an invented or empty subtitle file as a successful result.

## Workflow

### 1. Understand the request and input

- Optional user preference profile (A30): apply one only when the user explicitly selects/supplies the exact JSON file and asks to use it for this task. Fetch `scripts/subtitle_preferences.py` from the pack, run `validate PROFILE.json`, then `resolve PROFILE.json [--project-id USER-SUPPLIED-SLUG]`. Do not search for profiles, create or update them automatically, or treat them as Agensi persistent memory. Current-turn instructions override the resolved settings.
- Apply only supported fields: language/locale only when localization is requested; tone and non-speech policy as translation guidance; CPL/line/CPS limits to compatible QA tools; WebVTT style profile only through the WebVTT style tool. Report settings that cannot be enforced and do not claim SRT global styling.
- Save or reset a profile only after an explicit user request, using the same temporary script's `set` or `reset` command and a new output path. Never overwrite the selected profile.


- Identify the exact user-provided video/audio attachment or explicitly selected local file. Do not infer a path or inspect unrelated files.
- Unless the user specifies otherwise, use the spoken language as the subtitle language and SRT as the default output.
- Translation/localization is optional. Ask for the target language only when the user requests translation but has not specified it.
- Record the requested output format and any stated style, terminology, or episode context. When a project/series glossary is supplied, keep its file with the project and apply only its explicitly approved terms; do not assume the agent has persistent cross-episode memory. When a character database is supplied, keep that file with the project too; use only human-approved records and exact approved names/aliases. This is reference data, not proof of on-screen identity or speaker identity. Fetch the exact `scripts/subtitle_character_store.py` file from the Skill index, run its temporary copy with `validate CHARACTERS.json`, and use `resolve CHARACTERS.json --language LANG --name NAME` only for exact name checks. A `review_required` result must be sent to human review; do not guess.

### 2. Run a capability preflight

Before attempting local media processing, fetch the exact shared file `scripts/agensi_runtime_probe.py` from this Skill pack and execute it unchanged using the connected agent's documented script runner. Agensi has the connected agent write each fetched script unchanged to a temporary file, execute it, and remove it afterward. Use that normal script-execution flow; do not assume or invent a persistent package path, and do not copy, retype, shorten or edit the script.

Run the base diagnostic first. Then, when exact paths are selected, run `python "<EXACT_TEMPORARY_SCRIPT_PATH>" --media "EXACT_MEDIA_PATH" --model-dir "EXACT_MODEL_DIRECTORY"`; omit either optional argument when that path has not been selected. Never search the user's files or model caches. The model check reports only the presence and byte sizes of `config.json`, `model.bin`, and `tokenizer.json`; it does not read or load weights. The media check reads metadata only; it does not extract audio or transcribe.

Report each relevant result as **available (basic check passed)**, **unavailable**, or **not tested**. Package discovery is not proof that a package imports, and a model directory marked `ready_for_load` is not proof that inference will run.

After the user has selected the exact input file and output directory, fetch the exact shared file `scripts/media_analysis.py` and execute it unchanged. It performs local FFprobe inspection, audio volume/silence assessment, and scene-change candidate extraction. For visual-text analysis, add `--ocr --ocr-languages eng+jpn` only for language packs already installed in Tesseract; the script checks availability and reports missing language data without downloading it. The default sample interval is 10 seconds and the frame limit is 30. Sampling is spread uniformly over the entire analysis window: the effective interval automatically increases when needed to fit the frame cap. `--max-frames` accepts any positive frame count; `--max-duration 0` removes the duration cap, while the default 1,800-second window remains a conservative preflight. The sampling interval may be any finite positive value, scene threshold may span 0–1, and scene candidate count may be any positive integer. Large values can exceed the connected Agent's storage, time or memory budget; report that runtime limitation rather than silently clipping the request. Use `--keep-frames` only when the user requested visual review and the connected agent can inspect the resulting local images; otherwise frames are removed after OCR. The report records the effective interval and last sampled timestamp. Save the resulting `media-analysis.json` report with the job results. It records `analysis_window` (requested limit, processed duration and `truncated`); whenever the cap excludes any part of the source, the analysis status is `partial` and the unprocessed tail must be reported as not inspected. Its `output_directory_name` is a relative folder name, not an absolute path; combine it with the exact selected `--output-dir` to locate the report and retained frames.

Treat OCR as raw text candidates, not as confirmed dialogue: it may include burned-in subtitles, signs, labels or decorative text. Never append OCR text to the transcript without context review. Audio volume/silence statistics do not identify speech, music or effects. Scene timestamps are candidate cuts, not semantic scene understanding.

If the connected agent supports an existing permitted diarization or multimodal model/tool, it may perform those optional stages only after the actual capability is established. Otherwise mark speaker diarization, music/effect classification, visible-character recognition and voice-character matching as unavailable or not tested. Do not invent speaker names or character identities.

### 3. Select a permitted processing route

Proceed only when the connected agent can demonstrate one of these routes:

1. **Local route:** the exact media file is accessible; required local media tools and speech-recognition runtime are available; the required model weights are already present or have been separately approved; and the expected processing fits observed resource limits.
2. **Native agent route:** the connected agent explicitly exposes the supplied media to an existing audio/video-capable model or tool that can return evidence-based timestamps. Use only the agent's existing permitted capabilities. Do not invoke paid Agensi media tools or silently transfer the media to another provider.

Do not treat FFmpeg availability, package discovery, or a model's general language ability as proof of speech transcription. Do not choose an online fallback automatically. If neither route is demonstrably available, stop and provide the precise capability gap and the safest next step.

The repository now includes `scripts/media_pipeline.py` for the local route. Use it only when the agent has verified the exact input path, an existing user-selected output directory, FFmpeg/FFprobe, the Faster-Whisper package, and an exact local CTranslate2 model directory containing `config.json`, `model.bin`, and `tokenizer.json` (the probe can inspect this exact directory without loading weights). Do not guess missing paths. The script defaults to `--device auto` and `--compute-type auto`, allowing CTranslate2 to select a supported backend/precision; CPU thread count defaults to `0` so the library chooses for the host. `--beam-size` accepts any positive integer. Chunk duration accepts any finite positive value and overlap any finite non-negative value strictly below chunk duration. Cue duration accepts any finite positive value, CPL and line count any positive integer, CPS any finite positive value when set, and word gap any finite non-negative value. These are user-selected quality/throughput parameters, not universal product ceilings; actual runtime, storage and memory limits still apply. CUDA/CPU selection is automatic where supported. MPS is experimental and must be explicitly requested with `--device mps`; it is not selected by `auto`. Users may override `--device auto|cpu|cuda|mps` and `--cpu-threads` (any non-negative integer). An explicitly requested unavailable backend must fail clearly, never be silently relabelled as selected. Model loading remains `local_files_only=True`; no software or weights are installed or downloaded. If any prerequisite is missing, stop before invoking it.

### 4. Run the implemented local media pipeline

When the local prerequisites above are verified, fetch the exact shared file `scripts/media_pipeline.py` and execute it unchanged using Agensi's documented standalone script runner. Supply only exact paths the user selected or the agent explicitly exposes: `--input`, `--output-dir`, and `--model-dir`; choose `--format srt` or `--format vtt`, and add `--language` only when requested. The output directory must already exist. The default duration cap is 21,600 seconds (6 hours) and the default chunk cap is 1,000; set `--max-duration 0` and/or `--max-chunks 0` to disable those caps only after confirming the connected Agent's outer time/memory limits. The report records both configured limits.

The script inspects streams, extracts 5-minute mono/16 kHz audio chunks with overlap, transcribes using the selected CTranslate2 device/compute type, rebases timestamps, reconciles only exact-text high-overlap duplicates, and creates a new output directory containing a subtitle (only when real timed segments exist) and `report.json`. It returns success, partial, blocked, or failed status. Deliver only files actually created and accessible to the agent. A partial result must be labelled partial; a failed run must not be represented as a successful subtitle. The pipeline report's `output.directory_name` is relative to the exact selected `--output-dir`; do not expect or share an absolute local path from `report.json`.

If any prerequisite is unavailable, do not call the script and do not install/download anything. Use a permitted native agent route only when that route itself has demonstrated timestamped media transcription.

### 5. Transcribe, review and reconcile

When a valid route is available:

- Preserve the original media and work in a bounded temporary/output location.
- Inspect audio streams and duration before processing. For long media, process bounded chunks with overlap if the chosen engine supports it.
- Preserve the engine's genuine segment timestamps, language information and confidence metadata where supplied. Never invent numeric confidence.
- For Faster-Whisper word-timed cues, report the mean and minimum of its native per-word `probability` values only when every word in that cue has a finite numeric value from 0 to 1. The pipeline marks the report `calibrated: false`. Missing/invalid word values and segment-level fallback cues must remain unavailable; do not substitute language-detection probability, fabricate scores, add a cutoff, or interpret the value as a percentage chance of correctness.
- Reconcile overlapping chunk boundaries carefully; do not silently delete repeated speech. Flag clipped, masked, overlapping, unclear or low-confidence dialogue for review.
- Distinguish spoken dialogue from music, effects and on-screen text. Do not create SDH captions or bilingual subtitle output; those are outside the approved scope.
- Maintain provenance for each processing stage and report partial failures instead of hiding them.

### 5. Generate and quality-check subtitles

- Generate SRT or WebVTT from actual timestamped transcription segments. Do not estimate cue times from transcript length.
- When the engine supplies word-level timestamps, request/retain them and segment cues from those genuine times. The local defaults are a 6-second maximum cue duration, 42-character generic CPL, two lines, and a 0.8-second word gap; optional `--max-cps` and the other limits can be set for a locale. Split at sentence endings and meaningful pauses. If word alignment is unavailable or invalid, use the actual segment timestamps and report the fallback; never fabricate word times.
- Keep cue order, non-empty text, valid timing, and stable cue identity. Avoid overlaps unless simultaneous speech genuinely requires them. When word-level alignment is unavailable, segment-level fallback uses only actual model segment times; it may exceed word-level duration/CPL/line limits. Report the fallback and flag affected cues for review rather than fabricating finer timestamps.
- Use the supporting subtitle QA/timecode tools when available; run structural and timing checks and report any readability checks that were actually performed.
- First run `scripts/subtitle_collision.py audit INPUT.srt --report collision-audit.json`; this reports timing conflicts without changing the subtitle file. Show the findings and obtain explicit approval before running `resolve` to create a repaired copy. The default repair trims earlier cue ends only when they remain at least 0.8 seconds long; unresolved overlaps are retained and reported. Never use `--allow-shift` unless the user explicitly approves the risk of moving subtitles away from source-audio timing.
- The subtitle QA audit reports a per-cue Unicode direction profile (RTL, LTR, mixed or neutral) and a job summary. This is diagnostic metadata, not language detection or proof of player rendering. Preserve Persian/Arabic/Hebrew text exactly; never reverse characters or inject bidi controls automatically. Visual RTL correctness must be checked in the target subtitle player.
- For presentation metadata, run `scripts/subtitle_style.py inspect INPUT.vtt --report style-report.json`. Only after the user selects a profile, run `apply INPUT.vtt --profile standard|high-contrast|compact --out styled.vtt --report style-report.json`. The tool preserves custom WebVTT STYLE/REGION blocks, cue IDs/settings and inline markup; it adds only missing cue-position defaults and replaces only its own managed profile block. Do not apply a profile to SRT: SRT has no standard embedded global font/color/position stylesheet, though existing inline markup remains preserved. Verify visual output in the target player.
- If translation is requested, preserve cue IDs and source timecodes. Use the localization workflow and glossary checks where available. When a series glossary is supplied, treat only approved entries as binding; candidates/rejected terms must not constrain translation. Reuse the same user-managed JSON glossary across episodes when the user requests continuity. Do not claim semantic translation quality solely from structural checks. When a character database is supplied, preserve its approved character IDs and localized canonical names/aliases consistently; candidate-only matches require human review. Never infer character identity from OCR, a voice, or a scene change unless a separately verified capability and evidence support it.
- Never report unsupported formats or visual/audio capabilities as completed.

### Compare independent ASR outputs (A31, optional)

- Compare only when the user explicitly selects two subtitle outputs generated by two permitted, already-available engines. This script compares existing files; it does not run or install an engine. Do not fetch models, install software, transfer media, or call paid providers as part of this comparison.
- Prefer a difficult segment selected by the user. Run the exact fetched temporary script `scripts/subtitle_engine_compare.py` with both selected SRT/WebVTT files and explicit `--start`/`--end` bounds, `--label-a`, `--label-b`, and a new `--out` report path. Example:

  `python subtitle_engine_compare.py ENGINE_A.srt ENGINE_B.vtt --start 125 --end 145 --label-a local-engine-A --label-b local-engine-B --out comparison.json`

- Add `--metadata-a` and/or `--metadata-b` only when the user supplies actual run metadata. Supported fields are `engine`, `model`, `language`, `device`, `elapsed_seconds`, `peak_memory_mb`, `cpu_seconds`, and `cpu_percent`. The comparator does not measure or verify those values; never invent them.
- Explain agreements, disagreements, unmatched cues, timing differences, and split/merged segmentation. Temporal-overlap alignment is heuristic; literal text agreement is not semantic correctness or measured WER/CER. A cue without a match is not proof of omitted audible speech. Do not rank engines or select a winner from this report.
- Preserve original inputs and review disagreements against the selected audio segment or a trusted reference. State clearly if only one engine/output was actually available; do not claim a multi-engine test was performed.

### Optional subtitle formats and video outputs (A17, A18, A37, A38)

Only run these stages when the user requests the corresponding output and FFmpeg capabilities are available. Fetch the exact standalone file `scripts/subtitle_media_output.py`, execute it unchanged from a temporary file, and use only the exact selected input paths and a new output path.

- **ASS export (A17):** convert an existing SRT/WebVTT file to a new ASS file. The tool writes a basic editable ASS style and maps common italic/bold/underline/strike and line-break markup. It does not promise perfect preservation of every WebVTT region/style, positioning, animation, karaoke tag or player-specific font/rendering behavior. Validate the ASS file in the target player.
- **Dubbing sheet (A18):** export cue numbers, source start/end/duration and exact dialogue text to UTF-8 CSV. It does not invent speaker labels, pronunciation notes, emotion, timing changes or generate voice audio.
- **Soft subtitle track (A38):** use `mux VIDEO SUBTITLE --out NEW.mkv|NEW.mp4`. This copies the mapped source video/audio streams and adds the selected subtitle stream; MP4 converts subtitle to mov_text, while MKV copies the subtitle stream. Do not expect container-incompatible subtitle metadata or attachments to be preserved. The source file remains unchanged.
- **Hard subtitles (A37):** use `burn VIDEO SUBTITLE --out NEW.mp4|NEW.mkv`. This renders the selected subtitle into new video frames using FFmpeg's libass `subtitles` filter and re-encodes video with the selected encoder (default libx264); audio is copied. The FFmpeg build must expose the filter and encoder. This can be CPU-intensive; use a timeout appropriate to the selected Agent runtime and report failures rather than claiming an output exists.

Examples:
```text
python subtitle_media_output.py ass INPUT.srt --out OUTPUT.ass
python subtitle_media_output.py dubbing INPUT.srt --out DUBBING.csv
python subtitle_media_output.py mux INPUT.mp4 INPUT.srt --out WITH_SUBTITLES.mp4
python subtitle_media_output.py burn INPUT.mp4 INPUT.srt --out HARD_SUBTITLED.mp4
```

These are local, opt-in exports. They do not upload media, install FFmpeg, download fonts/codecs, or call paid services. Output paths must be new; existing files are never overwritten. Report the actual generated file only when the connected Agent can deliver it.

### 6. Deliver files and processing report

Return the generated subtitle file(s) only if the connected agent can actually create and deliver them. Do not claim a file was attached if only a path or text preview was produced.

The report must state:
- input filename, duration and streams when successfully inspected;
- whether word-level timestamps were used, how many segments fell back to segment-level timing, and the applied cue readability limits;
- per-cue mean/min word probabilities where genuinely available, with unavailable cues left null/zero-word and the report's `calibrated: false` warning;
- detected language and whether it was model-detected or user-specified;
- processing route and exact engine/model/version when known;
- stages completed, skipped, unavailable or failed;
- chunk/reconciliation details where applicable;
- QA checks run and their findings;
- uncertain segments and items needing human review;
- whether any package/model download or external media transfer occurred;
- output format and actual delivered file(s).

Use **not tested** when evidence is unavailable. Separate engine confidence from verified correctness. Never promise error-free or perfectly synchronized subtitles.

## Current implementation boundary

The current implementation includes a standalone local media pipeline for FFprobe inspection, FFmpeg audio chunk extraction, Faster-Whisper/CTranslate2 backend selection (`auto` CPU/CUDA, explicit experimental MPS, automatic compute type, library-managed CPU threads), word-timed cue segmentation with explicit fallback reporting, per-cue mean/min word probability metadata (uncalibrated and unavailable on fallback), timestamp reconciliation, and SRT/VTT output with a JSON report. It also contains a separate media-analysis script for signal-level audio preflight, scene-change candidate timestamps, and optional sampled-frame Tesseract OCR with installed-language checks. The scripts do not install packages or download models, and media stays local; sampled frames are removed by default, with explicit opt-in retention. The media-analysis module passed a local FFmpeg/Tesseract synthetic smoke test. CI mocks the transcription engine and media tools; real Faster-Whisper inference and Agensi execution have not been verified. These components are **implemented locally, not Agensi-verified**. Do not claim connected-agent compatibility until a controlled live test proves file access, subprocess permission, tool/model availability, resource fit, inference, and file delivery.

Speaker diarization, semantic music/effect classification, visible-character recognition, and voice-character matching are not implemented by these scripts. OCR and scene-change timestamps do not themselves identify characters or explain story events. Translation remains an agent-model/localization workflow and must preserve cue IDs and timing. Do not present the prototype as a complete subtitle generator.
