# Agensi Capability Matrix — Anime-Subtitle

**Review date:** 2026-12-26  
**Review type:** Public Agensi documentation and marketplace evidence review  
**Status:** Preliminary. This is not a real-agent execution test.

## Executive conclusion

Anime-Subtitle should be designed as an **agent-orchestrated, local-first Skill**, not as a hosted application and not as a new AI model.

Agensi documents that a Skill's instructions and text files are delivered to the connected buyer's agent. Scripts are run by that agent exactly as shipped from temporary files and then removed. Agensi does not run ordinary Skills on its own servers. Consequently, video processing depends on the connected agent's actual local execution capabilities.

Agensi also offers file-processing tools that can accept media, but each tool use is billed to the buyer's Agensi balance. Those tools are excluded from the zero-paid-cost baseline. The Skill must not silently call them or trigger paid processing.

## Evidence and capability status

Status meanings:
- **Documented** — explicitly stated in current public Agensi documentation.
- **Partially evidenced** — a public Agensi Skill demonstrates a workflow, but this does not prove availability in every agent.
- **Unknown / must test** — public docs do not guarantee the capability for every connected agent.
- **Excluded from baseline** — technically available in Agensi, but conflicts with the zero-paid-cost requirement.

| Capability | Status | What is established | What remains to verify |
|---|---|---|---|
| Skill delivery and orchestration | Documented | Agensi loads SKILL.md and supporting text into the user's connected agent. | Actual behavior in the target agent and context limits in practice. |
| Script execution | Documented | Scripts are written unchanged to a temporary file, executed by the buyer's agent, and removed. | Whether the selected agent can execute Python and external processes. |
| Persistent package folder | Not available by design | Skill files are not retained in a project/skill folder; scripts run from temporary files. | Do not design around persistent extracted package files. |
| Cross-script imports and shared files | Not supported by documented execution model | Each script is temporary and standalone; it cannot read sibling package files. | Keep every shipped script self-contained. |
| Bundled dependencies / model weights / binaries | Not allowed in package | Agensi excludes dependency folders and executable/binary types. | Detect local prerequisites; never bundle Whisper weights or FFmpeg binaries. |
| Package limits | Documented | Website ZIP upload: 50 MB; agent upload: 100 files / 5 MB / text only; buyer agent receives text files only. Each script should stay under 20 KB. | Maintain limits in packager and CI. |
| Local file access | Unknown / agent-specific | Skills run in the buyer's agent session. | Verify attachment/path access and output write permission for each supported agent. |
| Subprocess / shell access | Unknown / agent-specific | A marketplace Skill named Video Transcriber documents a local FFmpeg + Whisper workflow. | Prove command execution, safe subprocess handling and timeouts in target agents. |
| Python availability | Unknown / agent-specific | Local transcription Skills exist, but no universal Python guarantee is documented. | Probe Python version and required module availability. |
| FFmpeg / FFprobe | Partially evidenced | The public Video Transcriber Skill uses FFmpeg for local video/audio handling. | Detect exact binary presence/version and supported codecs on each target agent. |
| Local speech recognition | Partially evidenced | The public Video Transcriber Skill uses local Whisper (Faster-Whisper or OpenAI Whisper) and produces SRT/VTT. | Benchmark this project's chosen engine, language quality, timestamps, CPU/RAM/time and model availability. |
| Speaker diarization | Unknown for target runtime | Another public media-to-transcript Skill documents optional SpeakerKit diarization on Apple Silicon. | Confirm compatible free local package/model and agent resources; do not infer general availability. |
| OCR / video-frame inspection | Unknown | The reviewed public docs do not guarantee video frame access to ordinary Skill scripts. | Test safe frame extraction and vision/OCR path in each target agent. |
| Audio event / music classification | Unknown | No universal audio-event model or tool access is guaranteed. | Find an existing free local capability and benchmark; otherwise mark unsupported. |
| Agensi media upload tools | Documented, but excluded from baseline | Agensi accepts up to 50 MB media uploads for tools; ChatGPT/Claude need an upload card and an ordinary chat attachment cannot simply be passed to a tool. Uploaded links last 7 days. | Do not use in the zero-cost baseline. |
| Agensi tool execution and billing | Excluded from baseline | Tool use is quoted and charged to the buyer's balance at actual cost. | No Agensi tool may be required or invoked unless the owner explicitly changes the zero-cost requirement. |
| Output-file delivery from local scripts | Unknown / agent-specific | Agensi documents links for outputs created by Agensi tools, not a universal local-script attachment contract. | Test how each supported agent returns generated SRT/VTT files to its user. |
| Long-running work / cancellation / checkpoints | Unknown / agent-specific | Agensi tool jobs can be tracked, but this does not establish local script job control. | Test timeouts, interruption recovery and safe checkpointing for local processing. |
| Persistent episode/project memory | Unknown / agent-specific | No general Skill-owned persistent memory guarantee is established by the reviewed docs. | Use explicit user-managed project files or supported agent memory only after testing and consent. |

