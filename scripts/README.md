# Standalone scripts

These scripts are independent programs. Do not combine them through local imports: Agensi executes each selected script from its own temporary file.

## subtitle_qc.py

Commands below are local repository examples:

    python scripts/subtitle_qc.py audit input.srt
    python scripts/subtitle_qc.py audit input.vtt --max-cpl 42 --max-lines 2 --max-cps 17 --report audit.json
    python scripts/subtitle_qc.py convert input.srt --to vtt --out output.vtt
    python scripts/subtitle_qc.py shift input.srt --offset 1.25 --out shifted.srt
    python scripts/subtitle_qc.py scale input.vtt --factor 1.02 --anchor 0 --out retimed.vtt

Reading-speed and layout thresholds are optional and must be selected for the target locale. There are no universal defaults.

## subtitle_localize.py

    python scripts/subtitle_localize.py prepare input.srt --out batches.json --target-language Persian --batch-size 40 --context 1
    python scripts/subtitle_localize.py apply input.srt translations.json --out translated.srt

The agent translates cue text and returns a JSON file with exact IDs and source SHA-256 fingerprint. The script rejects missing, duplicate, extra, empty, or stale translations and keeps the original cue timing.

Both scripts use only Python's standard library. They never call a paid API or send user files to a remote service. They write new output files and refuse to replace an existing file unless an explicit overwrite flag is provided.

## agensi_runtime_probe.py

    python scripts/agensi_runtime_probe.py
    python scripts/agensi_runtime_probe.py --media "/exact/user/selected/sample.mp4"

This offline diagnostic reports OS/Python, child-process availability, temporary-directory write access, local FFmpeg/FFprobe and selected module availability. With an explicitly selected media path, it asks FFprobe for container, duration and stream metadata. It does not install, download, upload, read environment-variable values, or alter user media. It does not verify model weights, output delivery, transcription accuracy, OCR, diarization or actual resource limits.


## media_pipeline.py

Run only after the actual agent preflight has verified local file access, subprocess execution, FFmpeg/FFprobe, and runtime resources:

    python scripts/media_pipeline.py --input "/exact/selected/episode.mp4" --output-dir "/selected/output" --model-dir "/exact/local/faster-whisper-ct2" --format srt

The output directory must already exist. The model directory must already exist and contain `config.json`, `model.bin`, and `tokenizer.json`; Faster-Whisper must already be installed. The script forces CPU/int8 and `local_files_only=True`, extracts bounded 5-minute mono/16 kHz chunks with 3-second overlap, detects language per chunk unless overridden, and writes to a new `anime-subtitle-*` directory. It creates a subtitle only when actual timed segments exist and writes a processing report. Exit code 0 means success, 3 partial output, and 2 blocked/failed. No package/model downloads, network transfer, paid service, or source overwrite is permitted. Diarization, OCR, sound-event analysis, translation and visual synchronization are outside this stage.
