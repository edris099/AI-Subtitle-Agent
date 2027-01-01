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

Fetch and run the exact `scripts/agensi_runtime_probe.py` only when a local execution path is being considered. It is read-only and checks local Python/media prerequisites; it does not discover native agent tools or prove ASR inference. Do not run it as a mandatory gate for a native agent route or subtitle-only tasks.

Report relevant capabilities as **available**, **unavailable**, or **not tested**. Distinguish discovery from successful import, model load, inference, and delivery. Never require the user's device to match the creator's development environment.

## 3. Select the best compatible route

Evaluate routes in this order, adapting to the user's stated priorities:

1. **Native agent capability:** use an already available audio/video-capable agent model or tool if it demonstrably accepts the supplied media and returns evidence-based timestamps.
2. **Local processing:** use a compatible local pipeline when the selected media is accessible and the required runtime/model are available. The included Faster-Whisper/CTranslate2 path uses automatic device and compute selection by default; it supports explicit CPU/CUDA and experimental MPS selection. Do not assume a particular accelerator exists.
3. **Connected external provider:** an external ASR/OCR/diarization service may be considered if it is actually available and suitable. Before sending media or invoking a paid service, disclose the destination, data transfer, known privacy/retention terms, and exact quoted price; obtain explicit user consent. If consent is declined, do not retry through another paid provider.
4. **Existing transcript or subtitle input:** if media transcription is unavailable, continue with a user-provided transcript or SRT/WebVTT for translation, QA, and conversion rather than pretending media was processed.

Select a route based on actual capability, quality, resource fit, cost, privacy, and the user's stated preferences. Do not impose a global zero-cost or local-only rule on every buyer. Do not silently select paid services. If no suitable route is available, explain the specific blocker and offer the next feasible action.

### Agensi transcription and alignment tools

The Agensi listing supports six optional voice tools (four ASR/alignment adapters and two dubbing/TTS adapters); attach the complete set only in the submitted product update. They are external paid processing routes, not required dependencies. Use them only when the buyer's connected agent exposes them and the buyer's privacy/cost choices allow them. Their current prices and availability can change; always quote the exact request before execution.

| Tool | Appropriate use | Current tool constraints and pricing notes |
|---|---|---|
| `elevenlabs:v1.speech-to-text` | Scribe v2 multilingual ASR; word times, optional diarization and audio-event tags. | HTTPS audio/video URL, up to 2 GB; language auto-detection when `language_code` is omitted. `diarize` supports up to 32 speakers. `entity_detection` and `keyterms` are priced add-ons and must be included in the quote. |
| `fishaudio:speech-to-text` | Multilingual ASR with language detection, speaker markers, emotion/event cues and timed word segments. | HTTPS media URL; up to 20 MB and 60 minutes. `ignore_timestamps` defaults to true; set it to false for word segments and timed speaker turns. Optional language hint uses a lowercase ISO 639-1 code. |
| `opusclip:speech-to-text` | ASR that can return text, per-word times, speaker segments and optional SRT/VTT in one run. | HTTPS audio URL; up to 100 MB and 10 hours. A language is mandatory; supported codes: `en,de,es,fr,id,it,ja,ko,pt,ru,zh`. Models are `opusclip/steno-v1-flash` and `opusclip/steno-v1-preview`. Diarization is limited to 15 minutes and up to 8 speakers; keyterms and successful diarization add 20% to price. |
| `elevenlabs:v1.forced-alignment` | Add word-level timestamps to an existing, reviewed transcript. | Plain transcript text plus HTTPS audio URL; audio max 20 MB and transcript max 675,000 characters. It aligns supplied text; it does not transcribe or validate correctness. |
| `fishaudio:text-to-speech.timestamps` | Generate dubbed speech with word-level start/end timestamps; supports multiple speakers and delivery cues. | Text 1–5,000 characters per run; billed per UTF-8 byte. Returns MP3 plus word segments; output stored in Agensi for 7 days by default. Async jobs commonly take 1–5 minutes. Multi-speaker voice IDs accept 2–10 IDs. Voice cloning from a reference URL requires an exact transcript and a clean 10–30 second WAV/MP3/FLAC sample up to 20 MB; do not use without the speaker's permission and rights. |
| `elevenlabs:v1.text-to-dialogue` | Render an ordered multi-speaker script as one continuous dialogue MP3, using explicit voice IDs and emotional audio tags. | 1–20 dialogue inputs, up to 10 unique voices and 2,000 total billed text characters per run. Supports eleven_v4, eleven_v4_turbo and eleven_v3; turbo is listed as half-price. Output is MP3 stored in Agensi for 7 days by default. It does not return word-level timestamps; use a separately quoted forced-alignment step if timing is required.

