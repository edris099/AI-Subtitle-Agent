---
name: Anime-Subtitle Runtime Capability Probe
description: Safely inspect the connected agent's local Python, media tools, packages and file access before any video-processing workflow.
summary: An offline diagnostic gate for the Anime-Subtitle Agensi workflow.
version: 0.1.1
tags:
  - video
  - subtitles
  - diagnostics
  - local-processing
keywords:
  - Agensi runtime check
  - FFmpeg availability
  - local Whisper readiness
  - media processing diagnostics
use_cases:
  - Check whether the connected agent can process a local video before starting transcription.
  - Report missing local prerequisites without installing or downloading anything.
---

# Anime-Subtitle Runtime Capability Probe

Run this diagnostic before attempting video-to-subtitle processing when runtime capabilities are unknown.

## Hard safety rules

- Use only the exact script supplied with this Skill. Agensi executes scripts as temporary standalone files; do not retype it, edit it, import sibling modules, or save it into a persistent Skill/project folder.
- Do not install packages, download model weights, use the network, upload media, invoke paid Agensi tools, inspect credentials, or read environment-variable values.
- Do not search the user's folders. Only inspect the exact optional media path explicitly selected by the user.
- Do not modify the source media or existing user files.
- Explain that the script checks package availability but does not load packages or inspect model caches.

## Step 1 — Run the base diagnostic

Fetch the exact `scripts/agensi_runtime_probe.py` file from the Skill pack. Use Agensi's normal script-execution flow: the connected agent writes the fetched file unchanged to a temporary file, executes it, and removes it afterward. Invoke Python on that temporary file using the agent's documented execution mechanism; do not treat an illustrative path placeholder as a literal command or invent a persistent package path.

If the agent's script runner requires a different invocation, use only its documented Python invocation. Do not create a replacement script if Python execution is blocked.

FFprobe stdout/stderr are captured in temporary files with a 1 MB combined output cap. The cap is checked after the process exits, not enforced as a real-time disk quota; oversized output is reported as `output_limit_exceeded`.

Return the JSON report and summarize:
- OS, architecture, Python version and CPU count;
- whether a child Python process can run;
- whether the temporary directory is writable;
- availability and version checks for FFmpeg/FFprobe;
- whether Faster-Whisper, Whisper, PyAV and supporting libraries appear installed;
- all reported privacy/cost flags.

A missing executable or package is a finding, not permission to install it.

## Step 2 — Optional media-path check

Only after the user explicitly selects a small local sample and confirms that the agent may inspect its path, run:

```text
python "<EXACT_TEMPORARY_SCRIPT_PATH>" --media "EXACT_USER_SELECTED_PATH"
```

This checks that the exact file is readable and, if FFprobe and subprocess execution are available, asks FFprobe for container, duration and stream metadata. Symbolic links are intentionally rejected, consistently with the media processors; select the real file path instead. It does not extract audio, decode the whole video, transcribe, upload, or copy the media.

Do not ask the user to upload media to a third party. If the agent cannot access the supplied file path, report that limitation rather than searching other folders.

## Step 3 — Report limits and decide readiness

Use three statuses for every capability:

- **Available (basic check passed):** the probe observed the executable, module metadata or file access.
- **Unavailable:** the probe found it missing or execution was denied.
- **Not tested:** the probe cannot establish it.

Never state that Faster-Whisper is usable merely because its package is discoverable. Model weights, compatible libraries, CPU/GPU support, runtime limits and actual transcription still need separate tests.

This probe cannot establish output-file delivery, persistent project memory, OCR quality, speaker diarization quality, sound-event classification, synchronization accuracy, or semantic translation quality.

Do not begin video transcription from this result alone. First present the findings and a minimal next-step plan. Any package installation or model download requires separate informed user consent.
