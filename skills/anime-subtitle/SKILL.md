---
name: Anime-Subtitle
description: Create, translate, and quality-check timestamped subtitles for anime and video using the best compatible capabilities available in the user's agent environment.
summary: An adaptive end-to-end subtitle workflow that routes across native agent, local, and explicitly approved external capabilities.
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

This is a general-purpose product. Never assume the creator's operating system, hardware, language, model, agent, file layout, budget, or privacy preference applies to another user. Discover the current user's actual environment and instructions at runtime. Choose capabilities dynamically; do not hard-code a particular computer, GPU, CPU, model directory, locale, or provider.

## Product principles

- **Adaptive, not device-specific:** use the strongest compatible route available in the current environment, within its actual resource limits. CPU, CUDA, Apple/MPS, hosted inference, and native agent models are alternatives, not universal requirements.
- **User-directed privacy and cost:** prefer an on-device route when it is available and suitable, but do not force local-only processing. Before any external media transfer, disclose the provider, destination, purpose, data involved, retention/privacy implications when known, and expected price. Obtain explicit consent. Never silently incur charges.
- **No hidden setup:** do not silently install software, download model weights, or change system settings. If setup would materially improve the result, explain the exact action and let the user decide. Continue with another compatible route when possible.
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

Fetch and run the exact `scripts/agensi_runtime_probe.py` only when a local execution path is being considered. It is read-only and checks local Python/media prerequisites; it does not discover native agent tools or prove ASR inference. Do not run it as a mandatory gate for a native agent route or subtitle-only tasks. For its selected-media check, `media_probe.status == file_accessible` means only that the path is readable. Require `media_probe.metadata_probe.status == success` before audio extraction or transcription; that nested success means FFprobe recognized the media container and streams. A nonzero or unavailable metadata probe is not evidence of supported media.

Report relevant capabilities as **available**, **unavailable**, or **not tested**. Distinguish discovery from successful import, model load, inference, and delivery. Never require the user's device to match the creator's development environment.

## 3. Select the best compatible route

Evaluate routes in this order, adapting to the user's stated priorities:

1. **Native agent capability:** use an already available audio/video-capable agent model or tool if it demonstrably accepts the supplied media and returns evidence-based timestamps.
2. **Local processing:** use a compatible local pipeline when the selected media is accessible and the required runtime/model are available. The included Faster-Whisper/CTranslate2 path uses automatic device and compute selection by default; it supports explicit CPU/CUDA and experimental MPS selection. Do not assume a particular accelerator exists.
3. **Connected external provider:** an external ASR/OCR/diarization service may be considered if it is actually available and suitable. Before sending media or invoking a paid service, disclose the destination, data transfer, known privacy/retention terms, and exact quoted price; obtain explicit user consent. If consent is declined, do not retry through another paid provider.
4. **Existing transcript or subtitle input:** if media transcription is unavailable, continue with a user-provided transcript or SRT/WebVTT for translation, QA, and conversion rather than pretending media was processed.

Select a route based on actual capability, quality, resource fit, cost, privacy, and the user's stated preferences. Do not impose a global zero-cost or local-only rule on every buyer. Do not silently select paid services. If no suitable route is available, explain the specific blocker and offer the next feasible action.

### Agensi transcription and alignment tools

The primary Agensi listing has four optional voice tools attached. They are external paid processing routes, not required dependencies. Use them only when the buyer's connected agent exposes them and the buyer's privacy/cost choices allow them. Their current prices and availability can change; always quote the exact request before execution.

| Tool | Appropriate use | Important constraints |
|---|---|---|
| `elevenlabs:v1.speech-to-text` | Broad multilingual transcription; Scribe v2 supports 90+ languages, word timestamps, optional diarization and audio-event tags. | HTTPS media URL; up to 2 GB. Use word timestamps. Optional entity detection/keyterms are paid add-ons. |
| `fishaudio:speech-to-text` | Lower-cost transcription for smaller recordings, with language detection, word-level segments, speaker turns and event/emotion cues. | HTTPS media URL; up to 20 MB and 60 minutes. Set `ignore_timestamps=false` when timed segments are required. |
| `opusclip:speech-to-text` | Larger media where the spoken language is supported; can return SRT/VTT and word timestamps. | HTTPS media URL; up to 100 MB and 10 hours. Language is required (11 supported languages); diarization is limited to 15 minutes. |
| `elevenlabs:v1.forced-alignment` | Add word-level timestamps to a user-supplied or already-reviewed transcript. | Requires transcript text and HTTPS audio URL; audio max 20 MB. This aligns supplied text; it does not transcribe or validate its correctness. |

