# Standalone scripts

These scripts are independent programs. Do not combine them through local imports: Agensi executes each selected script from its own temporary file.

## subtitle_qc.py

Commands below are local repository examples:

    python scripts/subtitle_qc.py audit input.srt
    python scripts/subtitle_qc.py audit input.vtt --max-cpl 42 --max-lines 2 --max-cps 17 --report audit.json
    python scripts/subtitle_qc.py convert input.srt --to vtt --out output.vtt
    python scripts/subtitle_qc.py shift input.srt --offset 1.25 --out shifted.srt
    python scripts/subtitle_qc.py scale input.vtt --factor 1.02 --anchor 0 --out retimed.vtt

Reading-speed and layout thresholds are optional and must be selected for the target locale. There are no universal defaults. The JSON audit also includes per-cue Unicode bidirectional direction profiles (RTL/LTR/mixed/neutral); these describe text content only and do not guarantee visual rendering in a particular player. Subtitle text is preserved unchanged.

## subtitle_localize.py

    python scripts/subtitle_localize.py prepare input.srt --out batches.json --target-language Persian --batch-size 40 --context 1
    python scripts/subtitle_localize.py apply input.srt translations.json --out translated.srt

The agent translates cue text and returns a JSON file with exact IDs and source SHA-256 fingerprint. The script rejects missing, duplicate, extra, empty, or stale translations and keeps the original cue timing.

Both scripts use only Python's standard library. They never call a paid API or send user files to a remote service. They write new output files and refuse to replace an existing file unless an explicit overwrite flag is provided.

## agensi_runtime_probe.py

    python scripts/agensi_runtime_probe.py
    python scripts/agensi_runtime_probe.py --media "/exact/user/selected/sample.mp4"

This offline diagnostic reports OS/Python, child-process availability, temporary-directory write access, local FFmpeg/FFprobe and selected module availability. When CTranslate2 can be imported, it also queries supported CPU/CUDA/MPS compute types and visible device counts without loading weights or scanning model caches. With an explicitly selected media path, it asks FFprobe for container, duration and stream metadata. It does not install, download, upload, read environment-variable values, or alter user media. It does not verify model weights, output delivery, transcription accuracy, OCR, diarization or actual resource limits.


## media_pipeline.py

Run only after the actual agent preflight has verified local file access, subprocess execution, FFmpeg/FFprobe, and runtime resources:

    python scripts/media_pipeline.py --input "/exact/selected/episode.mp4" --output-dir "/selected/output" --model-dir "/exact/local/faster-whisper-ct2" --format srt

The output directory must already exist. The model directory must already exist and contain `config.json`, `model.bin`, and `tokenizer.json`; Faster-Whisper must already be installed. The script defaults to CTranslate2 `device=auto` and `compute_type=auto`; `--device cpu|cuda|mps` is the explicit device override. Compute type is selected automatically by the installed backend and has no CLI override. MPS is experimental and explicit-only; CPU threads default to 0 for library-managed sizing. Model loading remains `local_files_only=True`. The script extracts bounded 5-minute mono/16 kHz chunks with 3-second overlap, detects language per chunk unless overridden, and writes to a new `anime-subtitle-*` directory. By default it requests genuine word timestamps, segments cues at sentence endings or gaps over 0.8 seconds, and applies a 6-second maximum cue duration, 42-character generic CPL, and two-line limit. Use `--max-cpl` and optional `--max-cps` to tune locale-specific readability; `--max-word-gap` and `--max-cue-duration` are configurable. If word alignment is unavailable, it falls back to genuine segment timestamps and reports the count. Duration and chunk safeguards default to 6 hours and 1,000 chunks; `--max-duration 0` and `--max-chunks 0` explicitly disable them. Actual Agent time, memory and storage limits still apply. Exit code 0 means success, 3 partial output, and 2 blocked/failed. The JSON report stores only `output.directory_name`, not the absolute output path; combine that name with the exact user-selected `--output-dir` to locate the generated files. No package/model downloads, network transfer, paid service, or source overwrite is permitted. Diarization, OCR, sound-event analysis, translation and visual synchronization are outside this stage.


## media_analysis.py

Run after the agent preflight verifies local file access, FFmpeg/FFprobe and output-directory access:

    python scripts/media_analysis.py --input "/exact/selected/episode.mp4" --output-dir "/selected/output"

