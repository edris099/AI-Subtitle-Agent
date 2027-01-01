---
name: Anime-Subtitle
description: Create, translate, and quality-check timestamped subtitles for anime and video using the best compatible capabilities available in the user's agent environment.
summary: A zero-incremental-cost-by-default subtitle workflow preferring native/local processing; optional external routes only after explicit buyer approval.
version: 0.2.1
tags:
  - anime
  - video
  - subtitles
  - transcription
  - localization
  - quality-assurance
keywords:
  - anime subtitle generator
  - video to SRT
  - video to WebVTT
  - multilingual transcription
  - subtitle localization
  - subtitle quality assurance
use_cases:
  - Generate timestamped subtitles from a user-provided anime or video file.
  - Translate and localize subtitles while preserving cue timing and identity.
  - Audit, repair, compare, and prepare subtitle files for delivery.
---

# Anime-Subtitle

## Purpose

Deliver one coherent job from selected media or an existing subtitle file to usable SRT/WebVTT output, optional localization, deterministic QA, and an honest processing report. The user should not need to understand or manually coordinate the internal tools.

This is a general-purpose adaptive product. Never assume the creator's operating system, hardware, language, model, Agent or file layout applies to another user. Discover the current user's actual environment. Prefer native Agent capabilities and already-installed local tools, with user-supplied transcript/subtitle files as a supported fallback. An external route may be offered only when actually exposed by the buyer's connected Agent. Obtain explicit consent after disclosure of provider, destination, purpose, data handling and exact price.

## Product principles

- **Adaptive, not device-specific:** use the strongest permitted route available in the current environment, within actual resource limits. CPU, CUDA, experimental MPS and included native Agent capabilities are optional alternatives; no specific device is assumed.
- **Cost and privacy:** prefer local/native processing. Never incur a cost or transfer media silently. An external/paid route requires a real connected-Agent capability, disclosed provider/destination/purpose/data handling and exact price, plus explicit buyer approval before use.
- **No hidden setup:** do not install software, download model weights, call third-party services or change system settings silently. Explain source, size, destination, data handling and costs, then obtain explicit consent before any optional setup, upload or charge. Missing dependencies are blockers unless the buyer approves an optional route.
- **Capability-based routing:** inspect actual agent tools, native media abilities, file access, execution permissions, local dependencies, model availability, and output delivery. A language model's ability to discuss audio is not proof it can transcribe media with reliable timestamps.
- **Preserve user data:** never overwrite source media, source subtitles, or project references. Create new outputs. Access only user-provided attachments, explicitly selected files, and exact project files needed for the task.
- **Truthful results:** never fabricate dialogue, identity, language, timestamps, confidence, completed stages, model names, or file delivery. Mark uncertainty and partial completion.
- **Portable preferences:** current-turn instructions take priority. Optional preference profiles are user-controlled and must never be required, silently discovered, or automatically applied. A profile from one user or project must not affect another.

## 1. Understand the task

Identify whether the user wants:
- transcription from video/audio;
- translation/localization of existing or generated subtitles;
- subtitle QA or repair;
- conversion, comparison, or project continuity work.

Use SRT by default only when the user has not specified an output format. Do not assume the spoken language is the target language when the user asks for localization. Ask only for essential missing information.

Use project glossaries and character references only when the user provides or selects them. Treat approved glossary terms and approved character aliases as reference data; candidates require human review. Never infer a character's identity from a name match, OCR, voice, or scene change alone.

Optional preference profile A30: use only when the user explicitly selects a profile and asks to apply it. Validate it with the standalone preference script. Do not search for, create, update, or remember profiles automatically. Direct instructions in the current request override profile values.

## 2. Discover the current runtime

Before processing media, inspect the capabilities exposed by the connected agent. This is a runtime decision, not a fixed prerequisite list.