Before using a tool:
1. If the input is a local attachment rather than an HTTPS URL, explain that the file must be uploaded to Agensi's temporary file storage and then relayed to the selected provider. Disclose the destination, purpose, known retention (temporary upload links last 7 days), and privacy implications. Obtain the buyer's explicit consent before upload. A user-provided HTTPS URL may be used directly when permitted.
2. Determine the actual media duration and size where possible. Do not invent them. Pass `expected_duration_minutes` when supported to size the quote hold; the final charge is based on actual audio duration.
3. Call Agensi `quote_tool` with this Skill's slug, the exact tool ID, and the complete request including every option that affects price. Never quote one configuration and execute another.
4. Respect the quote result. If it says `ask_first`, show the exact price and wait for approval. If it says `runs_without_asking`, the buyer's connected Agensi permissions authorize that behavior; execute only if the buyer requested this route and has not prohibited paid processing. Report the actual charge after completion. Never change to a different paid provider after a refusal.
5. Call `run_tool` only with the quote ID and exact quoted price. If it returns a job ID, poll with `check_job` until completion. A failed provider call is not a completed transcription.

Provider selection:
- Prefer ElevenLabs Scribe v2 when broad language coverage, larger input files, or its diarization/event features are needed and the buyer approves its quoted cost.
- Consider Fish Audio for smaller files when its language and file limits fit; its speaker labels are per-file labels, not character identities.
- Consider OpusClip only when the spoken language is one of its supported languages; always pass the explicit language because it does not auto-detect.
- Use forced alignment only when the transcript already exists and needs word timings. Never present alignment as ASR.
- Do not claim these providers have been benchmarked on anime dialogue. Their reliability is marked new; evaluate results with the same QA and human-review gates as local ASR.

### Speaker turns, vocal events and overlapping dialogue

When diarization is requested and the buyer approves the quoted provider route, request speaker turns and real word/segment timestamps only when the selected provider supports them. Keep provider speaker IDs local to that recording; never merge IDs across providers or episodes. Preserve concurrent intervals as separate turns instead of collapsing them into one speaker. Treat speaker turns as voice labels, not character identities.

When supported, request audio-event tags from ElevenLabs or Fish Audio and retain their provider/source metadata. Fish Audio must keep timestamps enabled for timed work. Emotion and vocal-event scores are uncalibrated provider outputs and require human review. Text-only tone analysis must be labelled as textual inference, not audio emotion or delivery.

### Optional offline local diarization

When the user explicitly selects an existing local pyannote pipeline directory, `media_diarize.py` can produce recording-local speaker turns without word transcription. The directory must contain `config.yaml` and all referenced weights; pyannote.audio, PyTorch, FFmpeg and FFprobe must already be installed. The script enforces offline Hugging Face/Transformers settings and disables telemetry/implicit tokens during model load and inference, then restores the previous environment. It does not request or use an access token, download a checkpoint, install packages or call a remote service. Respect the exact model's access terms and licence; gated checkpoints must already have been lawfully obtained by the user. Overlapping turns remain separate intervals. Speaker IDs never carry across recordings and are not character identities. A duration-capped run is reported as partial, not success.

The attached voice tools do not provide a validated general background-music classifier or source separation. The optional local `media_event_detect.py` adapter can score generic AudioSet/YAMNet event labels only when a compatible TFLite model, its indexed class-map CSV, FFmpeg, NumPy and a TFLite runtime are already available and explicitly selected. This is candidate event evidence, not proof of background music, scene meaning or dialogue/music separation. A separate optional A12 path is available through BandIt v2 as described below; do not infer separation from event labels.