This always performs signal-level audio volume/silence assessment and FFmpeg scene-change candidate extraction (bounded to 30 minutes by default). For optional OCR, add `--ocr --ocr-languages eng+jpn`; only language packs already installed in Tesseract are accepted. Missing language data is reported as unavailable; nothing is downloaded. Use `--keep-frames` only when the connected agent can inspect the retained, timestamp-indexed images. Without that flag frames are deleted after OCR. The result is `media-analysis.json` in a new unique output directory. The JSON report uses `output_directory_name` (a relative folder name), not an absolute local path; combine it with the exact selected `--output-dir` to locate the report and retained frames. If the duration limit truncates a longer source, the top-level status is `partial` and `analysis_window.truncated` is `true`. OCR results are raw text candidates and may include burned-in dialogue subtitles; do not automatically merge them into dialogue. Signal-level volume/silence statistics do not classify speech, music or effects.


## media_event_detect.py (A11 — partial generic event scoring)

Run only with an explicitly selected local TFLite model and its matching class-map CSV:

    python scripts/media_event_detect.py episode.mp4 --model /exact/model/yamnet.tflite --labels /exact/model/class-map.csv --out /new/output/audio-events.json

The adapter converts the selected media to temporary 16 kHz mono PCM, scores overlapping model-sized windows, and writes timestamped generic AudioSet candidates. NumPy, FFmpeg and either `tflite_runtime` or TensorFlow Lite must already be installed. The CSV requires contiguous `index` values matching model output columns and unique `display_name` values. Defaults are 6 hours and 10,000 windows; `--max-duration 0` and `--max-windows 0` disable those local caps. The model file and labels must already exist at the selected paths. No cache search, download, package installation, network inference or media upload occurs. Scores are uncalibrated model outputs, not correctness probabilities. Generic `Music` events do not distinguish background music from foreground music or singing, and this tool does not separate audio stems. Keep it as evidence for human review, not as confirmed music captions.


## media_visual_review.py (A14/A34 — partial generic presence and cue-frame review)

Run only when the user selects the video, optional subtitle reference, model and new output folder:

    python scripts/media_visual_review.py episode.mp4 --model /exact/model/character.onnx --subtitles episode.srt --out-dir /new/output/visual-review

The adapter samples selected subtitle cue midpoints (or a bounded uniform interval when subtitles are omitted), extracts frames, runs a single-class YOLOX-s ONNX detector, and writes annotated JPEGs plus `visual-review.json`. The decoder requires an NCHW 1x3x640x640 YOLOX-s model with one generic class. ONNX Runtime, NumPy, OpenCV, FFmpeg and FFprobe must already be installed; the selected ONNX model must already exist. No model download, package installation, cache search, network inference or media upload occurs. The model detects only generic character presence: it does not name characters, detect who is speaking, match voice to face, infer off-screen speech, or judge lip-sync. Bounding boxes and cue-midpoint frames are evidence for human review only. Defaults are 30 minutes and 30 frames; `--max-duration 0` and `--max-frames 0` disable those local caps.


## media_source_separate.py (A12 — partial local speech/music/effects separation)

Run only with the exact official v2-multi checkpoint already present on disk:

    python scripts/media_source_separate.py episode.mp4 --checkpoint "/exact/selected/checkpoint-multi.ckpt" --out-dir "/new/output/separated"

The adapter uses BandIt v2 through the already-installed `bandit-infer` package and produces three 48 kHz float32 WAV stems: `speech.wav`, `music.wav`, and `effects.wav`. It requires the official checkpoint filename, exact 446,680,129-byte size and SHA-256 `abcfccf65446752a057f4a302c941479a54b7560ebf8d7bca039d2ea98e64cfc`. The script passes the exact selected `checkpoint_path` and checksum to `BanditSession`; it never invokes the library's default cache/download path. If the checkpoint is absent or differs, the operation stops. `bandit-infer`, PyTorch, NumPy, FFmpeg and FFprobe must already be installed. No package installation, cache search, model download, external inference or media upload occurs.

