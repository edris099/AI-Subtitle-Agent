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
- The project store and selected A24 character database reject duplicate JSON keys and require explicit evidence for continuity facts; new items are candidates, not trusted facts.
- Batch manifests, pipeline reports, stage reports, delivery patches and character updates reject duplicate JSON keys. Batch resume requires explicit re-selection of exact inputs and hashes to detect changed/missing media. Manifests contain local paths and must be treated as private.
- CLI/JSON reports expose output basenames and generated directory names, not absolute local paths; the agent resolves them only against the exact user-selected output directory.
- Local FFmpeg/FFprobe processing uses the file protocol allowlist for selected media. Child processes use argument arrays and shell=False. Never treat protocol allowlisting as proof that arbitrary media is safe to decode.
- Optional `media_event_detect.py` and `media_visual_review.py` read only the exact local model and label paths explicitly selected for that run. They do not search caches, fetch weights/labels, install packages or perform network inference. Never package a model or class map unless its exact licence and redistribution rights have been reviewed.
- Validate model/task compatibility before inference: audio label indices must be contiguous and align to model output columns; the visual YOLOX adapter accepts only the documented 1x3x640x640 input and its matching single-class output layout. Treat all model scores/detections as uncalibrated candidates, not proof of semantic truth.
- `media_source_separate.py` accepts only the official `v2-multi` checkpoint filename, exact recorded size and SHA-256, and passes that same explicit `checkpoint_path` and digest to `BanditSession`. Never omit the direct path or checksum: `bandit-infer` can otherwise use its automatic cache/download resolver. Do not download, install, search caches or bundle the 446 MB weights. Record BandIt v2 attribution and CC BY-SA 4.0 terms in reports/docs.
- `media_diarize.py` accepts one explicit local pyannote pipeline directory and rejects symlinked roots/assets. It sets Hugging Face/Transformers offline, disables implicit tokens and telemetry during local load/inference, then restores each prior environment value. It must not request credentials, download models, install packages or use remote model IDs. The user must already have lawful access to the model and its required weights.
- `subtitle_coverage_audit.py` has an explicit reference/cue pair-check budget. It flags temporal coverage gaps only; it must not claim a semantic omission or treat a non-independent/incomplete reference as ground truth.
- `subtitle_visibility_map.py` stores frame references and human notes only. Approval must revalidate the exact recording/series, current approved A24 character and approved speaker map. The tool must not infer a face, visible/offscreen state or voice identity from unreviewed model output.
- Denoising, editing, targeted reprocessing, muxing and burn-in create new outputs; original media/subtitles remain unchanged.

 
## FFmpeg demuxer and nested-file isolation

The file protocol allowlist alone is **not** a filesystem sandbox. HLS and concat demuxers can open secondary local files referenced by a selected playlist. Every FFprobe/FFmpeg media input must use both the file protocol allowlist and an explicit approved demuxer/format allowlist. Muxing applies separate allowlists to the media and subtitle inputs. Burn/preview routes that use FFmpeg's internal `subtitles` filter must validate a bounded SRT/WebVTT/ASS/SSA text file and reject playlist markers and nested file/URL references before invoking FFmpeg.

A regression fixture creates an HLS playlist in the selected-media directory that references an unrelated local media segment outside that directory. The tests verify rejection by the runtime probe, local transcription pipeline, media-analysis tools, selected-range reprocessing, optional audio enhancement and subtitle muxing. Separate tests verify that burn/preview reject playlist content disguised as a subtitle file. Positive tests preserve ordinary MP4/SRT processing.

Never rely on `-protocol_whitelist file` by itself to prevent nested local-file access.
