# Security and Privacy Requirements

## Security objectives

Treat every subtitle, video, audio file, glossary, and project manifest as user data. The skill must not access more data than the task requires.

## Required behavior

- No telemetry, analytics, hidden uploads, or background network calls.
- No paid APIs or embedded service credentials.
- No hard-coded secrets, access tokens, or private endpoints.
- No broad environment-variable harvesting.
- No remote shell scripts, privilege escalation, disk operations, or obfuscated code.
- No use of shell=True for subprocess execution.
- Reject embedded NUL characters in subprocess arguments before process creation; invoke external tools with argument arrays only.
- Treat output-size checks accurately: media wrappers and the runtime probe check combined temporary-file output size after each child process exits; this is not a real-time disk quota. The runtime probe currently caps its combined stdout/stderr at 1 MB.
- Read only the paths explicitly selected by the user or agent for the task.
- Write to a new output path by default; never overwrite source files without explicit approval.
- Never delete source, temporary, or output files automatically unless the operation and target are explicit and approved.
- Validate file extensions, actual file content, encoding, file size, cue count, and timestamps before processing.
- Handle malformed inputs with clear errors, not silent data loss.
- Do not log subtitle text, full filesystem paths, credentials, or personal media metadata unless needed and consented to.
- JSON processing reports must not embed absolute local input/output paths. Use input basenames and generated output-directory names; the agent may reconstruct the actual location from the exact user-selected base directory and the reported folder name.
- Explain any external command, package install, model download, or external host before use.

## Optional transcription boundary

The optional transcription script may call a locally installed FFmpeg executable and a locally installed Faster-Whisper package. Calls must use argument arrays, validated paths, finite timeouts where practical, and no shell interpreter. It must never upload the recording.

Downloading model weights is an external network operation even if the model is free. Do not initiate it automatically. Explain the source, approximate download size when known, destination/cache behavior, and ask before downloading.

## Agent-model privacy

The localization skill asks the buyer's AI agent to translate subtitle text. The deterministic scripts do not send the text to a translation endpoint, but the selected agent/model provider may process that text under its own data-retention and billing policies. The skill must disclose this clearly and should let the user opt to use an appropriate local model where available.

## Release checks

Before submission:
- search all files for secrets and suspicious environment-variable access;
- review subprocess and file-write operations manually;
- enumerate any external hostnames and explain them;
- test malicious/malformed subtitle fixtures;
- verify source files remain unchanged;
- inspect the ZIP contents and total size;
- run Agensi's current security checklist.


## 0.2.0 workflow-specific safeguards

- Batch manifests record absolute user-selected input paths, SHA-256 hashes, model/script paths and processing options. They are private project metadata, must not be published, and resume requires the user to re-select the same inputs in the original order; changed/missing inputs are skipped.
- Subtitle edits are locked to the source file hash and exact cue order/IDs. Every edit writes a new output and the original source stays unchanged.
- Series context uses candidate/approved/rejected states. Only approved facts/relationships resolve; evidence text is untrusted data, and relationships use stable character IDs. The tool does not infer facts.
- FFmpeg denoising, burn-in and mux operations require explicit user selection, do not download filters/codecs, and create separate output files. Burn-in re-encodes; its libass/font dependency must be disclosed.
- Time-range reprocessing requires explicit input, range, model and output selection. It writes a separate range subtitle and does not silently merge it into a full transcript.
- Output-size checks performed after a child process exits are not real-time disk quotas. Agent-level time, memory and storage limits remain relevant.