The selected input must contain a readable mono or stereo audio stream. Audio is prepared at the model's native 48 kHz rate. The default 10-minute processing cap can be disabled with `--max-duration 0`; the FFmpeg/FFprobe subprocess timeout defaults to one hour and `--timeout 0` disables that inner timeout only. The Agent/runtime can still stop inference or limit RAM/GPU memory. The official multi checkpoint is about 426 MiB and requires compatible CPU/GPU memory. The model weights are CC BY-SA 4.0; cite the BandIt v2 authors and retain the licence when distributing adaptations. Do not copy weights into the buyer package.

The output report contains the checkpoint hash, selected filenames, duration, three stem filenames and limitations. This is a conditional local model path, not an anime-domain quality guarantee. Listen for leakage, artifacts and missed dialogue; compare the resulting speech stem with transcription on the original mix before adopting it. Original media is never changed.

## subtitle_collision.py

Audit first; this command does not change the subtitle:

    python scripts/subtitle_collision.py audit input.srt --report collision-audit.json

Only after the user approves timing repair, create a new output file:

    python scripts/subtitle_collision.py resolve input.srt --out repaired.srt --report collision-report.json
    python scripts/subtitle_collision.py resolve input.vtt --min-gap 0.08 --min-duration 0.8 --out repaired.vtt --report collision-report.json

The `audit` command reports conflicts without altering or creating a repaired subtitle (exit code 1 means conflicts; 0 means clean). The default `resolve` policy trims the end of earlier conflicting cues only when every affected cue retains at least the configured minimum duration (0.8 seconds by default). If that cannot be done safely, the conflict remains and the command returns exit code 3 with a partial report. `--allow-shift` explicitly permits moving later cues forward while retaining their duration; this can reduce synchronization with source audio and must require user approval. The input is never overwritten. The report lists conflict cues, each timing change, unresolved conflicts, and the selected policy. The script is standalone and uses only the Python standard library.


## subtitle_style.py

Inspect presentation metadata without changing the source:

    python scripts/subtitle_style.py inspect input.vtt --report style-report.json

Apply a user-selected profile to a new WebVTT file:

    python scripts/subtitle_style.py apply input.vtt --profile standard --out styled.vtt --report style-report.json

Built-in profiles are `standard`, `high-contrast`, and `compact`. They add an allowlisted WebVTT `STYLE` block and fill only missing `line`, `position`, `size`, and `align` cue settings. Existing custom STYLE/REGION/NOTE blocks, header metadata, cue IDs/settings and inline markup are retained; only a previous SubtitleCraft-managed profile block is replaced. Styling values are standards-based, but actual rendering and installed fonts vary by player and require visual review. The utility does not download fonts, use external CSS, edit SRT global styling, or overwrite the input. SRT inline markup is reported/preserved only.


## subtitle_glossary_store.py

Create a project-scoped glossary file (JSON; no external database or agent-memory service):

    python scripts/subtitle_glossary_store.py init --out series-glossary.json --series-id demo-series --series-name "Demo Series" --source-language ja --target-language fa

Validate it:

    python scripts/subtitle_glossary_store.py validate series-glossary.json

Add a term to a new version. New entries always start as candidates:

    python scripts/subtitle_glossary_store.py add series-glossary.json --entry-json '{"id":"character-name","source":"Name","aliases":["Alias"],"target":"Preferred Translation","target_aliases":[],"category":"character","whole_word":true,"required":true,"notes":"Review context"}' --out series-glossary.next.json

Only after a person reviews and confirms the term, change its state in another new version:

    python scripts/subtitle_glossary_store.py set-status series-glossary.next.json --entry-id character-name --status approved --out series-glossary.approved.json

Allowed categories: `character`, `place`, `term`, `honorific`, `sound`, and `other`. States are `candidate`, `approved`, and `rejected`. Each entry has a stable lowercase ID, canonical source/target, up to 20 source aliases and 20 acceptable target aliases, matching flags, a required-term flag, and review notes. Source terms/aliases must be globally unambiguous. Only approved entries are loaded by `subtitle_glossary.py`; a matching source alias may use the canonical target or one approved target alias. This workflow is file-based: retain and explicitly reuse the JSON file across episodes. All mutations write a new file; no existing glossary is overwritten.


## subtitle_character_store.py

