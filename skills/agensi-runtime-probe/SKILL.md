---
name: Anime-Subtitle Runtime Capability Probe
description: Inspect optional local Python and media-processing capabilities for the adaptive Anime-Subtitle workflow.
summary: A read-only diagnostic for local execution; included native Agent routes and transcript-only tasks do not depend on this probe.
version: 0.2.1
tags:
  - video
  - subtitles
  - diagnostics
  - runtime
keywords:
  - local runtime check
  - FFmpeg availability
  - Whisper readiness
  - device capability
use_cases:
  - Check whether the connected agent can run the optional local media pipeline.
  - Identify local execution blockers without changing the user's system.
---

# Anime-Subtitle Runtime Capability Probe

This probe is optional. Run it only when considering the local Python/FFmpeg/ASR route. Do not run it as a mandatory gate for included native Agent transcription or subtitle-only tasks.

## Safety

- Use only the exact script supplied with this Skill. The agent runs it as a temporary standalone file; do not retype, edit, import sibling modules, or store it in a persistent Skill/project folder.
- Do not install packages, download model weights, use the network, upload media, invoke paid tools, inspect credentials, or read environment-variable values.
- Do not search the user's folders or model caches. Inspect only an exact media/model path the user selected, or a narrowly scoped standard cache location the user explicitly allowed.
- Do not modify source media or existing user files.
- Package discovery is not proof that imports work; model files are not proof that model loading or inference works.

## Step 1 — Base local diagnostic

Fetch the exact `scripts/agensi_runtime_probe.py` file from the Skill pack. Use the connected agent's documented script runner to write it unchanged to a temporary file, execute it, and remove it afterward. Do not invent a persistent package path or substitute a hand-written diagnostic.

Return the JSON report and summarize:
- OS, architecture, Python version, and CPU count;
- child-process execution and temporary-directory write access;
- FFmpeg/FFprobe availability and version;
- selected ASR package/module availability;
- any reported privacy/cost flags.

The probe does not establish native agent model capabilities, external-provider availability, output delivery, or actual ASR accuracy.

## Step 2 — Optional exact-path checks

Only inspect a media path or model directory that the user selected or explicitly authorized. Run the script with the exact arguments supported by its help output. The media check reads metadata only; it does not extract audio or transcribe. The model check inspects expected filenames/sizes only; it does not load weights.

If the agent cannot access the supplied attachment or path, report that limitation. Do not search unrelated directories.

## Step 3 — Report and route

For each local capability, report **available (basic check passed)**, **unavailable**, or **not tested**. A positive check is not proof that inference will succeed or that the local route is the best choice.

Compare local findings with already-included native Agent capabilities. Choose only a route with no additional per-use charge. Do not call paid tools/APIs or upload media to a third-party service. If local execution and an included native route are unavailable, use a transcript supplied by the user.

If a local dependency or model is missing, do not treat that as a global blocker. Explain the local route's gap and continue evaluating other routes. Installation or model download requires explicit informed user consent. External media transfer or paid processing requires disclosure of provider, destination, data handling, known retention terms, and exact cost, followed by explicit consent.


## Optional compute-backend discovery

When CTranslate2 is already installed, the probe may query supported CPU/CUDA/MPS compute types and visible accelerator counts. This imports the installed package but does not load a model, scan model caches, install packages, download weights, or perform inference. An available backend is only a discovery result; it does not prove a model can load, inference will fit memory, or sustained processing works.
