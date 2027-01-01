# Security and Privacy Requirements

## Security objectives

Treat every subtitle, video, audio file, glossary, and project manifest as user data. The skill must not access more data than the task requires.

## Required behavior

- No telemetry, analytics, hidden uploads, or background network calls.
- No paid APIs, paid Agensi tools, third-party ASR providers or external media-upload routes. The product may use only an already-included native Agent capability with no incremental charge, local tools/models already available, or user-supplied transcript data.
- No hard-coded secrets, access tokens, or private endpoints.
- No broad environment-variable harvesting.
- No remote shell scripts, privilege escalation, disk operations, or obfuscated code.
- No use of shell=True for subprocess execution.
- Reject embedded NUL characters in subprocess arguments before process creation; invoke external tools with argument arrays only.
- Treat output-size checks accurately: media wrappers and the runtime probe check combined temporary-file output size after each child process exits; this is not a real-time disk quota. The runtime probe currently caps its combined stdout/stderr at 1 MB.
- Read only the paths explicitly selected by the user or agent for the task.
- Write to a new output path by default; never overwrite source files without explicit approval.
- Never delete user source or previously existing output files. A script may clean up only temporary files/directories it created for its own operation, after ensuring no user data is stored there.
- Validate file extensions, actual file content, encoding, file size, cue count, JSON schema/duplicate keys, cue identifiers, finite timestamps, chronology and parent/child time bounds before processing.
- Handle malformed inputs with clear errors, not silent data loss.
- Do not log subtitle text, full filesystem paths, credentials, or personal media metadata unless needed and consented to.
- JSON processing reports must not embed absolute local input/output paths. Use input basenames and generated output-directory names; the agent may reconstruct the actual location from the exact user-selected base directory and the reported folder name.
- Explain any external command, package install, model download, or external host before use.

## Optional transcription boundary

The optional local transcription script may call a locally installed FFmpeg executable and a locally installed Faster-Whisper package. Calls must use argument arrays, validated paths, local-file protocol restrictions, configurable timeouts where supported, and no shell interpreter. It must never upload the recording. External Agensi ASR/alignment tools and third-party transcription services are not part of this zero-cost product and must never be invoked.

Downloading model weights is an external network operation even if the model is free. Do not initiate it automatically. Explain the source, approximate download size when known, destination/cache behavior, and ask before downloading.

## Agent-model privacy

The localization skill may use only a language model already included in the connected Agent access with no additional per-use fee, or a local model already available to the user. The deterministic scripts never send subtitle text to a third-party translation endpoint. If no no-extra-charge model is available, use a user-supplied translation or report the limitation.

## Release checks

Before submission:
- search all files for secrets and suspicious environment-variable access;
- review subprocess and file-write operations manually;
- enumerate any external hostnames and explain them;
- test malicious/malformed subtitle fixtures;
- verify source files remain unchanged;
- inspect the ZIP contents and total size;
- run Agensi's current security checklist.


## v0.2.1 workflow-specific safeguards

- The transcript converter accepts only the canonical normalized transcript schema, rejects duplicate JSON keys and non-finite/invalid timestamps, validates word times against the parent segment, and refuses to overwrite existing output files.
- The edit workflow locks changes to the exact source SHA-256 and original cue ID/order, bounds edit JSON size and removes a newly written subtitle if a requested report cannot be written.
- The project store and selected A24 character database reject duplicate JSON keys and require explicit evidence for continuity facts; new items are candidates, not trusted facts.
- Batch manifests, pipeline reports, stage reports, delivery patches and character updates reject duplicate JSON keys. Batch resume requires explicit re-selection of exact inputs and hashes to detect changed/missing media. Manifests contain local paths and must be treated as private.
- CLI/JSON reports expose output basenames and generated directory names, not absolute local paths; the agent resolves them only against the exact user-selected output directory.
- Local FFmpeg/FFprobe processing uses the file protocol allowlist for selected media. Child processes use argument arrays and shell=False. Never treat protocol allowlisting as proof that arbitrary media is safe to decode.
- Denoising, editing, targeted reprocessing, muxing and burn-in create new outputs; original media/subtitles remain unchanged.


## FFmpeg demuxer isolation (0.2.1)

All FFmpeg/FFprobe entrypoints that inspect user media use explicit file-protocol and demuxer allowlists. Mux uses a separate allowlist for subtitle inputs. Burn/preview validates SRT/WebVTT/ASS/SSA and rejects HLS, concat, DASH, remote URLs and nested `file://` references before passing a subtitle to the FFmpeg filter. CI includes an FFmpeg-enabled test job with a playlist pointing at a local file outside the user's selected media path.

The optional TFLite/ONNX analysis scripts use only exact user-selected local models and class maps. ONNX provider selection excludes remote/Azure execution. FFmpeg/FFprobe inputs are constrained by file protocol and explicit demuxer allowlists. No inference provider, model download or third-party transfer is permitted.

## Offline diarization model boundary

`media_diarize.py` requires an explicitly selected local pipeline directory and rejects a symlinked root or symlinked model assets. It enables Hugging Face/Transformers offline flags and telemetry-disable flags before importing pyannote, supplies no access token, and never invokes a remote model identifier. Model files are not bundled. Only use a model directory that the user trusts and is licensed to use.


## Offline diarization model boundary

`media_diarize.py` requires an explicitly selected local pipeline directory and rejects a symlinked root or symlinked model assets. It enables Hugging Face/Transformers offline flags and telemetry-disable flags before importing pyannote, supplies no access token, and never invokes a remote model identifier. Model files are not bundled. Only use a model directory that the user trusts and is licensed to use.


## Offline Demucs model boundary

`media_source_separate.py` requires a selected local Demucs repository, rejects symlinked model assets, validates the selected model name and verifies a `.th` checkpoint or `.yaml` bag plus local bag references. It supplies the explicit local repository path to Demucs, never falls back to the default remote repo, converts media to a temporary WAV through file-protocol/demuxer allowlists before the model reads it, and writes to a new output directory. Model files are not bundled or downloaded. Model serialization/checkpoint files must come from a source the user trusts and is licensed to use.


## Offline audio-emotion model boundary

`media_emotion_detect.py` requires a selected local model directory and rejects symbolic links and missing weight/config files. It uses `local_files_only=True`, disables remote code, enables Hugging Face/Transformers offline flags, and points cache variables at a new empty temporary directory. The script supplies no token, does not inspect the user's shared cache, and makes no model download or remote call. Model files are not bundled. All model scores are uncalibrated candidates, not factual emotion labels.


## Private output files

Project-context revisions, speaker-map revisions, edited subtitle files, delivered subtitle outputs and dubbing worksheets are created with exclusive file creation and POSIX mode `0600` where supported. Existing paths are not overwritten. This reduces accidental cross-user disclosure on shared local systems; the outer Agent may still control file visibility and delivery permissions.