Create a separate project character database (JSON; no external database or agent-memory service):

    python scripts/subtitle_character_store.py init --out characters.json --series-id demo-series --series-name "Demo Series" --source-language ja --target-language fa

Add a character record as a candidate. Names are keyed by lowercase language tags:

    python scripts/subtitle_character_store.py add characters.json --record-json '{"id":"character-naruto","names":{"ja":{"canonical":"ナルト","aliases":["うずまきナルト","Naruto"]},"fa":{"canonical":"ناروتو","aliases":["ناروتو اوزوماکی"]}},"kind":"person","description":"Human-reviewed fictional character profile.","notes":"Review spelling against the series glossary."}' --out characters.candidate.json

After a person confirms the record, approve it in a new version:

    python scripts/subtitle_character_store.py set-status characters.candidate.json --character-id character-naruto --status approved --out characters.approved.json

Validate a file or resolve a name/alias:

    python scripts/subtitle_character_store.py validate characters.approved.json
    python scripts/subtitle_character_store.py resolve characters.approved.json --language fa --name "ناروتو اوزوماکی"

Record edits use `update INPUT --character-id ID --record-json JSON --out NEW.json`; this preserves the review state. Review-state changes require the separate `set-status` command. Kinds are `person`, `animal`, `creature`, and `other`; statuses are `candidate`, `approved`, and `rejected`. Each record has a stable ID, canonical names plus up to 20 aliases per language, a description and notes. Approved names/aliases must be unambiguous per language. Resolution is exact after Unicode NFKC normalization and case folding; there is no fuzzy matching. Candidate matches return `review_required`; rejected records are ignored. All changes write a new database file and never overwrite the selected input. Retain and explicitly reuse the JSON file across episodes. The database does not detect characters in video frames, diarize voices, or infer character relationships.

## subtitle_preferences.py (A30)

Initialize a preference profile only when the user asks to create one:

    python scripts/subtitle_preferences.py init --out preferences.v1.json

Validate and resolve the exact user-selected profile; a project ID is optional and must be explicitly supplied:

    python scripts/subtitle_preferences.py validate preferences.v1.json
    python scripts/subtitle_preferences.py resolve preferences.v1.json --project-id episode-01

Save one explicitly requested preference to a new version:

    python scripts/subtitle_preferences.py set preferences.v1.json --key tone --value-json '"casual"' --out preferences.v2.json
    python scripts/subtitle_preferences.py set preferences.v2.json --key max_cpl --value-json 38 --project-id episode-01 --out preferences.v3.json

Reset all preferences or one project's overrides to a new file:

    python scripts/subtitle_preferences.py reset preferences.v3.json --out preferences.reset.json
    python scripts/subtitle_preferences.py reset preferences.v3.json --project-id episode-01 --out preferences.project-reset.json

Fields: `target_language`, `target_locale`, `tone` (`natural`/`literal`/`formal`/`casual`), `style_profile` (`standard`/`high-contrast`/`compact`), `max_cpl` (10–100), `max_lines` (1–3), `max_cps` (1–60 or null), and `non_speech_policy` (`preserve`/`translate`/`review`). Defaults are inherited by project overrides. Schema version is fixed at 1; each mutation increments the profile `revision`. Every mutation writes a new file and refuses input/output aliasing, existing destinations, and symlinks. Profiles are limited to 1 MB and 500 projects. No profile is searched for or applied automatically; the JSON is user-managed data, not Agensi memory.


## subtitle_engine_compare.py (A31)

Compare two already-produced subtitle outputs; this script never runs or installs ASR engines:

    python scripts/subtitle_engine_compare.py engine-a.srt engine-b.vtt --start 125 --end 145 --label-a local-A --label-b local-B --out comparison.json

Optional user-supplied run metadata:

    python scripts/subtitle_engine_compare.py engine-a.srt engine-b.srt --out comparison.json --metadata-a run-a.json --metadata-b run-b.json

Each metadata JSON object may contain only: `engine`, `model`, `language`, `device`, `elapsed_seconds`, `peak_memory_mb`, `cpu_seconds`, `cpu_percent`. Values are provenance supplied by the user; the comparison tool does not verify or measure them.