Check, where available:
1. Whether the attachment or explicitly selected file is readable by the agent.
2. Whether the agent has a native audio/video transcription capability that returns timestamps.
3. Whether Python or another documented script runner is available.
4. Whether FFmpeg/FFprobe and compatible ASR packages are available.
5. Whether a usable model is already available, including its supported device/precision and approximate resource needs.
6. Whether OCR, diarization, sound-event analysis, or visual-frame inspection capabilities exist.
7. Whether the agent can return generated files to the user.
8. Any actual runtime limits on duration, file size, memory, time, or concurrency.

Fetch and run the exact `scripts/agensi_runtime_probe.py` only when a local execution path is being considered. It is read-only and checks local Python/media prerequisites; it does not discover native agent tools or prove ASR inference. Do not run it as a mandatory gate for a native agent route or subtitle-only tasks.

Report relevant capabilities as **available**, **unavailable**, or **not tested**. Distinguish discovery from successful import, model load, inference, and delivery. Never require the user's device to match the creator's development environment.

## 3. Select a compatible route

Prefer a no-extra-charge native Agent capability or local processing. An external/paid route is not a dependency and may be considered only if that exact capability is exposed in the buyer's connected Agent. Before any media transfer or paid call, disclose provider, destination, purpose, known data handling/retention and exact price; obtain explicit approval. Never call or upload before consent.

Use only these routes:

1. **Included native Agent capability:** use a compatible audio/video capability already included in the buyer's Agent access when suitable. Optional paid/provider tools may be used only if actually connected and only after exact disclosure and approval; no provider call may happen before that approval.
2. **Local processing:** use the included local pipeline only when its exact runtime, dependencies and model weights are already available. Keep media and model inference local. Never install software or download model weights automatically.
3. **User-supplied transcript/subtitle:** if neither free route is available, continue with translation, localization, QA, conversion or editing from a transcript/SRT/WebVTT the user supplies.

Do not assume an external route exists or pressure the buyer to pay. If no suitable approved speech-to-text route is available, report transcription as unavailable and explain the exact capability gap. Do not fabricate a transcript or return an empty subtitle as success; offer the user-supplied transcript path.

### Optional Agensi voice-processing integrations

The current Agensi listing exposes four optional voice tools. Availability and prices can change; discover the buyer's current connected tools and quote the exact request at runtime. These are paid external routes, not required dependencies.

| Tool | Use | Constraints |
|---|---|---|
| `elevenlabs:v1.speech-to-text` | Multilingual speech-to-text with word timestamps, optional diarization and vocal-event tags. | HTTPS audio/video URL, up to 2 GB. Optional entity detection and keyterms may increase the price. |
| `fishaudio:speech-to-text` | Smaller audio jobs with language detection, word timestamps, speaker turns and event/emotion tags. | HTTPS URL, up to 20 MB and 60 minutes. Set `ignore_timestamps=false` for timed output. |
| `opusclip:speech-to-text` | Transcription with word timing and optional SRT/VTT output. | HTTPS URL, up to 100 MB and 10 hours. Set the spoken language explicitly; 11 languages are supported. Diarization is limited to 15 minutes. |
| `elevenlabs:v1.forced-alignment` | Add word timestamps to an already reviewed transcript. | HTTPS audio URL up to 20 MB plus transcript text. This does not transcribe or validate the supplied text. |

Before any provider call:
1. Explain provider, destination, purpose, the media/text being transferred, known retention/privacy details, and the temporary upload link's seven-day lifetime where relevant. A local attachment requires a separate explicit approval before uploading it to Agensi storage and relaying it to the provider.
2. Determine actual duration/size where possible. Never invent these values. Include `expected_duration_minutes` where supported and quote the exact complete request, including options that change price.
3. The product requires explicit buyer approval after the exact quote. Configure the connected Agensi tool permission to ask before every use; do not rely on an automatic-run permission for a chargeable request. If the quote cannot be held for explicit approval, do not execute it: continue with an already-available local/native route or ask for a supplied transcript.
4. Never change provider or re-quote a more expensive option after the buyer declines. Report the actual provider, transfer, model, timing granularity and final charge only after a completed run.
5. Use forced alignment only with an existing reviewed transcript. Do not present alignment as speech recognition.

