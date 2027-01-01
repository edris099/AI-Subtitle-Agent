# Security and Privacy Requirements

## Security objectives

Treat every subtitle, video, audio file, glossary, and project manifest as user data. The skill must not access more data than the task requires.

## Required behavior

- No telemetry, analytics, hidden uploads, or background network calls.
- No embedded paid API credentials or hard-coded provider keys. Connected provider tools may be used only through declared Agensi integrations with buyer-directed approval.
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

The optional local transcription script may call a locally installed FFmpeg executable and a locally installed Faster-Whisper package. Calls must use argument arrays, validated paths, local-file protocol restrictions, finite configurable timeouts where supported, and no shell interpreter. It must never upload the recording. External Agensi ASR/alignment tools are a separate consent-gated route: disclose provider, destination, purpose, known retention/privacy details and the exact quote before media upload/relay or paid execution.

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


## v0.2.1 workflow-specific safeguards

- The transcript converter accepts only the canonical normalized transcript schema, rejects duplicate JSON keys and non-finite/invalid timestamps, validates word times against the parent segment, and refuses to overwrite existing output files.
- The edit workflow locks changes to the exact source SHA-256 and original cue ID/order, bounds edit JSON size and removes a newly written subtitle if a requested report cannot be written.
- The project store rejects duplicate JSON keys and requires explicit evidence for continuity facts; new items are candidates, not trusted facts.
- Batch resume requires explicit re-selection of exact inputs and hashes to detect changed/missing media. Manifests contain local paths and must be treated as private.
- Local FFmpeg/FFprobe processing uses the file protocol allowlist for selected media. Child processes use argument arrays and shell=False. Never treat protocol allowlisting as proof that arbitrary media is safe to decode.
- Denoising, editing, targeted reprocessing, muxing and burn-in create new outputs; original media/subtitles remain unchanged.


- `--no-safety-limits` disables only documented processing caps. It does not bypass path/symlink validation, source/destination separation, no-overwrite checks, JSON/schema validation, timestamp checks or SHA-256 source matching.
- Batch manifests contain absolute user-selected media, model, pipeline and output paths for resume verification. They are private local state; do not log, upload, attach or relay them unless the user explicitly asks and approves.
- Structured JSON reports use basenames rather than absolute paths. Resolve a basename only against the explicitly selected output directory; never search for a matching file elsewhere.


- Batch checkpoint manifests contain absolute selected media/model/output paths. They are created with owner-only POSIX mode 0600; atomic checkpoints preserve private temporary-file permissions. Treat them as private local state and never attach/upload without explicit user approval.
- `subtitle_speaker_map.py` writes new mapping revisions with owner-only POSIX mode 0600. Evidence references must be cue/frame identifiers rather than local file paths. A mapping only resolves a character after a human approves it against the currently selected A24 character database.


## Local multimodal model and evidence safeguards

- The audio-event and visual-review scripts use only explicitly selected local model files and already-installed runtimes. They have no model-download, network-inference or dependency-install fallback.
- ONNX/TFLite model files and PyTorch checkpoints are executable or complex parser inputs. Use trusted model artifacts; validate checksums/provenance when the source provides them. Do not accept model files from untrusted sources as harmless data.
- `media_visual_review.py` stores annotated video frames in a new owner-only POSIX directory (mode 0700); the frame images and reports may depict people or copyrighted content. Keep them local/private and do not upload or attach without explicit user approval. Windows security follows the host user's ACL policy.
- `media_event_detect.py` and `subtitle_coverage_audit.py` create owner-only POSIX JSON reports (mode 0600). Coverage reports may contain full reference transcript text; handle them as sensitive user data.
- The visibility map only stores cue/frame references, not local file paths, and is tied to the same recording/series and current approved speaker map/A24 record. No detection is never treated as proof of an offscreen speaker.
- Event scores, generic bounding boxes and temporal gaps are candidate signals. They must not be promoted into identity, emotion, missing-dialogue or synchronization facts without human/evidence review.