The report includes SHA-256 fingerprints of transcript inputs, temporal-overlap alignment groups, literal text agreements/disagreements, unmatched cues, split/merged segmentation, timing-span deltas, optional supplied metric deltas, and bounded details. A time window is optional at CLI level; prefer an explicitly user-selected difficult segment for A31 review. Inputs are never changed. The alignment is heuristic and may mis-group transcript cues; unmatched cues are not proof of omitted speech, text agreement is not semantic accuracy, and the tool does not rank or select an engine. It does not execute or benchmark ASR.


## subtitle_delivery.py (A17, A18, A35–A38)

SRT/VTT parsing defaults to 100 MiB and 250,000 cues; pass `--max-input-bytes 0` and/or `--max-cues 0` to disable those explicit safety guards.

Convert SRT/WebVTT to ASS, prepare a dubbing/voice-over worksheet, apply explicit cue edits from a JSON patch, mux subtitles as a separate media track, burn subtitles into a new video, or create a short burned-in preview.

    python scripts/subtitle_delivery.py to-ass input.srt --out output.ass --font Arial --font-size 48
    python scripts/subtitle_delivery.py dubbing-csv input.vtt --out dubbing.csv
    python scripts/subtitle_delivery.py edit input.srt --patch approved-edits.json --out edited.srt
    python scripts/subtitle_delivery.py mux episode.mp4 subtitles.srt --out episode-subtitled.mp4 --subtitle-codec mov_text --language fa
    python scripts/subtitle_delivery.py burn episode.mp4 subtitles.srt --out preview-burned.mp4
    python scripts/subtitle_delivery.py preview episode.mp4 subtitles.srt --seek 120 --duration 30 --out preview-120s.mp4

The input media/subtitle files are read-only. All destinations must be new paths inside existing directories. FFmpeg commands use argument arrays (no shell) and a bounded diagnostic stream; --timeout 0 explicitly disables the inner timeout, while the outer Agent may still stop the job. The JSON patch limit defaults to 5 MiB and --max-patch-bytes 0 disables it. Partial media files after interruption or failure are not deliverable and may need manual removal. Subtitle burn-in requires FFmpeg's subtitles filter and its rendering dependencies (commonly libass); verify with the exact installed FFmpeg build. mux uses stream copy and a selectable subtitle codec; codec/container compatibility is the user's responsibility and failures are reported. ASS export preserves cue timing and basic italic/bold/underline markup, but does not reproduce every WebVTT region, CSS, animation or player-specific style. Dubbing CSV contains blank speaker/delivery/translation columns for human or agent completion; it does not invent speakers or generate voice audio. Cue edits are explicit, ordered JSON operations and are written to a new file.


## subtitle_project.py (A01, A07, A25)

Create an explicit series/project continuity file:

    python scripts/subtitle_project.py init --out series.project.json --project-id demo-series --series-name "Demo Series" --source-language ja --target-language fa

Add an evidence-backed project fact or episode summary as a candidate:

    python scripts/subtitle_project.py add-fact series.project.json --item-json '{"id":"artifact-origin","text":"The artifact was recovered in the northern temple.","evidence":["episode-01 cue 122","user-approved episode notes"]}' --out series.project.v2.json

Add a relationship candidate (both character IDs must already be human-reviewed in the character database):

    python scripts/subtitle_project.py add-relationship series.project.v2.json --characters characters.v2.json --item-json '{"id":"a-trusts-b","from_character_id":"character-a","to_character_id":"character-b","relation":"trusts","text":"A trusts B.","evidence":["episode-02 00:10:14–00:10:22"]}' --out series.project.v3.json

After human review, approve or reject an item in a new version:

    python scripts/subtitle_project.py set-status series.project.v3.json --item-id a-trusts-b --status approved --characters characters.v2.json --out series.project.v4.json

Update or remove a project item into a new version. Content edits require reapproval:

    python scripts/subtitle_project.py update-item series.project.v4.json --item-id a-trusts-b --characters characters.v2.json --item-json '{"id":"a-trusts-b","kind":"relationship","from_character_id":"character-a","to_character_id":"character-b","relation":"trusts","text":"A trusts B after the rescue.","evidence":["episode-03 cue 220"]}' --out series.project.v5.json
    python scripts/subtitle_project.py remove-item series.project.v5.json --item-id a-trusts-b --out series.project.v6.json