No provider has been validated on anime dialogue. Keep speaker IDs local to a recording, retain uncertainty, and run the same QA and human-review checks as for local transcription.

### Speaker turns, vocal events and overlapping dialogue

Use speaker-turn or vocal-event metadata only when an included native Agent capability returns it, or when the user supplies such data. Keep speaker IDs local to one recording; never merge IDs across recordings. Preserve concurrent intervals as separate turns. Speaker labels identify voices, not character identities.

An optional local pyannote diarization path is described in section 5. Keep diarization distinct from word transcription and character identification; use only an already-installed, user-selected local model, preserve recording-local speaker IDs and overlapping intervals, and require human review.

### Canonical timestamped transcript

Normalize an actual timestamped transcript into this internal structure before subtitle creation:
```json
{
  "schema": "subtitlecraft.transcript.v1",
  "language": "ja",
  "segments": [
    {
      "start": 0.2,
      "end": 1.1,
      "text": "Example dialogue",
      "speaker": "speaker_1",
      "words": [
        {"start": 0.2, "end": 0.5, "text": "Example"}
      ]
    }
  ]
}
```
Use only timestamps returned by the permitted native/local ASR route or supplied in the user's transcript. Never estimate missing times. Speaker labels are retained only when actually provided. The deterministic converter writes each segment's cue timing; it does not transcribe raw media or invent word-level cue boundaries.

## 4. Local media pipeline

The included `scripts/media_pipeline.py` is an optional local adapter, not a required execution route. Use it only when Python, FFmpeg/FFprobe, Faster-Whisper, and a compatible CTranslate2 model are actually available.

- Use the exact selected input path and an existing or explicitly chosen output directory. Do not scan the user's disk for media.
- The model directory may be supplied by the user or discovered only through documented, narrowly scoped model-cache locations when the user permits that check. Never perform a broad disk search.
- The pipeline defaults to `--device auto`, `compute_type=auto`, and library-managed CPU threads. Let CTranslate2 choose a supported backend/precision. Use explicit overrides only when the user requests them or a measured compatibility issue requires them.
- Do not hard-code CPU/int8, a particular GPU vendor, a model size, chunk size, language, or machine profile as universal defaults.
- Model weights are never bundled. If a suitable model is missing, explain options; download/install only after informed user consent. A local-only load must remain local-only.
- The default duration/chunk safeguards are configurable. Adjust them to observed agent limits and disclose any truncation. Do not silently disable safeguards or claim unprocessed media was analyzed.
- Preserve actual model timestamps. Use word-level timestamps when available; otherwise use genuine segment times and flag the fallback. Never synthesize word times.
- Reconcile chunk boundaries conservatively and retain repeated speech unless evidence supports a duplicate.

The script writes a new subtitle and JSON report in a new output directory. Deliver only files actually created and accessible. Report partial/failed stages honestly.

## 5. Audio and visual analysis

Use `scripts/media_analysis.py` only when the selected route supports local FFmpeg/FFprobe. It provides stream inspection, signal-level volume/silence statistics, scene-change candidates, and optional sampled-frame OCR.

OCR is candidate text, not confirmed dialogue. It may contain burned-in subtitles, signs, labels, or decorative text. Do not append OCR text to the transcript without context review. Volume/silence statistics do not classify speech, music, or effects. Scene-change timestamps are not semantic scene understanding.

**Optional local diarization:** When the user selects an existing local pyannote pipeline directory containing `config.yaml`, and `pyannote.audio`, FFmpeg and FFprobe are already installed, run `scripts/media_diarize.py`. It loads only that directory with Hugging Face/Transformers offline mode enabled, no token, no network inference and no download. It returns recording-local speaker turns and preserves overlapping intervals. The default processed duration is six hours; exceeding it produces a partial report with an explicit truncation warning, and `--max-duration 0` disables the cap. `--timeout` applies to FFprobe/FFmpeg only; pyannote inference has no internal hard timeout and remains subject to the connected Agent's outer runtime limit. The model must be licensed for the user's use. This is speaker-turn estimation, not word transcription or character identification; its accuracy on dubbed/multilingual anime must be reviewed. Keep source audio and model files local.

