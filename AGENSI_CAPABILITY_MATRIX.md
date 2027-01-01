# Agensi Capability Matrix — Anime-Subtitle

**Review date:** 2026-12-31  
**Review type:** Public Agensi documentation and marketplace evidence review  
**Status:** Selected current Agensi skill-loading and security documentation rechecked 2026-12-31. The broader runtime capability matrix remains preliminary; this is not a real-agent execution test.

## Executive conclusion

Anime-Subtitle should be designed as an **agent-orchestrated, local-first Skill**, not as a hosted application and not as a new AI model.

Agensi documents that a Skill's instructions and text files are delivered to the connected buyer's agent. Scripts are run by that agent exactly as shipped from temporary files and then removed. Agensi does not run ordinary Skills on its own servers. Consequently, video processing depends on the connected agent's actual local execution capabilities.

Agensi also offers file-processing tools that can accept media, but each tool use is billed to the buyer's Agensi balance. Those tools are excluded from the zero-paid-cost baseline. The Skill must not silently call them or trigger paid processing.

## Current Agensi execution model — rechecked 2026-12-31

Agensi's current documentation states that a Skill uses the connected agent's model and tools and does **not** run on Agensi's servers. Each Skill file is fetched on demand; scripts are written unchanged to a temporary file, run by the agent and removed afterwards. The Trust & Safety card declares per-skill permissions including terminal/shell, file reading/writing, browser, network and file scopes. Therefore SubtitleCraft's compute is provided by the buyer's connected Agent host, not by the marketplace. A buyer needs an Agent that actually exposes Python, shell/subprocess execution and access to selected media/model/output files. An Agensi MCP connection or capable language model alone does not prove those capabilities.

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
| Local speech recognition | Partially evidenced | Public Agensi listings demonstrate local FFmpeg + Whisper workflows. Video Subtitle Generator describes a local mode using faster-whisper on Intel Mac, Linux and Windows, with Python 3.10+ and FFmpeg; its other modes target Apple Silicon. | These are listing claims, not our tests. Benchmark language coverage, anime dialogue, Japanese proper nouns, timestamps, CPU/RAM/time, model size and install friction in the target agent. |
| Hardware/backend selection | Implemented locally; target runtime unknown | The pipeline delegates default device and compute selection to CTranslate2 (auto), allows explicit CPU/CUDA/MPS selection, and leaves CPU thread choice to CTranslate2 when `--cpu-threads 0`. The MPS backend is experimental and is not selected automatically. | Verify the installed CTranslate2 build, device detection, supported precision, load/inference success, resource usage and device reporting in each target agent; do not infer accelerator availability from the skill's presence. |
| Per-word ASR probability metadata | Implemented locally; target runtime unknown | Faster-Whisper exposes a native `Word.probability` value when word timestamps are enabled; our report aggregates mean/min per cue only when every word value is valid, and marks scores uncalibrated. | Verify actual word-probability availability in the target agent and calibrate usefulness against human-labelled multilingual audio. These indicators are not correctness percentages; segment fallback yields no score. |
| Multi-engine transcript comparison | Implemented locally; target runtime unknown | Our standalone comparator reads two user-selected SRT/WebVTT outputs and produces heuristic temporal-alignment and literal-difference reports. It does not run or supply ASR engines. | Verify two independently available, permitted free engines in the target agent on an approved difficult segment; validate provenance, resource metrics and differences against audio or trusted reference without undisclosed transfer. |
| Speaker diarization | Partially evidenced, target runtime unknown | Public listings describe optional local diarization using SpeakerKit or FluidAudio/Parakeet on Apple Silicon; another listing describes paid multi-provider diarization. | Treat these as separate implementations. Find a compatible free route for the target OS and agent, then test speaker-turn accuracy and overlap handling. Never use paid providers in the baseline. |
| OCR / video-frame inspection | Partially evidenced, target runtime unknown | A public marketplace listing for Sonolytica describes a local CLI that extracts on-screen text/OCR, visual objects and shot boundaries from media. This is a third-party skill/tool claim, not an Agensi-native guarantee. | Verify its license, availability, OS/hardware requirements and local CLI behavior before considering it. Independently test safe frame extraction and OCR in the target agent. Do not copy its implementation. |
| Audio event / music classification | Partially evidenced, target runtime unknown | The Sonolytica marketplace listing claims local music/acoustic profiling; the public docs do not provide a universal Agensi-native audio-event model. | Treat the listing as a research lead only. Verify license, runtime, models, accuracy and resource use; otherwise mark unsupported. |
| Agensi media upload tools | Documented, but excluded from baseline | Agensi accepts up to 50 MB media uploads for tools; ChatGPT/Claude need an upload card and an ordinary chat attachment cannot simply be passed to a tool. Uploaded links last 7 days. | Do not use in the zero-cost baseline. |
| Agensi tool execution and billing | Excluded from baseline | Tool use is quoted and charged to the buyer's balance at actual cost. | No Agensi tool may be required or invoked unless the owner explicitly changes the zero-cost requirement. |
| Output-file delivery from local scripts | Unknown / agent-specific | Agensi documents links for outputs created by Agensi tools, not a universal local-script attachment contract. | Test how each supported agent returns generated SRT/VTT files to its user. |
| Long-running work / cancellation / checkpoints | Unknown / agent-specific | Agensi tool jobs can be tracked, but this does not establish local script job control. | Test timeouts, interruption recovery and safe checkpointing for local processing. |
| User-managed project files and persistent episode/project memory | Unknown / agent-specific | No general Skill-owned persistent memory guarantee is established by the reviewed docs. A30 preference profiles, A23 glossaries and A24 character records are explicit user-managed JSON files, not agent memory. | Use only an exact user-selected file; do not search for, save or apply profiles automatically. Test file delivery and current-request override behavior in the target agent. |