Normalize provider output into this internal structure before subtitle creation:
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
Use only actual timestamps returned by the provider. If only word-level entries are returned, group them into readable cues using their actual times and punctuation/pauses; never estimate timestamps. Speaker labels identify voices only within that file and must not be converted into character names automatically. Preserve event tags as distinct non-dialogue cues when the requested output format and user instructions allow them. Keep overlapping speaker intervals separate. Run subtitle QA and report provider, model, language, timing granularity, speaker/event metadata, cost, and transfer status.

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

Use `scripts/media_analysis.py` only when the selected route supports local FFmpeg/FFprobe. It provides stream inspection, signal-level volume/silence statistics, scene-change candidates, and optional sampled-frame OCR. These statistics do not classify speech, music or effects.

For optional A11 candidate analysis, use `scripts/media_event_detect.py INPUT --model /exact/selected/yamnet.tflite --labels /exact/selected/class-map.csv --out /new/output/events.json` only when the user selects those exact local files and the agent already has NumPy, FFmpeg and either `tflite_runtime` or TensorFlow Lite. Never search model caches, download weights, fetch labels, or install dependencies. The class-map indices must match the selected model output order. Report per-window labels/scores as uncalibrated generic event candidates. Music scores can be caused by foreground music, singing or mixed sound; do not describe them as isolated background music or merge them into dialogue captions without human review.

For optional A14/A34 review, use `scripts/media_visual_review.py VIDEO --model /exact/selected/character.onnx --subtitles /exact/selected/subtitles.srt --out-dir /new/output/visual-review` when the user authorizes the selected video, subtitle and ONNX model. The model, FFmpeg/FFprobe, NumPy, OpenCV and ONNX Runtime must already exist. It samples subtitle cue midpoints, stores annotated frames and a JSON evidence report. Its detector has one generic `character` class: it does not identify names, faces, speakers, voices or lip-sync. Treat boxes as candidate visual presence only, and let a human inspect the frames before any association. No model or package is downloaded or installed.

For optional A12 speech/music/effects separation, use `scripts/media_source_separate.py VIDEO --checkpoint /exact/selected/checkpoint-multi.ckpt --out-dir /new/output/separated` only when the user selects that exact checkpoint and the agent already has `bandit-infer` (BandIt v2), PyTorch, NumPy, FFmpeg and FFprobe. The checkpoint must be the official 446,680,129-byte `v2-multi` artifact with SHA-256 `abcfccf65446752a057f4a302c941479a54b7560ebf8d7bca039d2ea98e64cfc`; the script rechecks the hash and passes the direct `checkpoint_path` plus checksum to `BanditSession`, never a cache/default resolver. It does not download weights, install packages, scan caches or upload media. Native input is 48 kHz; a 10-minute local duration cap can be raised with `--max-duration 0`, but the outer Agent still limits memory and runtime. Weights are CC BY-SA 4.0: retain attribution to Watcharasupat, Wu and Orife and comply with share-alike when distributing adaptations. The adapter produces float32 WAV stems named `speech.wav`, `music.wav` and `effects.wav`; these are model estimates, not guaranteed clean sources. Inspect separation artifacts and compare transcript quality with the original mix. The model was not evaluated on the selected anime domain.

OCR is candidate text, not confirmed dialogue. It may contain burned-in subtitles, signs, labels, or decorative text. Do not append OCR text to the transcript without context review. Scene-change timestamps are not semantic scene understanding. Diarization, sound-event labels and generic character boxes remain separate evidence streams; never infer voice/character identity from any one of them. Keep uncertainty explicit and do not invent character names.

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

Use the connected agent's available language model or a user-approved translation route. Preserve cue IDs, order, timestamps, speaker labels, markup, placeholders, and non-speech markers. Translate only cue text; use neighboring dialogue and supplied context to resolve meaning.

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

Use `subtitle_speaker_map.py` only after a diarization route has produced stable speaker IDs for one recording. Initialize a separate map per recording, add candidate mappings against an explicitly selected A24 character database, and cite cue/frame evidence without local file paths. New mappings always start as candidates. Approve only after independent dialogue/visual evidence and explicit human review; never identify a character from voice timbre alone. A speaker ID from another recording or provider is not interchangeable.

### Omission and visual review

