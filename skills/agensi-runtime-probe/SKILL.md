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
- Do not search the user's folders or model caches. Inspect only the exact media path and/or model directory explicitly selected by the user.
- Do not modify the source media or existing user files.
- Explain that the script checks package availability and the exact selected model directory's required filenames/sizes; it does not import packages, load model weights, or search model caches.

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
- the CTranslate2-supported CPU/CUDA/MPS compute types and visible accelerator count, where the installed build exposes them. This query does not load models or prove sustained inference;
- all reported privacy/cost flags.

A missing executable, package or model asset is a finding, not permission to install or download it. `ready_for_load` means only that the expected files exist; it is not proof that the model will load or run.

## Step 2 — Optional selected media/model checks

Only after the user explicitly selects a small local sample and confirms that the agent may inspect its path, run:

```text
python "<EXACT_TEMPORARY_SCRIPT_PATH>" --media "EXACT_USER_SELECTED_PATH" --model-dir "EXACT_USER_SELECTED_MODEL_DIRECTORY"
```

The `--media` check confirms that the exact selected file is readable and, if FFprobe/subprocess are available, asks FFprobe for container, duration and stream metadata. The `--model-dir` check inspects only that exact directory for `config.json`, `model.bin` and `tokenizer.json`, reports missing files and model-weight byte size, and does not read the weights or initialize the model. Both checks reject a symlink at the selected path. Neither check searches caches, extracts audio, transcribes, uploads or copies media. Omit either argument when that exact path has not been selected.

Do not ask the user to upload media to a third party. If the agent cannot access the supplied file path, report that limitation rather than searching other folders.

## Step 3 — Report limits and decide readiness

Use three statuses for every capability:

- **Available (basic check passed):** the probe observed the executable, module metadata or file access.
- **Unavailable:** the probe found it missing or execution was denied.
- **Not tested:** the probe cannot establish it.

Never state that Faster-Whisper is usable merely because its package is discoverable or the selected model directory reports `ready_for_load`. The model must still be loaded with the actual CTranslate2 build, and CPU/GPU support, resource fit, inference and timestamp quality need separate tests.

This probe cannot establish output-file delivery, persistent project memory, OCR quality, speaker diarization quality, sound-event classification, synchronization accuracy, or semantic translation quality.

Do not begin video transcription from this result alone. First present the findings and a minimal next-step plan. Any package installation or model download requires separate informed user consent.
