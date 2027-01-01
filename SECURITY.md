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


## 0.2.1 hardening

- Reject duplicate JSON keys in manifests, pipeline/stage reports, character databases, project updates and delivery/edit patches.
- User-facing reports expose selected output filenames rather than absolute local paths; exact local paths remain only in user-managed resume manifests where required.
- Failed writes remove partial new outputs; source files remain unchanged.
- Validate cue IDs, speaker labels and blank-line boundaries before rendering subtitle text.
- No paid Agensi tool, hosted provider, API or subscription is part of the product baseline.