For A33, when an independent ASR transcript exists, normalize it and compare it with the user's reference subtitles using `subtitle_engine_compare.py`. For a separate timing-only check, `subtitle_coverage_audit.py` compares an independently produced `subtitlecraft.transcript.v1` reference with target SRT/WebVTT cue intervals. Treat low temporal coverage as a review flag, not proof of omitted dialogue; shortened, translated, split or merged cues may be legitimate. Neither tool recognizes speech or verifies transcript completeness by itself. Never treat a reference transcript generated by the same incomplete output as independent evidence.

For A34/A06/A14/A15, use `media_analysis.py --keep-frames` or `media_visual_review.py` only with user-approved input and a selected local model when relevant. `media_visual_review.py` reports generic one-class presence boxes and sampled cue-frame evidence; it does not name characters, detect speakers or prove lip-sync. If a vision-capable agent actually supports image inspection, review frames nearest relevant cue times and record uncertainty. For human-confirmed A06/A15 context, use `subtitle_visibility_map.py` only after an approved per-recording `subtitle_speaker_map.py` mapping and approved A24 character record exist. Add frame references and human notes; records stay candidates until a human explicitly approves them. The map does not infer visible/off-screen status itself, identify a face or match a voice automatically. If frame coverage or image understanding is unavailable, mark visual review unavailable; do not claim automatic character detection, off-screen classification or synchronization.


A30 preference profiles are optional. No profile is required for normal use. Do not impose the creator's own language, hardware, style, or budget on other users.

## 10. Delivery and reporting

Return generated files only when the connected agent can actually deliver them. If only a path or text preview is available, say so.

The report must include, where known:
- input filename, duration, streams, and analysis coverage;
- route selected and why it fit;
- engine/model/provider and version;
- detected or user-specified language;
- actual device/backend and compute type when applicable;
- word-timestamp use and segment-level fallback count;
- chunk results and reconciliation details;
- translation target, cue count, and protected-token checks;
- QA checks run, thresholds used, findings, and unresolved issues;
- uncertainty and human-review flags;
- external transfer, provider, retention disclosure, and cost/consent status;
- output format and exact delivered files;
- stages skipped, unavailable, partial, or failed.

Use **not tested** when evidence is unavailable. Never claim a file was delivered unless it is attached or otherwise accessible to the user.


## Deterministic output and project workflows (v0.2.1)

Use these optional standalone utilities only when the user's selected workflow needs them:

- `scripts/transcript_to_subtitle.py`: validate the canonical `subtitlecraft.transcript.v1` JSON and render SRT/WebVTT. It checks finite cue and word timestamps, chronological order, cue IDs, text fields and segment bounds; it never invents timestamps. Example: `python transcript_to_subtitle.py transcript.json --out subtitles.srt --report conversion-report.json`. Use `--include-speakers` only when the user requests visible file-local speaker labels. The converter validates word timings but writes each segment's cue timing; it does not infer cue boundaries from raw provider JSON.
- `scripts/subtitle_batch.py`: sequential processing of explicitly selected files with a private SHA-256 manifest and file-boundary checkpoints. Resume only after the user re-selects the same inputs in the original order and confirms the same pipeline, model and options. It is not parallel processing; an interrupted file restarts from its beginning.
- `scripts/subtitle_reprocess.py`: re-transcribe an explicitly selected interval, then restore the source timeline. The result is separate and is not automatically merged into the full subtitle.
- `scripts/media_enhance.py`: optional FFmpeg `afftdn` noise reduction to a new WAV. This is conventional signal processing, not AI enhancement or speech/music separation; compare it with the original.
- `scripts/subtitle_edit.py`: prepare a JSON review file locked to the source SHA-256 and cue order, then apply approved text/time edits to a new SRT/VTT. It is file-based, not a graphical editor; re-run QA.
- Both `subtitle_edit.py apply` and `subtitle_delivery.py edit` accept `--max-patch-bytes 0` to disable the 5 MiB JSON patch cap for a legitimate large edit; use only when the selected Agent has adequate resources.
- `scripts/subtitle_project.py`: versioned, evidence-backed project notes and continuity facts. New entries remain candidates until a human approves them. It is explicit file-based continuity, not automatic agent memory.
- `scripts/subtitle_speaker_map.py`: per-recording speaker-to-character mapping candidates against an explicitly selected A24 character database. New mappings require evidence and remain candidates until a human approves them; speaker IDs are never treated as character identities automatically.
- The glossary, character, preference and speaker-map stores expose explicit `--max-... 0` overrides for their data-size/count caps. Keep conservative defaults unless a legitimate workload exceeds them and the buyer explicitly accepts the additional memory/disk cost; parsing and algorithmic-complexity safeguards remain separate.

