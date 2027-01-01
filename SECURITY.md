# Security and Privacy Requirements

## Security objectives

Treat every subtitle, video, audio file, glossary, and project manifest as user data. The skill must not access more data than the task requires.

## Required behavior

- No telemetry, analytics, hidden uploads, or background network calls.
- No silent paid APIs, paid Agensi tools, third-party ASR providers or media uploads. Local/native tools and user-supplied transcripts are preferred. A provider route may be offered only when actually exposed by the buyer's connected Agent, with provider, destination, purpose, known data handling/retention and exact price disclosed and explicit buyer approval obtained before transfer or paid use.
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

The optional local transcription script may call a locally installed FFmpeg executable and a locally installed Faster-Whisper package. Calls must use argument arrays, validated paths, local-file protocol restrictions, configurable timeouts where supported, and no shell interpreter. It must never upload the recording. External Agensi ASR/alignment tools and third-party transcription services are optional, not dependencies; use them only when actually exposed by the connected Agent and after the required disclosure and explicit buyer approval.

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

The optional TFLite/ONNX analysis scripts use only exact user-selected local models and class maps. ONNX provider selection excludes remote/Azure execution. FFmpeg/FFprobe inputs are constrained by file protocol and explicit demuxer allowlists. These local adapters do not call inference providers, download model files or transfer data to third parties; any separate external capability exposed by the buyer's Agent is governed by the disclosure and explicit-consent rule above.

## Offline diarization model boundary

`media_diarize.py` requires an explicitly selected local pipeline directory and rejects a symlinked root or symlinked model assets. It enables Hugging Face/Transformers offline flags and telemetry-disable flags before importing pyannote, supplies no access token, and never invokes a remote model identifier. Model files are not bundled. Only use a model directory that the user trusts and is licensed to use.

## Local source-separation safeguards (A12)

`media_separate.py` accepts only an explicitly selected audio path and a local Demucs model repository; it rejects symlinked source/model paths, requires the named local model and passes the repository via Demucs `--repo`. This selects Demucs' `LocalRepo` loader and avoids its remote model catalogue. The wrapper accepts standard checksum-suffixed `.th` names only with a non-empty lowercase hexadecimal SHA-256 prefix and explicitly selected YAML bags. Model-directory scanning is hard-limited to 512 entries and each YAML bag to 256 KiB; these limits cannot be disabled. A checksum suffix does not authenticate model provenance. The upstream Demucs loader uses PyTorch `torch.load`, whose unpickler must not be used on untrusted model files; only load independently trusted, licensed checkpoints. The wrapper does not install packages, download weights, upload media or overwrite source/output files. The model package must already be installed. Child stdout/stderr are drained concurrently and capped while running; total stem output is monitored against a default 4 GiB limit. `--max-diagnostic-bytes 0`, `--max-output-bytes 0` and `--timeout 0` disable individual local caps only after the user is informed of resource/storage consequences.

Only use Demucs `.th` checkpoints and `.yaml` model bags from trusted, licensed sources. Serialized PyTorch checkpoints are executable-risk inputs; never select untrusted model files. Outputs are estimates, may leak sources, and must be reviewed against the original audio. This wrapper is not a validated dialogue/music/effect separator.