## Official documentation reviewed

- How Agensi works: https://www.agensi.io/docs/how-it-works
- How agents load Skills: https://www.agensi.io/docs/how-agents-load-skills
- Package your Skill: https://www.agensi.io/docs/packaging
- Add tools to your Skill: https://www.agensi.io/docs/tools-in-skills
- Files and results: https://www.agensi.io/docs/tool-files
- Tool prices and payment: https://www.agensi.io/docs/tool-prices
- Write a Skill that uses tools: https://www.agensi.io/docs/skills-that-use-tools
- Agensi tools: https://www.agensi.io/docs/agensi-tools

## Marketplace evidence (not copied)

The public **Video Transcriber** Skill listing describes a local workflow using FFmpeg and local Whisper for video/audio input and SRT/VTT output, and lists lack of speaker labels as a limitation. This is evidence that a local-first workflow has been published for at least one command-capable agent setup; it is **not** proof that every Agensi-connected agent supports it, nor permission to copy that Skill's code.

The public **media-to-transcript** listing describes a local ASR workflow with optional diarization but requires Apple Silicon hardware. It is not a universal solution and is not assumed to be compatible with Windows or all agent runtimes.

## Zero-cost architecture decision

1. **Baseline: local-first.** Run only on the user's own machine through a connected agent that demonstrably has file access, Python, safe subprocess execution, and the required local tools.
2. **No paid Agensi tools by default.** Do not add a required paid Agensi tool, call a paid tool, upload media to a paid provider, or imply that a processing step is free merely because the Skill itself is free.
3. **No silent installation or downloads.** Probe first. Ask explicit consent before installing packages or downloading model weights. A refusal must not trigger a paid fallback.
4. **No external media transfer.** Keep media local for the baseline. Any future online route requires a separate owner-approved policy change and clear user consent; it is not part of this approved zero-cost scope.
5. **Graceful capability gating.** If the agent cannot read the file, run FFmpeg, load a supported ASR engine, or return an output file, state the precise blocker. Never fake a transcript or claim the video was processed.
6. **Agent model role.** Use the connected agent's existing model for orchestration, context-aware language work, translation when requested, and QA reasoning. The project does not build or train an AI model.
7. **Separate deterministic tools.** Keep subtitle parsers, timing checks, glossary validation and report generation in self-contained scripts that can run independently from temporary files.

## Required live-agent capability probe

This is still outstanding. It must be run in at least one real Agensi-connected, command-capable agent before implementation claims are made:

1. Report agent name/version and operating system.
2. Confirm that the user can provide a small sample video and that the agent can read its path without uploading it externally.
3. Confirm Python version and whether package imports work.
4. Probe FFmpeg and FFprobe availability and versions without installing anything.
5. Probe whether the approved local ASR package and model are already available; do not download.
6. Verify a short, user-approved sample can be processed into timestamped segments.
7. Verify generated SRT/VTT files can be delivered back to the user.
8. Record CPU/RAM/time and any execution/file-size limits.
9. Confirm no paid Agensi tool was invoked and no media left the user's machine.

Until that probe passes, all local execution items remain **unknown for our target runtime**.

## Decision

The public documentation supports designing a Skill that delegates local processing to a command-capable connected agent. It does **not** establish that the current target agent can perform the complete workflow. The next implementation gate is a real-agent probe, not the addition of speculative transcription, OCR or diarization code.