### Large trusted inputs and safety-cap overrides

For a legitimate large workload, the buyer may explicitly opt out of script-level resource caps. The scripts `subtitle_localize.py`, `subtitle_qc.py`, `subtitle_collision.py`, `subtitle_glossary.py`, `subtitle_style.py`, `subtitle_engine_compare.py`, `media_analysis.py`, `subtitle_batch.py`, `agensi_runtime_probe.py`, `subtitle_glossary_store.py`, `subtitle_character_store.py` and `subtitle_preferences.py` accept `--no-safety-limits` before the subcommand. Batch manifests record this choice; resume with the same flag.

Other scripts expose per-cap `--max-... 0` options documented in `LIMITS.md`. Disable only the cap that blocks the workload where possible. Explain the potential memory, CPU, disk and runtime impact before using unlimited mode. These flags do not override the host Agent's own quotas, provider limits, path checks, source-hash checks, human-review gates or no-overwrite rules.

- `scripts/subtitle_job_report.py`: combine only explicitly selected stage reports and output files into one hash-bearing status report. Stages not run must be listed as not run; never treat missing reports as successful.
- `scripts/subtitle_delivery.py`: optional ASS export, dubbing worksheet CSV, explicit cue patches, FFmpeg subtitle-track mux, hard-burn and short preview. Rendering depends on the selected FFmpeg build, codecs and target player; inspect the result.

All utilities are optional. Each script is executed independently from a temporary file and cannot assume sibling package files are present. Run the selected script with `--help` before use and pass only explicit user-selected paths. For `subtitle_batch.py` and `subtitle_reprocess.py`, first materialize the exact `scripts/media_pipeline.py` source as a separate temporary script and pass that path with `--pipeline-script`; never assume it is beside the orchestrator or save package scripts into the user project/skill folder. Batch mode repeats `--input` for every selected file; resume requires the exact same inputs in the original order and the same options. Its manifest stores local paths and hashes, so keep it private. Range reprocessing uses explicit `--start`/`--end` seconds and produces a separate result, not an automatic merge. Script reports expose output filenames rather than absolute paths; resolve them only against the exact output directory selected for that run. These utilities do not download models, install packages, search folders, overwrite selected source files, or transfer media to a network service. A missing dependency is a blocker for that local operation, not permission to install or switch to a paid provider. Preserve actual reports and disclose unsupported stages.

## Current implementation boundary

The full-audit candidate contains six Skills and twenty-seven standalone Python scripts. Local foundations include SRT/WebVTT parsing and conversion, deterministic QA, timecode tools, glossary/character reference management, human-reviewed per-recording speaker and visibility maps, optional offline pyannote diarization, temporal coverage auditing against an independent reference, cue-safe localization, media preflight/OCR, a local Faster-Whisper pipeline, collision repair, style inspection, preference profiles, transcript comparison, optional generic TFLite event scoring, generic ONNX character-presence/cue-frame review and optional BandIt v2 speech/music/effects separation. Optional ML adapters require exact user-selected local model assets and pre-installed runtimes; no weights are bundled or downloaded. A11 remains generic event evidence rather than background-music isolation. A12 has an optional local separation path, but anime-domain quality remains untested. A14 is generic presence, not named identity; A06/A15 visibility records require human evidence and approval; A33 coverage audit flags temporal gaps only, not semantic omissions. All 54 approved capabilities remain partial. Real anime-domain ASR/event/visual/separation quality, broad multilingual quality, diarization, voice-character matching, player rendering and end-to-end Agensi file delivery are not established merely by CI or package validation. Keep the capability ledger accurate and never market partial features as complete.