Resolve only approved context:

    python scripts/subtitle_project.py resolve series.project.v4.json --query "artifact" --characters characters.v2.json
    python scripts/subtitle_project.py list series.project.v4.json --status candidate

New items always start as candidates and require non-empty evidence references. Relationship endpoints are checked against the explicitly selected A24 database and must both be approved; resolve excludes relationships unless --characters is supplied. Project JSON defaults to 10 MiB; A24 character databases default to 2 MiB and 300 records. Use --max-file-bytes 0, --max-character-file-bytes 0 and --max-characters 0 to disable these local caps. Relationship additions, updates and approvals require the current A24 database; relationship edits are re-reviewed as candidates. The store does not infer plot facts or relationships. It is a user-managed JSON file, not an Agensi memory service; explicitly retain/reuse it across episodes and sessions. Every mutation writes a new file, increments the revision, refuses overwrite, and keeps the original unchanged.


## subtitle_job_report.py (C16)

Aggregate only exact stage-report and output files selected by the user. Supply each stage as name=path and each output as role=path. The utility records file names, sizes and SHA-256 hashes, preserves each selected JSON report, normalizes known statuses, and marks unknown status evidence as partial rather than claiming success.

    python scripts/subtitle_job_report.py --stage pipeline=report.json --stage analysis=media-analysis.json --stage qa=qa-report.json --not-run diarization --not-run sound_events --input-media episode.mp4 --output-file subtitle=subtitles.srt --out final-job-report.json

The report does not execute processing or upload media. Stage reports default to a 20 MiB per-file limit; --max-stage-bytes 0 disables it. Only explicitly supplied paths are read. Unknown or missing status makes the overall job partial; failed/blocked stages make it failed.


Full list of workload defaults and fixed safety bounds: ../LIMITS.md.


## subtitle_batch.py (C14/A28/A29)

Run sequentially over only the exact paths the user selects:

    python scripts/subtitle_batch.py batch --input episode-01.mp4 --input episode-02.mp4 --manifest project.batch.json --pipeline-script scripts/media_pipeline.py --model-dir /exact/model --output-dir /selected/output

After interruption, ask the user to select the same files again in the same order. Resume with the same model, output, processing options and pipeline script:

    python scripts/subtitle_batch.py resume --input episode-01.mp4 --input episode-02.mp4 --manifest project.batch.json --pipeline-script scripts/media_pipeline.py --model-dir /exact/model --output-dir /selected/output

The manifest records absolute paths and SHA-256 hashes; keep it private. Resume refuses changed paths/order/options and skips changed or missing source files. Processing is sequential, checkpoints at file boundaries, and an interrupted file restarts from the beginning. It does not scan folders or parallelize work. Per-file --job-timeout 0 disables the wrapper timeout; outer Agent limits still apply. The underlying pipeline duration and chunk-count defaults are 6 hours and 1,000; --max-duration 0 and --max-chunks 0 explicitly disable them.

## subtitle_reprocess.py (A27)

Reprocess one explicitly selected audio interval, keeping its output on the original timeline:

    python scripts/subtitle_reprocess.py episode.mp4 --start 120 --end 145 --pipeline-script scripts/media_pipeline.py --model-dir /exact/model --output-dir /selected/output --format srt

The script extracts only the requested range, runs the existing local pipeline, shifts resulting subtitle timestamps by the range start, and writes a separate subtitle/report. It does not merge or replace the full-episode subtitle automatically. The source media remains unchanged.

## media_enhance.py (A10 — partial foundation)

Create an optional denoised copy:

    python scripts/media_enhance.py noisy.wav --out cleaned.wav --noise-reduction 12 --noise-floor -50

This uses FFmpeg's afftdn FFT filter and outputs mono 16 kHz PCM WAV. It is not AI enhancement, music removal, source separation or speech extraction. Aggressive settings may damage dialogue. Preserve the original and let the user compare/choose which file to transcribe. No packages or models are installed.

## subtitle_edit.py (A36 — source-locked human review)

Prepare a review file, let the user edit cue text or times, then apply it to a new subtitle:

    python scripts/subtitle_edit.py prepare input.srt --out review.json
    python scripts/subtitle_edit.py apply input.srt review.json --out reviewed.srt --report edit-report.json

