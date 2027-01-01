---
name: Anime-Subtitle
description: Turn an anime or video file into timestamped subtitles, with optional localization, quality checks and a transparent processing report.
summary: Main entry point for the complete Anime-Subtitle video-to-subtitle workflow.
version: 0.2.1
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

### Existing timestamped transcript conversion

If the user supplies a normalized `subtitlecraft.transcript.v1` JSON, use `scripts/transcript_to_subtitle.py` to validate its real segment timestamps and export SRT or WebVTT. Optional word timestamps and speaker labels are preserved only when supplied. This converter does **not** transcribe raw audio, infer missing timestamps, or generate word timings. It is a deterministic route for already-timestamped transcript data, not a replacement for ASR.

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


### 6. Export, edit and deliver subtitle outputs (when requested)

Fetch the exact standalone scripts/subtitle_delivery.py file from the package and run it unchanged. Use only the user's explicitly selected input, patch and output paths.

- Convert an existing SRT/WebVTT to ASS with the to-ass command; this preserves cue timing and basic inline italic/bold/underline markup. Do not claim it reproduces every WebVTT style, animation or player layout.
- Prepare a timed dubbing worksheet with dubbing-csv. Speaker, delivery and translation columns remain blank unless the agent has evidence and the user requests them; never infer speaker identity.
- Apply only explicit user-approved cue changes with edit and a user-supplied JSON patch. Patch operations are positional against the current cue order. Review the resulting file with the subtitle QA tool; do not move cue times unless the user supplies/approves the new times.
- Use mux only when the user requests an embedded subtitle track; preserve all source streams and write a new output. Select a subtitle codec compatible with the destination container; do not silently re-encode or discard existing tracks.
- Use burn only when the user requests hard subtitles; use preview for a short user-selected review segment. These operations require an FFmpeg build with the subtitles filter and compatible libass/font dependencies. Report missing filter/font support as unavailable. Never overwrite the source.
- If FFmpeg is missing or a command fails, do not install it or return a partial media file as valid. Explain the blocker and leave the source untouched.

The utility has explicit path checks, refuses symlink inputs and existing outputs, does not invoke a shell, and bounds runtime and diagnostic output. Its output is a new file, not an interactive editing interface. The agent must verify the output exists and is non-empty before delivery.


### Contextual and linguistic interpretation

When the user asks for context-aware localization, figurative-language interpretation, humor, sarcasm, tone or emotional nuance, use the connected Agent's language model over the actual transcript and only the adjacent cue context needed. Cite cue IDs/time ranges in review notes when available. Mark emotional/tone labels as linguistic interpretation, not measured vocal emotion. Use explicitly approved project facts and glossary/character entries only; candidates remain hypotheses. Do not infer unseen events, off-screen speaker identity, visual character identity or a voice-to-character match from text alone.

### 7. Multi-file and project continuity orchestration

Batch requests are handled sequentially over the exact user-selected file list; never search a folder or infer additional episodes. Create one isolated output/report per file. Continue after an item failure only when the remaining items are independent and the agent runtime can safely continue. Report per-file status, failures and completed outputs. Preserve approved glossary/character/project files only when the user explicitly supplies or reuses them; do not claim persistent memory across sessions.

For optional capabilities such as diarization, speech/music/effect classification, noise reduction, emotion/vocal-event labels, visible-character recognition, visual cue review and omission checks, inspect the connected agent's actually available local packages, model assets and native tools first. Use a free local model only if its exact model assets are already present or the user separately authorizes installation/download; use a native Agent capability only when it can provide evidence for the requested output. No paid or third-party route is selected automatically. Otherwise mark the stage unavailable/not tested, with the exact missing capability.


### Project continuity and evidence review

Use scripts/subtitle_project.py only when the user explicitly supplies or asks to create a project-context JSON file. It stores episode facts, summaries, character facts, terms and relationship notes. Every new entry must contain evidence references and starts as candidate; a person must explicitly approve it before it can influence continuity-aware interpretation or translation. Use resolve to retrieve approved entries only. For every add-relationship command, pass the exact user-selected A24 character database with --characters; both endpoint IDs must exist there with approved status. To approve an existing relationship with set-status --status approved, pass the same selected database. When resolving project context, pass --characters to include approved relationships; without it, relationship entries are excluded. Never infer character identity or relationship from a voice, OCR text or unverified frame. The project file is user-managed and must be explicitly reused across sessions; it is not Agensi memory. The selected character database defaults to 2 MiB/300 records; `--no-safety-limits` disables those local database caps, while `--max-file-bytes 0` disables the project-file cap. Every change creates a new version and leaves the original untouched. The update-item operation replaces a fact in a new revision and resets it to candidate for reapproval; remove-item omits a selected record in a new revision while preserving the old file.


### 7A. Optional batch, repair-range, audio cleanup and human edit workflows

Use these only when the user explicitly requests them. Fetch each exact standalone file from the Skill index, execute it unchanged from its temporary path, and provide only exact user-selected paths. Never assume a persistent unpacked scripts directory or import sibling scripts.