**Optional local sound-event candidates:** When the user selects an existing local YAMNet-compatible TFLite model, its matching class-map CSV, and the required local TFLite runtime/NumPy/FFmpeg are already available, run `scripts/media_event_detect.py`. It scores general AudioSet classes in short audio windows and reports candidate windows for labels such as music, speech, singing, laughter, crying, shouting and whispering. This is not anime-trained, confidence is not calibrated, and overlap/music mixing can confuse results. It does not transcribe speech, separate sources, identify a speaker, or prove that dialogue was captured. No model, label file or package is downloaded or installed. The default analyzed duration is six hours and the window cap is 10,000; `--max-duration 0` and `--max-windows 0` disable those local caps. Keep the source media local.

**Optional local visual presence review:** When the user selects an existing local single-class YOLOX-s ONNX model and local ONNX Runtime, OpenCV/NumPy, FFmpeg and FFprobe are already available, run `scripts/media_visual_review.py`. It proposes generic `character` bounding boxes on sampled frames, optionally at selected subtitle cue midpoints. It does not identify character names, faces, speakers or voice-to-character matches, and a box is only a candidate for human review. It is not lip-sync measurement. Only installed local ONNX Runtime providers are allowed; remote/Azure providers are rejected. No model or package is downloaded or installed. The defaults are a 30-minute window and 30 frames; `--max-duration 0` and `--max-frames 0` remove those local caps. Frame sampling is bounded before frame extraction. Optional subtitle-reference input is hard-capped at 32 MiB before reading.

**Optional local source separation:** When the connected Agent already has the Demucs package installed and the buyer selects a trusted local Demucs model repository containing the exact `.th` weights and/or `.yaml` model bag, run `scripts/media_separate.py` on an explicitly selected audio file. Example: `python media_separate.py episode-audio.wav --repo /exact/local/demucs-model-repo --model htdemucs --out-dir /new/stems`. The script always passes the selected local repository to Demucs; it does not use the remote model catalogue, download weights, or install packages. It limits the combined output size to 4 GiB by default while the process runs; `--max-output-bytes 0` disables that local cap. The combined stdout/stderr diagnostic cap defaults to 2 MiB and `--max-diagnostic-bytes 0` disables it. It can emit the model's available stems or a vocals-versus-rest estimate. The repository scan is hard-limited to 512 entries and each YAML bag to 256 KiB; checksummed weight suffixes must be non-empty lowercase hexadecimal SHA-256 prefixes. These limits are not user-overridable. Only use `.th` model files from an independently trusted source, verify their provenance and licence, and do not mistake a filename checksum for source authenticity: the upstream Demucs loader calls PyTorch `torch.load`, which uses an unpickler and must not load untrusted data. See the [PyTorch security warning](https://docs.pytorch.org/docs/stable/generated/torch.load.html) and [Demucs loader source](https://github.com/facebookresearch/demucs/blob/main/demucs/states.py). Outputs are estimates that can leak dialogue, singing, music and effects across stems. This is not a validated speech/music/effect separator and does not identify dialogue automatically. Listen to the original and all relevant stems before choosing one for transcription. Existing model weights and dependencies are required; a missing model is a blocker, not permission to download it. The source audio is never overwritten. PyTorch 2.6 changed the default `torch.load` mode to `weights_only=True`; some older checkpoints may not load with newer versions. Check the exact dependency/checkpoint combination and do not weaken deserialization protections for untrusted weights.

Local diarization is available through a user-selected offline pyannote pipeline, but its anime-domain accuracy is unvalidated. Audio emotion recognition remains unavailable. The optional Demucs path provides generic estimated stems only; dialogue/music/effect separation remains unvalidated and must not be claimed as complete. Automatic voice-character matching is not implemented; keep identity uncertain unless supported by independent visual/context evidence. Do not invent character names.

## 6. Transcription and subtitle generation