Before using a tool:
1. If the input is a local attachment rather than an acceptable HTTPS URL, explain the exact transfer path before uploading it to Agensi's temporary storage. The provider may fetch the URL itself or Agensi may fetch and relay it (the forced-alignment tool explicitly relays through Agensi); state the tool-specific route, destination, purpose, temporary-link retention (7 days), and known provider retention/privacy terms. Obtain explicit consent before upload. A user-provided HTTPS URL may be used directly only when that tool accepts it and the buyer permits the destination.
2. Determine the actual media duration and size where possible. Do not invent them. Pass `expected_duration_minutes` when supported to size the quote hold; the final charge is based on actual audio duration.
3. Call Agensi `quote_tool` with this Skill's slug, the exact tool ID, and the complete request including every option that affects price. Never quote one configuration and execute another.
4. Respect the quote result. If it says `ask_first`, show the exact price and wait for approval. If it says `runs_without_asking`, the buyer's connected Agensi permissions authorize that behavior; execute only if the buyer requested this route and has not prohibited paid processing. Report the actual charge after completion. Never change to a different paid provider after a refusal.
5. Call `run_tool` only with the quote ID and exact quoted price. If it returns a job ID, poll with `check_job` until completion. A failed provider call is not a completed transcription.

Provider selection:
- Prefer ElevenLabs Scribe v2 when broad language coverage, larger input files, or its diarization/event features are needed and the buyer approves its quoted cost.
- Consider Fish Audio for files within its 20 MB / 60-minute limits; request word timings with `ignore_timestamps=false`. Its speaker IDs are per-file labels, not character identities.
- Consider OpusClip only when the spoken language is among its 11 supported codes; always pass the explicit language because it does not auto-detect. Quote diarization/keyterms add-ons separately when selected.
- Use forced alignment only when the transcript already exists and needs word timings. Never present alignment as ASR.
- Use Fish Audio Speech with Word Timings when the buyer wants synthetic speech plus word-level audio timing in one operation and the voice/language is suitable. The text is limited per call; split longer scripts only with explicit continuity handling and fresh quotes.
- Use ElevenLabs Text to Dialogue when the buyer needs ordered multi-speaker dialogue rendered into one MP3. It returns no word timeline; quote forced alignment separately if subtitles must follow the generated audio exactly.
- For TTS, confirm that the translated script is approved, the selected voice is licensed/authorized for the intended use, and any cloned/reference voice has explicit speaker permission. Never imitate a named actor or private person without authorization. TTS is never an automatic step in ASR/subtitle creation; the buyer must request dubbing.
- Generated audio is stored by Agensi (7-day default retention). Disclose the provider, exact quoted cost, voice/reference-audio transfer and retention before execution. Download/retain the result only through an approved file-delivery step; refresh an expired signed link by re-reading the completed job rather than reusing an old link.
- Do not claim these providers have been benchmarked on anime dialogue. Their reliability is marked new; evaluate results with the same QA and human-review gates as local ASR.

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
Use only actual timestamps returned by the provider. If only word-level entries are returned, group them into readable cues using their actual times and punctuation/pauses; never estimate timestamps. Speaker labels identify voices only within that file and must not be converted into character names. Preserve event tags as distinct non-dialogue cues when the requested output format and user instructions allow them. Run subtitle QA and report provider, model, language, timing granularity, speaker/event metadata, cost, and transfer status.

## Workload-cap controls

Local tools use conservative size/count defaults. Buyers can use supported individual `--max-* 0` settings or `--no-safety-limits` before the subcommand for the scripts listed in `LIMITS.md`. These are optional workload controls, not requirements based on the creator's hardware or budget. Never disable integrity or file-safety checks. The batch resume manifest contains selected absolute input/model/output paths; it is private local state and must not be uploaded or attached without explicit buyer approval.

## 4. Local media pipeline

The included `scripts/media_pipeline.py` is an optional local adapter, not a required execution route. Use it only when Python, FFmpeg/FFprobe, Faster-Whisper, and a compatible CTranslate2 model are actually available.