- **Batch episodes:** fetch `scripts/subtitle_batch.py` and `scripts/media_pipeline.py`. Keep both exact temporary scripts available at their returned paths until all child processes exit; pass the exact `media_pipeline.py` temporary path as `--pipeline-script`. If the Agent runner deletes the pipeline script before the child opens it, batch is unavailable in that Agent; do not copy, retype or invent a persistent path. Run the batch command with one repeated `--input` for each selected media file, an explicit new `--manifest`, and the selected local model/output directories. The orchestrator processes sequentially, produces per-file reports, and checkpoints after each file. For resume, the user must re-select the exact same input paths in the same order and use identical model, output, script and processing options. The manifest contains absolute local paths and SHA-256 values; keep it private. Changed or missing files are skipped, not transcribed. An interrupted file restarts from its beginning; there is no mid-file checkpoint. Do not glob folders or obtain media paths from the manifest without user re-selection. Duration defaults to 6 hours and chunk count to 1,000; `--max-duration 0` and `--max-chunks 0` explicitly remove those defaults. Chunk size accepts any finite positive value. FFmpeg timeout defaults to 900 seconds; `--ffmpeg-timeout 0` disables the inner timeout. The Agent's outer limits remain authoritative.
- **Selected-range reprocessing:** fetch `scripts/subtitle_reprocess.py` and `scripts/media_pipeline.py`. Keep both exact temporary scripts available at their returned paths until all child processes exit; pass the exact `media_pipeline.py` temporary path as `--pipeline-script`. If the Agent runner cannot keep both scripts available, report this route as unavailable rather than copying/retyping a script or inventing a persistent path. Run it only after the user identifies a precise start/end range, audio stream, model and output directory. It extracts the selected range, transcribes it, and shifts timestamps back to the original media timeline. It creates a separate range subtitle and report; it does not merge or replace the full subtitle automatically. Show the range result and obtain approval before any merge or replacement.
- **Optional noise cleanup:** fetch `scripts/media_enhance.py` only after the user opts in. It creates a separate 16 kHz mono WAV using FFmpeg's `afftdn` FFT filter. This is conventional noise reduction, not AI speech/music separation. Aggressive settings can damage dialogue; compare against the original and let the user choose which audio to transcribe. Never replace the source.
- **Human cue editing:** fetch `scripts/subtitle_edit.py`; use `prepare INPUT.srt --out review.json`, allow the user to edit the JSON, then `apply INPUT.srt review.json --out reviewed.srt`. Its patch JSON cap defaults to 5 MiB; `--max-patch-bytes 0` disables that cap. Application requires the exact source SHA-256 and every cue ID in original order. It writes a new file, refuses stale review data, and does not provide a graphical editor. Re-run structural/timing QA on the edited output.
- **Subtitle delivery:** use `scripts/subtitle_delivery.py` for ASS export, dubbing CSV, explicit cue patches, short previews, hard-subtitle rendering or a separate embedded track. All operations write to new output paths and preserve the source. Cue patches reject blank lines. The patch JSON limit defaults to 5 MiB; pass `--max-patch-bytes 0` only when the user explicitly requests removing that local cap. FFmpeg timeout defaults to 3,600 seconds; pass `--timeout 0` only when the user explicitly requests disabling the inner timeout. For media commands, `--max-diagnostic-bytes 0` disables the captured-stderr cap. The connected Agent's outer limits still apply.
- **Resource caps:** the standalone QA, localization, glossary, style, collision, comparison, glossary-store, character-store, preference-store, project-character-database and batch tools expose a root-level `--no-safety-limits` flag before their subcommand. `transcript_to_subtitle.py` accepts `--max-input-bytes 0 --max-segments 0`; `subtitle_edit.py` accepts `--max-patch-bytes 0`; `subtitle_delivery.py` accepts `--max-input-bytes 0 --max-cues 0 --max-patch-bytes 0 --max-diagnostic-bytes 0`. Use it only when the user explicitly asks for unbounded local processing, and disclose possible memory, CPU and disk impact. For other scripts use their documented zero-valued `--max-*`/timeout options. These flags never bypass path, symlink, schema or no-overwrite checks; the outer Agent may still stop execution.

### 8. Deliver files and processing report

When multiple stage reports exist, use scripts/subtitle_job_report.py to combine only the exact user-selected report and output paths. It computes media/output SHA-256 hashes, retains each JSON stage report, normalizes known success/partial/failed/blocked states and reports unknown statuses as not_reported. A failed/blocked stage makes the unified report failed; partial or unreported stages make it partial. It does not run media processing.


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

The current implementation includes a standalone local media pipeline for FFprobe inspection, FFmpeg audio chunk extraction, Faster-Whisper/CTranslate2 backend selection (`auto` CPU/CUDA, explicit experimental MPS, automatic compute type, library-managed CPU threads), word-timed cue segmentation with explicit fallback reporting, per-cue mean/min word probability metadata (uncalibrated and unavailable on fallback), timestamp reconciliation, and SRT/VTT output with a JSON report. It also contains a separate media-analysis script for signal-level audio preflight, scene-change candidate timestamps, optional sampled-frame Tesseract OCR with installed-language checks, and a normalized timestamped-transcript converter for SRT/WebVTT. The scripts do not install packages or download models, and media stays local; sampled frames are removed by default, with explicit opt-in retention. The media-analysis module passed a local FFmpeg/Tesseract synthetic smoke test. CI mocks the transcription engine and media tools; real Faster-Whisper inference and Agensi execution have not been verified. These components are **implemented locally, not Agensi-verified**. Do not claim connected-agent compatibility until a controlled live test proves file access, subprocess permission, tool/model availability, resource fit, inference, and file delivery.

Speaker diarization, semantic music/effect classification, visible-character recognition, and voice-character matching are not implemented by these scripts. OCR and scene-change timestamps do not themselves identify characters or explain story events. Translation remains an agent-model/localization workflow and must preserve cue IDs and timing. Do not present the prototype as a complete subtitle generator.