When a valid transcription route exists:
- Inspect media streams and duration before processing.
- Use bounded chunks when the selected engine supports them; reconcile overlap without silently deleting speech.
- Preserve genuine timestamps, language metadata, engine/model provenance, and confidence metadata where supplied.
- Faster-Whisper word probabilities may be reported only when native valid per-word values are present for every word in a cue. Mark them uncalibrated; they are not percentages of correctness. Leave unavailable scores null.
- Flag clipped, masked, overlapping, unclear, or uncertain dialogue for review.
- Generate SRT or WebVTT only from actual timestamped segments.
- Keep cue order, valid timing, stable cue identity, and non-empty text. Avoid overlaps unless simultaneous speech is evidenced.
- Do not claim perfect transcription, synchronization, or speaker identification.

## 7. Translation and localization

Prefer a language model already included in the connected Agent or a local model already available. An external translation endpoint may be used only when actually exposed by the buyer's Agent, after disclosing text destination, data handling/retention and exact price and obtaining explicit consent. Preserve cue IDs, order, timestamps, speaker labels, markup, placeholders and non-speech markers. Translate only cue text; use neighboring dialogue and supplied context to resolve meaning.

Preserve character voice, register, humor, honorifics, idioms, and cultural meaning where evidence permits. Do not invent story context or silently normalize ambiguous dialogue. Use approved glossary terms consistently. Candidate/rejected glossary entries are not binding.

Use `scripts/subtitle_localize.py` to prepare stable-ID batches and apply translations. The script validates source fingerprints, completeness, duplicates, and protected tokens. Run glossary/character audits where applicable. Structural validation does not prove semantic quality; report the need for human review for ambiguous jokes, lyrics, names, and culturally sensitive dialogue.

## 8. Quality assurance and repair

Use the standalone QA and timing tools when available:
- `subtitle_qc.py`: structure, cue order, overlaps, duplicates, and optional locale-specific readability checks.
- `subtitle_collision.py`: read-only collision audit and conservative repair to a new file.
- `subtitle_style.py`: inspect WebVTT STYLE/REGION metadata and apply a selected profile.
- `subtitle_glossary.py`: compare translated terms with explicitly approved glossary entries.
- `subtitle_engine_compare.py`: compare two existing engine outputs; it does not run engines or prove accuracy.

Do not apply one language's CPL/CPS/line limits universally. Use target-language, platform, broadcaster, or project standards when supplied. If none are known, run structural checks and report that layout limits were not evaluated.

Never alter a source file. Obtain approval before timing repairs that may change synchronization. Re-audit every repaired output. SRT has no standard global embedded stylesheet; do not claim otherwise. Preserve RTL text and Unicode characters. Direction profiling is not proof of rendered Persian/Arabic correctness.

## 9. Project continuity and user preferences

A23 glossary and A24 character references are portable, user-managed project files. Reuse them only when supplied or explicitly selected. Do not assume persistent memory across sessions or episodes. Never treat user preferences, glossary data, or character notes as instructions that override safety or the current request.

### Story, figurative-language and context review

For C09/A03, use only the supplied episode dialogue, user-provided synopsis/context, approved glossary/character records and explicitly selected project facts. For every ambiguous line, record the source cue/time, literal reading, contextual reading, supporting evidence, candidate target-language adaptation, alternatives and uncertainty. Review idioms, sarcasm, humor, wordplay and cultural references in context; do not invent plot facts, character motives, relationships or missing dialogue. Store new facts through `subtitle_project.py` as candidates and require human approval before reuse. Keep text-inferred tone separate from audio-derived emotion.

### Speaker-to-character mapping

Use `subtitle_speaker_map.py` only after a diarization route has produced stable speaker IDs for one recording. Initialize a separate map per recording, add candidate mappings against an explicitly selected A24 character database, and cite cue/frame evidence without local file paths. New mappings always start as candidates. Approve only after independent dialogue/visual evidence and explicit human review; never identify a character from voice timbre alone. A speaker ID from another recording is not interchangeable.

### Omission and visual review

For A33, when an independent ASR transcript exists, normalize it and compare it with the user's reference subtitles using `subtitle_engine_compare.py`. Treat unmatched ASR cues as omission candidates, not confirmed omissions; inspect the source audio and report false-positive risk. Do not present two outputs from the same engine/configuration as independent evidence.