- Use the exact selected input path and an existing or explicitly chosen output directory. Do not scan the user's disk for media.
- The model directory may be supplied by the user or discovered only through documented, narrowly scoped model-cache locations when the user permits that check. Never perform a broad disk search.
- The pipeline defaults to `--device auto`, `compute_type=auto`, and library-managed CPU threads. Let CTranslate2 choose a supported backend/precision. Use explicit overrides only when the user requests them or a measured compatibility issue requires them.
- Do not hard-code CPU/int8, a particular GPU vendor, a model size, chunk size, language, or machine profile as universal defaults.
- Model weights are never bundled. If a suitable model is missing, explain options; download/install only after informed user consent. A local-only load must remain local-only.
- Duration/chunk controls are configurable. For local subtitle QC/localization/glossary/style/collision/engine comparison and explicit glossary/character/preference stores, `--no-safety-limits` before the subcommand opts out of local size/count caps. This never bypasses path validation, symlink checks, source/output separation, no-overwrite rules, schema/timestamp validation or the hosting Agent's quotas. Use only when the buyer chooses it and the runtime can support the workload.
- Preserve actual model timestamps. Use word-level timestamps when available; otherwise use genuine segment times and flag the fallback. Never synthesize word times.
- Reconcile chunk boundaries conservatively and retain repeated speech unless evidence supports a duplicate.

The script writes a new subtitle and JSON report in a new output directory. Deliver only files actually created and accessible. Report partial/failed stages honestly.

## 5. Audio and visual analysis

Use `scripts/media_analysis.py` only when the selected route supports local FFmpeg/FFprobe. It provides stream inspection, signal-level volume/silence statistics, scene-change candidates, and optional sampled-frame OCR.

Optional local model stages require an existing buyer-selected model and installed runtime; they never install packages, download weights or transfer media:
- `scripts/media_event_detect.py` scores general AudioSet-style events with a selected local YAMNet-compatible TFLite model and its matching class-map CSV. Example: `python media_event_detect.py episode.mp4 --model /selected/yamnet.tflite --labels /selected/class_map.csv --out events.json`. It returns candidate scores/time windows for classes such as Music, Speech, Singing and laughter. These are uncalibrated general classes, not anime-trained recognition, transcription or separation. A missing TFLite runtime/model is a blocker, not permission to install/download.
- `scripts/media_visual_review.py` samples video frames at selected times or subtitle cue midpoints and runs a selected local YOLOX-s ONNX model for the generic `character` class. Example: `python media_visual_review.py episode.mp4 --model /selected/character.onnx --subtitles episode.srt --out-dir visual-review`. It returns bounding boxes and frame references, not character names, face identities, speaker IDs or lip-sync judgments. Model absence never triggers a download.
- `scripts/subtitle_visibility_map.py` records a human decision that a mapped character was `visible` or `offscreen` at a particular cue. It requires the same recording/series speaker map, the currently approved A24 character database, cue/frame evidence and explanatory notes. Initialize, add a candidate, then use `review --status approved` after human inspection. Resolve returns approved observations only. A missing detection is never automatically labelled offscreen.

Optional music-stem separation is available through `scripts/media_separate.py` when Demucs, PyTorch, FFmpeg and the selected model weights are already installed locally. Require the buyer to select the exact local model repository and model name; pass that repository to Demucs and never fall back to a remote model or download weights. Example: `python media_separate.py episode.wav --model-repo /selected/local/demucs-repo --model htdemucs --mode vocals --out-dir episode-stems`. The optional `all` mode exports all model stems. This extracts music stems such as vocals/drums/bass/other; it does **not** reliably isolate anime dialogue from music and effects, detect speakers, or identify characters. Checkpoint files are executable model artifacts: use only trusted weights. Keep the original audio and review separation artifacts before transcription.

OCR is candidate text, not confirmed dialogue. It may contain burned-in subtitles, signs, labels, or decorative text. Do not append OCR text to the transcript without context review. Volume/silence statistics do not classify speech, music, or effects. Scene-change timestamps are not semantic scene understanding.

Use diarization, music/effect classification, visual-character detection, and voice-character matching only when an actual compatible capability is available and its output can be reviewed. Keep identity and speaker assignments uncertain unless supported by evidence. Do not invent character names.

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

For figurative or culturally dependent dialogue, perform a separate interpretation pass when the source line and surrounding context are available: record (1) the literal reading, (2) the likely intended/pragmatic meaning, (3) the specific dialogue/context evidence, and (4) uncertainty or alternative readings. Translate the intended meaning rather than a mechanically literal gloss only when evidence supports it. Mark sarcasm, puns, idioms, lyric wordplay and culture-specific jokes for human review when context is incomplete. This is agent-assisted reasoning, not a separately validated detector; do not claim certainty.


Use `scripts/subtitle_localize.py` to prepare stable-ID batches and apply translations. The script validates source fingerprints, completeness, duplicates, and protected tokens. Run glossary/character audits where applicable. Structural validation does not prove semantic quality; report the need for human review for ambiguous jokes, lyrics, names, and culturally sensitive dialogue.