## Official documentation reviewed

- How Agensi works: https://www.agensi.io/docs/how-it-works
- How agents load Skills (temporary script execution and Requirements): https://www.agensi.io/docs/how-agents-load-skills
- Security and Trust & Safety permissions: https://www.agensi.io/docs/security
- Package your Skill: https://www.agensi.io/docs/packaging
- Add tools to your Skill: https://www.agensi.io/docs/tools-in-skills
- Files and results: https://www.agensi.io/docs/tool-files
- Tool prices and payment: https://www.agensi.io/docs/tool-prices
- Write a Skill that uses tools: https://www.agensi.io/docs/skills-that-use-tools
- Agensi tools: https://www.agensi.io/docs/agensi-tools

## Marketplace evidence (not copied)

The public **Video Transcriber** Skill listing describes a local workflow using FFmpeg and local Whisper for video/audio input and SRT/VTT output, and lists lack of speaker labels as a limitation. This is evidence that a local-first workflow has been published for at least one command-capable agent setup; it is **not** proof that every Agensi-connected agent supports it, nor permission to copy that Skill's code.

The public **media-to-transcript** listing describes a local ASR workflow with optional diarization but requires Apple Silicon hardware. It is not a universal solution and is not assumed to be compatible with Windows or all agent runtimes.

## Additional marketplace evidence (not dependencies)

- **Video Watch and Listen** advertises frame-sheet extraction with timestamps, local Faster-Whisper transcription, and agent reasoning over frame sheets and transcript for what is said/shown. It lists Python, FFmpeg/FFprobe and additional packages/model download requirements. This is relevant evidence that a frame-plus-transcript workflow is possible in at least one local-agent setup, not proof of our target's runtime compatibility.


- **Video Subtitle Generator** describes an on-device workflow with FFmpeg, faster-whisper and local translation options; its local mode is listed for Intel Mac, Linux and Windows, requiring Python 3.10+ and FFmpeg. It lists no speaker labels and a limited language set. This strengthens the case for evaluating a Windows-compatible local route, but it does not prove our own implementation or target agent works.
- **transcribe — Local transcription & speaker diarization** describes local FluidAudio/Parakeet processing and optional speaker diarization, but requires macOS 14+ on Apple Silicon; it is not a general Windows solution.
- **Sonolytica** describes local CLI-based multimodal extraction including OCR, visual objects, shot boundaries, audio/music analysis and diarization. Its actual dependency/license/compatibility details must be checked before considering it; no implementation or package should be copied.
- **audio transcription diarization** describes provider/API routing. It is not part of the zero-cost baseline.

These are public marketplace descriptions, not independently tested tools or endorsements. They are research leads only.

## Zero-cost architecture decision

1. **Baseline: local-first.** Run only on the user's own machine through a connected agent that demonstrably has file access, Python, safe subprocess execution, and the required local tools.
2. **No paid Agensi tools by default.** Do not add a required paid Agensi tool, call a paid tool, upload media to a paid provider, or imply that a processing step is free merely because the Skill itself is free.
3. **No silent installation or downloads.** Probe first. Ask explicit consent before installing packages or downloading model weights. A refusal must not trigger a paid fallback.
4. **No external media transfer.** Keep media local for the baseline. Any future online route requires a separate owner-approved policy change and clear user consent; it is not part of this approved zero-cost scope.
5. **Graceful capability gating.** If the agent cannot read the file, run FFmpeg, load a supported ASR engine, or return an output file, state the precise blocker. Never fake a transcript or claim the video was processed.
6. **Agent model role.** Use the connected agent's existing model for orchestration, context-aware language work, translation when requested, and QA reasoning. The project does not build or train an AI model.
7. **Separate deterministic tools.** Keep subtitle parsers, timing checks, glossary validation and report generation in self-contained scripts that can run independently from temporary files.

## Runtime probe utility

The repository includes an offline diagnostic Skill, `skills/agensi-runtime-probe/SKILL.md`, and standalone script, `scripts/agensi_runtime_probe.py`. It can inspect OS/Python, subprocess support, temporary-directory writes, FFmpeg/FFprobe and selected Python module discovery. With an explicitly selected local file it can request container/stream metadata through FFprobe. With an explicitly selected model directory it checks only required CTranslate2 model filenames and sizes; it does not load weights or search caches. It does not install, download, upload, invoke paid tools, read environment values, or alter media.