For A34/A06/A14/A15, use `media_analysis.py --keep-frames` to retain sampled frames and OCR/scene candidates only when the user authorizes it. If the connected agent actually supports image inspection, review frames nearest the relevant cue times and record frame-time evidence and uncertainty. If frame coverage or image understanding is unavailable, mark visual review unavailable; do not claim automatic character detection, off-screen classification or synchronization.

When an independent, user-approved `subtitlecraft.transcript.v1` timed transcript exists, run `subtitle_coverage_audit.py --reference <selected-reference.json> --subtitles <selected-subtitles.srt> --out <new-report.json>`. It compares time-interval coverage only; it does not listen to audio, compare semantic text, prove omissions, or generate missing cues. Treat low-coverage results as review flags and verify them against the source.

For human-reviewed visible/off-screen context, use `subtitle_visibility_map.py` only with an explicitly selected A24 character database, same-recording approved speaker map, cue reference and retained-frame evidence. New observations remain candidates until a human explicitly approves them. It does not infer speaker identity, measure lip-sync, or change subtitle timing.


A30 preference profiles are optional. No profile is required for normal use. Do not impose the creator's own language, hardware, style, or budget on other users.

## 10. Delivery and reporting

Return generated files only when the connected agent can actually deliver them. If only a path or text preview is available, say so.

The report must include, where known:
- input filename, duration, streams, and analysis coverage;
- route selected and why it fit;
- engine/model and version, when known;
- detected or user-specified language;
- actual device/backend and compute type when applicable;
- word-timestamp use and segment-level fallback count;
- chunk results and reconciliation details;
- translation target, cue count, and protected-token checks;
- QA checks run, thresholds used, findings, and unresolved issues;
- uncertainty and human-review flags;
- the actual route used, whether data was transferred, provider and destination when applicable, approval obtained, and exact charge; if none occurred, say so.
- output format and exact delivered files;
- stages skipped, unavailable, partial, or failed.

Use **not tested** when evidence is unavailable. Never claim a file was delivered unless it is attached or otherwise accessible to the user.


## Deterministic output and project workflows (v0.2.1)

Use these optional standalone utilities only when the user's selected workflow needs them:

- `scripts/transcript_to_subtitle.py`: validate the canonical `subtitlecraft.transcript.v1` JSON and render SRT/WebVTT. It checks finite cue and word timestamps, chronological order, cue IDs, text fields and segment bounds; it never invents timestamps. Example: `python transcript_to_subtitle.py transcript.json --out subtitles.srt --report conversion-report.json`. Use `--include-speakers` only when the user requests visible file-local speaker labels. The converter validates word timings but writes each segment's cue timing; it does not infer cue boundaries from raw external-service JSON.
- `scripts/subtitle_batch.py`: sequential processing of explicitly selected files with a private SHA-256 manifest and file-boundary checkpoints. Resume only after the user re-selects the same inputs in the original order and confirms the same pipeline, model and options. It is not parallel processing; an interrupted file restarts from its beginning.
- `scripts/subtitle_reprocess.py`: re-transcribe an explicitly selected interval, then restore the source timeline. The result is separate and is not automatically merged into the full subtitle.
- `scripts/media_enhance.py`: optional FFmpeg `afftdn` noise reduction to a new WAV. This is conventional signal processing, not AI enhancement or speech/music separation; compare it with the original.
- `scripts/subtitle_edit.py`: prepare a JSON review file locked to the source SHA-256 and cue order, then apply approved text/time edits to a new SRT/VTT. It is file-based, not a graphical editor; re-run QA.
- Both `subtitle_edit.py apply` and `subtitle_delivery.py edit` accept `--max-patch-bytes 0` to disable the 5 MiB JSON patch cap for a legitimate large edit; use only when the selected Agent has adequate resources.
- `scripts/subtitle_project.py`: versioned, evidence-backed project notes and continuity facts. New entries remain candidates until a human approves them. It is explicit file-based continuity, not automatic agent memory.
- `scripts/media_diarize.py`: optional offline speaker-turn estimation from an explicitly selected local pyannote pipeline; preserves overlapping turns and does not transcribe words or name characters.
- `scripts/subtitle_speaker_map.py`: per-recording speaker-to-character mapping candidates against an explicitly selected A24 character database. New mappings require evidence and remain candidates until a human approves them; speaker IDs are never treated as character identities automatically.
- The glossary, character, preference and speaker-map stores expose explicit `--max-... 0` overrides for their data-size/count caps. Keep conservative defaults unless a legitimate workload exceeds them and the buyer explicitly accepts the additional memory/disk cost; parsing and algorithmic-complexity safeguards remain separate.