Application verifies the source SHA-256, exact cue IDs/order, cue count and time validity; it rejects stale/altered review data and does not overwrite the source. It supports SRT/WebVTT and preserves WebVTT cue identifiers/settings and metadata blocks in tested cases. It is a file-based workflow, not an interactive GUI. The default 20 MiB input and 100,000 cue caps can be independently disabled with --max-input-bytes 0 and --max-cues 0; actual Agent resource limits still apply.

All four utilities are standalone and must be fetched/executed exactly as shipped. Do not import sibling scripts or assume the package is unpacked in a persistent folder.


## transcript_to_subtitle.py

Validate the normalized `subtitlecraft.transcript.v1` JSON format and deterministically render SRT or WebVTT using the supplied segment timestamps. The converter rejects duplicate JSON keys, invalid/non-finite times, unsorted segment starts, duplicate cue IDs, missing text, and word timings outside their parent cue. It does not guess timestamps or create cue boundaries from raw provider-specific output. Use `--report report.json` for input/output SHA-256, language, speakers, word-timestamp coverage and limitations. Speaker labels are metadata by default; `--include-speakers` explicitly prefixes them in cue text. Input bytes and segment count can be configured, with `0` disabling each local cap.



## media_diarize.py (C03/A08 — optional offline speaker turns)

Run only with an explicitly selected, already-present local pyannote pipeline directory:

    python scripts/media_diarize.py episode.mp4 --pipeline "/exact/local/pyannote-pipeline" --out diarization.json

The directory must contain a valid `config.yaml` and every model asset referenced by it. The package, PyTorch and pyannote.audio must already be installed. The adapter sets Hugging Face/Transformers offline and telemetry/token-disabling flags only during model load and inference, then restores the process environment. No login token, model download, package install or network transfer is performed. Missing model assets are a blocker. The output contains recording-scoped speaker IDs and timed turns; overlapping intervals are preserved. It does not transcribe words, identify character names or match speakers to faces. The default duration cap is 6 hours; `--max-duration 0` disables it. FFmpeg/FFprobe timeout defaults to 900 seconds; `--timeout 0` disables the child-process timeout only. Truncated analysis is reported as partial.

Respect the selected model's access terms and licence. Some pyannote checkpoints require a prior user-accepted model-card agreement. Do not automate model acquisition or ask for access tokens.

## subtitle_coverage_audit.py (A33 — temporal coverage candidate review)

Compare target SRT/WebVTT timing with an independently produced normalized reference transcript:

    python scripts/subtitle_coverage_audit.py --reference independent-transcript.json --subtitles target.srt --out coverage-report.json

The reference must use `subtitlecraft.transcript.v1` and contain independently derived timed segments. The audit measures how much of each reference segment overlaps any target cue and flags low-coverage segments for human review. It does not recognize speech, compare meaning, or prove omitted dialogue; an incomplete reference cannot reveal its own omissions. Overlapping target cue intervals are counted once. The default reference/cue comparison budget is 5,000,000 pairs; `--max-pairs 0` disables it. Input-byte and segment limits can be independently disabled with `--max-bytes 0` and `--max-segments 0`.

## subtitle_visibility_map.py (A06/A15 — human-reviewed per-cue visibility)

Create an empty per-recording map, then add a candidate observation only after the user/agent has reviewed selected frame evidence:

    python scripts/subtitle_visibility_map.py init --out visibility.json --recording-id episode-01 --series-name "Series"
    python scripts/subtitle_visibility_map.py add visibility.json --out visibility-candidate.json --observation-id obs-001 --speaker-id speaker_1 --character-id character_01 --speaker-map approved-speaker-map.json --characters approved-characters.json --cue-ref cue:12 --visibility visible --evidence frame:00:01:20.400 --notes "Human-reviewed frame shows the approved character."
    python scripts/subtitle_visibility_map.py review visibility-candidate.json --out visibility-approved.json --observation-id obs-001 --status approved --speaker-map approved-speaker-map.json --characters approved-characters.json

The store does not inspect frames or detect people. It accepts only frame references and human notes; additions remain candidates. Approval rechecks the current per-recording speaker map and approved A24 character database. The same speaker can have only one approved visibility decision per cue. This records visual context; it does not infer voice identity, off-screen status or lip-sync.