The character database script provides local, file-based human-reviewed character references; only approved multilingual names/aliases resolve, candidate matches require review, and exact matching does not imply visual or voice recognition.

The series-glossary store and audit scripts provide local, file-based project terminology management; candidate/rejected terms are not used in translation QA, and only explicit approved terms are binding. Cross-episode continuity depends on the user/agent preserving and reusing the selected JSON file; this does not prove automatic Agensi project memory.

The product capability status and next acceptance gate for every approved feature are tracked in `CAPABILITY_STATUS.md`; this document is limited to Agensi platform/runtime evidence. Latest code-bearing package validation run [**52163374512**](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/52163374512) passed on Python 3.11, 3.12 and 3.13 with **199 tests plus 62 subtests per job**, compilation and package validation. The exact Skill ZIP contains 6 Skills, 12 standalone scripts and 20 ZIP entries (84,708 bytes; SHA-256 `a617c8eea7f8d7f70ae9451caff293067ec12b5891812c9e3dc8b64e35f46db4`). Documentation-only sync commit `9a32965de944a8c706ce228f80dadf6c02fc96c7` also passed CI run [**52163861675**](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/52163861675) across the same three Python versions; it produced the latest checked wrapper artifact `subtitlecraft-agensi-pack` ID **17996553998** (83,600 bytes; SHA-256 `5fd3d32bc3004ae6c82cb5d9a9a0823bd7841aefd911c8b6538f08a4d10f6f01`; expires 2027-01-03 20:02:54 UTC). Its inner Skill ZIP is unchanged; the 84,708-byte archive was independently rechecked for CRC and all 19 manifest hashes. This still does not prove execution in a real Agensi-connected agent. The package remains independently validated; this does not prove execution in a real Agensi-connected agent. A31 is a local comparator for two existing SRT/WebVTT files; no ASR engines are run by it, and real two-engine benchmarking remains pending. **The probe has not been executed inside a real Agensi-connected agent.** It cannot prove model weights are cached, output-file delivery, OCR/diarization quality, transcription accuracy, RTL rendering, audio synchronization after cue repair, target-player WebVTT style/font rendering, visual character identification, voice-to-character association, or automatic project-memory persistence. The A23 glossary and A24 character database workflows are local/file-based: users or agents must explicitly retain and reuse the respective JSON files across episodes. The A24 database resolves only exact approved multilingual names/aliases; it is not an identity-recognition model.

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

The public documentation supports designing a Skill that delegates local processing to a command-capable connected agent, but it does **not** establish that the target agent can perform the complete workflow. The local video pipeline, media preflight/OCR, and A19 word-time segmentation are implemented and CI-verified; real Faster-Whisper inference and most expanded product capabilities remain pending. Per the agreed sequence, finish and review the local product first, then run one controlled real-agent probe. Do not interpret GitHub CI as Agensi compatibility evidence.

## Draft branch implementation evidence — 2026-12-31 (PR #6)

The completion branch adds standalone subtitle_delivery.py and subtitle_project.py and extends the runtime probe with CTranslate2 backend/device reporting. Local sandbox checks passed SRT/VTT/ASS/project API tests and synthetic FFmpeg burn/mux/preview operations. CI run 648 passed 243 tests plus 65 subtests on Python 3.11–3.13 and built a 101,722-byte ZIP with 6 Skills, 15 scripts, passing CRC and SHA-256 manifest. Its uploaded wrapper artifact is ID 18354826672 (100,418 bytes; SHA-256 fe97324ec499fcb630e8a65d87f2136761ae1aafb8b83f3cdcfbda4d0eeb1b4c). None of these checks is a connected-Agent execution test. Live Agensi Skill version remains 0.1.1 until a controlled real-agent test passes and a reviewed update is submitted.


## Integrated 0.2.1 local workflows — 2026-12-31

The preserved 15-script foundation plus four additional standalone scripts now provides local foundations for:
- Sequential batch ASR with private path/hash manifest, per-file checkpoint and explicit same-input/order/options resume.
- Explicit time-range re-transcription with source-timeline timestamp restoration, creating a separate output.
- Optional FFmpeg afftdn noise filtering to a new WAV (not AI separation).
- Hash-locked cue text/time review and application with stable cue IDs/order.

These utilities still execute on the buyer Agent host. They do not create an Agensi cloud compute server. The current connector cannot establish the real buyer-Agent's temporary script runner, local FFmpeg/Python, model inference, file output/delivery, host quotas or runtime cancellation. The live skill is not updated until the real-agent acceptance gate passes.


## 0.2.1 local workflow addition

The package contains 20 standalone scripts, including `transcript_to_subtitle.py` for validated conversion of existing timestamped transcript JSON. This adds no paid provider, ASR model weights, or network dependency. It does not transcribe raw audio.