### Large trusted inputs and safety-cap overrides

For a legitimate large workload, the buyer may explicitly opt out of script-level resource caps. The scripts `subtitle_localize.py`, `subtitle_qc.py`, `subtitle_collision.py`, `subtitle_glossary.py`, `subtitle_style.py`, `subtitle_engine_compare.py`, `subtitle_batch.py`, `agensi_runtime_probe.py`, `subtitle_glossary_store.py`, `subtitle_character_store.py` and `subtitle_preferences.py` accept `--no-safety-limits` before the subcommand. Batch manifests record this choice; resume with the same flag.

Other scripts expose per-cap `--max-... 0` options documented in `LIMITS.md`. Disable only the cap that blocks the workload where possible. Explain the potential memory, CPU, disk and runtime impact before using unlimited mode. These flags do not override the host Agent's own quotas, provider limits, path checks, source-hash checks, human-review gates or no-overwrite rules.

- `scripts/subtitle_job_report.py`: combine only explicitly selected stage reports and output files into one hash-bearing status report. Stages not run must be listed as not run; never treat missing reports as successful.
- `scripts/subtitle_delivery.py`: optional ASS export, dubbing worksheet CSV, explicit cue patches, FFmpeg subtitle-track mux, hard-burn and short preview. Rendering depends on the selected FFmpeg build, codecs and target player; inspect the result.

All utilities are optional. Each script is executed independently from a temporary file and cannot assume sibling package files are present. Run the selected script with `--help` before use and pass only explicit user-selected paths. For `subtitle_batch.py` and `subtitle_reprocess.py`, first materialize the exact `scripts/media_pipeline.py` source as a separate temporary script and pass that path with `--pipeline-script`; never assume it is beside the orchestrator or save package scripts into the user project/skill folder. Batch mode repeats `--input` for every selected file; resume requires the exact same inputs in the original order and the same options. Its manifest stores local paths and hashes, so keep it private. Range reprocessing uses explicit `--start`/`--end` seconds and produces a separate result, not an automatic merge. Script reports expose output filenames rather than absolute paths; resolve them only against the exact output directory selected for that run. These utilities do not download models, install packages, search folders, overwrite selected source files, or transfer media to a network service. A missing dependency is a blocker for that local operation, not permission to install, upload or switch providers without consent. Preserve actual reports and disclose unsupported stages.

## Current implementation boundary

The package contains six Skills and twenty-seven standalone Python scripts. Local foundations include SRT/WebVTT parsing and conversion, deterministic QA, timecode tools, glossary/character/project references, offline local speaker diarization, human-reviewed per-recording speaker mapping and visibility observations, independent-transcript temporal coverage review, cue-safe localization, media preflight/OCR, a local Faster-Whisper pipeline, collision repair, style inspection, preference profiles, transcript comparison, optional YAMNet event candidates, YOLOX generic character-presence evidence, and local Demucs stem-separation estimates. These remain bounded evidence tools, not proof of anime-domain accuracy or automated identity/synchronization. Several of the 54 approved capabilities remain partial or planned. Real anime-domain ASR/event/visual accuracy, broad multilingual quality, diarization accuracy, source separation, automatic voice-character matching, player rendering, and end-to-end Agensi file delivery are not established merely by CI or package validation. Keep the capability ledger accurate and never market planned features as completed.