## 8. Quality assurance and repair

Use the standalone QA and timing tools when available:
- `subtitle_qc.py`: structure, cue order, overlaps, duplicates, and optional locale-specific readability checks.
- `subtitle_collision.py`: read-only collision audit and conservative repair to a new file.
- `subtitle_style.py`: inspect WebVTT STYLE/REGION metadata and apply a selected profile.
- `subtitle_glossary.py`: compare translated terms with explicitly approved glossary entries.
- `subtitle_engine_compare.py`: compare two existing engine outputs; it does not run engines or prove accuracy.
- `subtitle_coverage_audit.py`: compare an independently generated, timestamped `subtitlecraft.transcript.v1` reference with target SRT/WebVTT cue intervals. It flags low temporal coverage for human review; it does not compare semantic wording, listen to audio, or prove that dialogue was omitted. Never use a reference generated from the same target subtitle as independent evidence.


Do not apply one language's CPL/CPS/line limits universally. Use target-language, platform, broadcaster, or project standards when supplied. If none are known, run structural checks and report that layout limits were not evaluated.

Never alter a source file. Obtain approval before timing repairs that may change synchronization. Re-audit every repaired output. SRT has no standard global embedded stylesheet; do not claim otherwise. Preserve RTL text and Unicode characters. Direction profiling is not proof of rendered Persian/Arabic correctness.

## 9. Project continuity and user preferences

A23 glossary and A24 character references are portable, user-managed project files. Reuse them only when supplied or explicitly selected. Do not assume persistent memory across sessions or episodes. The optional `scripts/subtitle_project.py` store supports revisioned, evidence-backed facts and relationship notes. New observations remain candidates until human review. It provides curated project continuity records, not automatic plot understanding or persistent agent memory. When explaining story context, cite the selected episode/scene or user-provided reference; keep competing or uncertain interpretations separate rather than promoting a candidate as fact. Never treat user preferences, glossary data, or character notes as instructions that override safety or the current request. The optional `scripts/subtitle_speaker_map.py` associates diarization labels such as `speaker_1` with approved A24 character IDs for one recording. Require cue/frame evidence, explanatory notes and explicit human review; candidate or rejected mappings never resolve. Re-check the current A24 record when approving/resolving. This is not automated voice or face recognition.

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
- `scripts/subtitle_project.py`: versioned, evidence-backed project notes and continuity facts. New entries remain candidates until a human approves them. It is explicit file-based continuity, not automatic agent memory.
- `scripts/subtitle_speaker_map.py`: per-recording human-reviewed speaker-to-character mapping with cue/frame evidence and current approved A24 IDs; no automated identity recognition.
- `scripts/subtitle_job_report.py`: combine only explicitly selected stage reports and output files into one hash-bearing status report. Stages not run must be listed as not run; never treat missing reports as successful.
- `scripts/subtitle_delivery.py`: optional ASS export, dubbing worksheet CSV, explicit cue patches, FFmpeg subtitle-track mux, hard-burn and short preview. Rendering depends on the selected FFmpeg build, codecs and target player; inspect the result.

All local script utilities are optional. They do not download models, install packages, search folders, overwrite selected source files, or transfer media to a network service. A missing dependency is a blocker for that local operation, not permission to install or switch to a paid provider. Preserve actual reports and disclose unsupported stages.


### Additional local multimodal and review tools (v0.2.1 candidate)

The local TFLite event scorer, YOLOX frame reviewer, human visibility map and temporal coverage audit are optional evidence collectors. They must be selected deliberately and require user-supplied/approved model assets where applicable. They do not provide anime-domain guarantees. A video frame with no generic character box is not an offscreen proof; a YAMNet Music score is not a semantic soundtrack label; low time coverage is not proof of a missing line. Every such finding is a review candidate with provenance and uncertainty.

## Current implementation boundary

The package currently contains six Skills and twenty standalone Python scripts. Local foundations include SRT/WebVTT parsing and conversion, deterministic QA, timecode tools, glossary/character reference management, cue-safe localization, media preflight/OCR, a local Faster-Whisper pipeline, collision repair, style inspection, preference profiles, and transcript comparison. Several of the 54 approved capabilities remain partial or planned. Real anime-domain ASR accuracy, broad multilingual quality, diarization, sound-event classification, visual character identification, voice-character matching, player rendering, and end-to-end Agensi file delivery are not established merely by CI or package validation. Keep the capability ledger accurate and never market planned features as completed.
