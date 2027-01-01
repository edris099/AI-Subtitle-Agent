# Agensi Capability Matrix — Anime-Subtitle

**Review date:** 2027-01-01  
**Review type:** Public Agensi documentation and marketplace evidence review  
**Status:** Selected current Agensi skill-loading and security documentation rechecked 2027-01-01. The broader runtime capability matrix remains preliminary; this is not a real-agent execution test.

## Executive conclusion

Anime-Subtitle should be designed as an **agent-orchestrated, capability-adaptive Skill**, not as a hosted application and not as a new AI model. Local-first is a privacy-preserving option, not a universal buyer requirement.

Agensi documents that a Skill's instructions and text files are delivered to the connected buyer's agent. Scripts are run by that agent exactly as shipped from temporary files and then removed. Agensi does not run ordinary Skills on its own servers. Consequently, video processing depends on the connected agent's actual local execution capabilities.

Agensi also offers file-processing tools that can accept media, and some uses are billed to the buyer's Agensi balance. These tools may be considered only when they are actually available and appropriate; disclose the provider, destination, data handling, and exact price and obtain explicit buyer approval before any paid processing.

## Current Agensi execution model — rechecked 2026-12-31

Agensi's current documentation states that a Skill uses the connected agent's model and tools and does **not** run on Agensi's servers. Each Skill file is fetched on demand; scripts are written unchanged to a temporary file, run by the agent and removed afterwards. The Trust & Safety card declares per-skill permissions including terminal/shell, file reading/writing, browser, network and file scopes. Therefore SubtitleCraft's compute is provided by the buyer's connected Agent host, not by the marketplace. A buyer needs an Agent that actually exposes Python, shell/subprocess execution and access to selected media/model/output files. An Agensi MCP connection or capable language model alone does not prove those capabilities.

## Evidence and capability status

Status meanings:
- **Documented** — explicitly stated in current public Agensi documentation.
- **Partially evidenced** — a public Agensi Skill demonstrates a workflow, but this does not prove availability in every agent.
- **Unknown / must test** — public docs do not guarantee the capability for every connected agent.
- **Optional / consent-gated** — technically available but may incur a charge or transfer data; disclose and obtain buyer approval.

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
| Speaker diarization | Partially evidenced, target runtime unknown | Public listings describe optional local diarization using SpeakerKit or FluidAudio/Parakeet on Apple Silicon; another listing describes paid multi-provider diarization. | Treat these as separate implementations. Discover compatible routes for the buyer's OS and agent, disclose any paid route and test speaker-turn accuracy and overlap handling. |
| OCR / video-frame inspection | Partially evidenced, target runtime unknown | A public marketplace listing for Sonolytica describes a local CLI that extracts on-screen text/OCR, visual objects and shot boundaries from media. This is a third-party skill/tool claim, not an Agensi-native guarantee. | Verify its license, availability, OS/hardware requirements and local CLI behavior before considering it. Independently test safe frame extraction and OCR in the target agent. Do not copy its implementation. |
| Audio event / music classification | Partially evidenced, target runtime unknown | The Sonolytica marketplace listing claims local music/acoustic profiling; the public docs do not provide a universal Agensi-native audio-event model. | Treat the listing as a research lead only. Verify license, runtime, models, accuracy and resource use; otherwise mark unsupported. |
| Agensi media upload tools | Documented, optional / consent-gated | Agensi accepts up to 50 MB media uploads for tools; ChatGPT/Claude need an upload card and an ordinary chat attachment cannot simply be passed to a tool. Uploaded links last 7 days. | Use only when appropriate and after destination, data handling, and any price are disclosed and approved. |
| Agensi tool execution and billing | Documented, optional / consent-gated | Tool use is quoted and charged to the buyer's balance at actual cost. | Never silently invoke paid tools; show the exact quote and obtain buyer approval. |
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
- **audio transcription diarization** describes provider/API routing. It is an optional research lead; any paid use requires explicit buyer approval.

These are public marketplace descriptions, not independently tested tools or endorsements. They are research leads only.

## Adaptive runtime architecture decision

1. **Capability routing, not creator-machine assumptions.** At runtime, inspect native agent media abilities, local execution, available ASR/OCR/diarization tools, connected providers, file access, and output delivery. Select a compatible route; never require a buyer to match the creator's OS, CPU, GPU, RAM, language, model path, or provider.
2. **Route choices.** Consider native agent transcription, local ASR, and connected external providers when actually available. If media transcription is unavailable, continue with a supplied transcript or existing subtitle file for localization and QA.
3. **User-directed privacy.** Prefer local processing when suitable, but do not force it. Before external media transfer, disclose provider, destination, purpose, data handling/retention when known, and obtain explicit consent.
4. **User-directed cost.** Do not silently invoke paid tools or APIs. Show the exact quoted price and obtain explicit approval. A free Skill listing does not imply that third-party model or provider usage is free.
5. **No hidden setup.** Do not silently install packages, download model weights, or change system settings. Ask before setup; if declined, continue with another compatible route when possible.
6. **Adaptive hardware.** The local CTranslate2 adapter uses automatic device/compute selection by default and does not hard-code CPU/int8 or assume an accelerator. Explicit overrides are optional, not required.
7. **Truthful capability gating.** A tool's presence or package discovery does not prove successful inference, quality, or file delivery. Report each stage and blocker honestly.
8. **Deterministic tools remain portable.** Keep subtitle parsing, timing, glossary validation, and QA scripts standalone and independent of sibling imports.

## Optional Agensi transcription adapters — attached to the primary listing

The live primary Skill now has four optional voice tools attached. This expands the route choices beyond local CPU/GPU execution; it does not make a tool mandatory or imply that the provider output is validated for anime.

| Agensi tool ID | Capability established by its tool schema | Limits / caveats |
|---|---|---|
| `elevenlabs:v1.speech-to-text` | Scribe v2/v1 transcription, word timestamps, optional speaker diarization and audio-event tags; Scribe v2 lists 90+ languages. | HTTPS audio/video URL, up to 2 GB. Entity detection and keyterms are priced add-ons. |
| `fishaudio:speech-to-text` | Transcript with detected language, optional word-level segments, speaker turns, emotion and vocal-event cues. | HTTPS URL, up to 20 MB and 60 minutes. Tool marked new; language/domain quality needs validation. |
| `opusclip:speech-to-text` | Transcript, word timestamps, speaker IDs, and SRT/VTT outputs. | HTTPS URL, up to 100 MB and 10 hours; explicit language required from its 11-language list; diarization up to 15 minutes. |
| `elevenlabs:v1.forced-alignment` | Word-level timing alignment for an existing transcript. | HTTPS audio URL, up to 20 MB; does not perform speech recognition. |

All four are paid-per-use tools. Quote the exact request and disclose media routing before execution. The account may be configured for ask-first or automatic execution; the Skill must respect the returned quote state and the buyer's explicit instructions. If a file must be uploaded to obtain an HTTPS URL, disclose the temporary Agensi upload and provider relay before upload. These tool schemas and published features are evidence of availability, not a quality benchmark. Test Japanese, English, Persian, mixed-language anime, music-over-dialogue, proper names, timestamps, diarization and file delivery before making accuracy claims.

## Runtime probe utility

The repository includes an offline diagnostic Skill, `skills/agensi-runtime-probe/SKILL.md`, and standalone script, `scripts/agensi_runtime_probe.py`. It can inspect OS/Python, subprocess support, temporary-directory writes, FFmpeg/FFprobe and selected Python module discovery. With an explicitly selected local file it can request container/stream metadata through FFprobe. With an explicitly selected model directory it checks only required CTranslate2 model filenames and sizes; it does not load weights or search caches. It does not install, download, upload, invoke paid tools, read environment values, or alter media.

The character database script provides local, file-based human-reviewed character references; only approved multilingual names/aliases resolve, candidate matches require review, and exact matching does not imply visual or voice recognition.

The series-glossary store and audit scripts provide local, file-based project terminology management; candidate/rejected terms are not used in translation QA, and only explicit approved terms are binding. Cross-episode continuity depends on the user/agent preserving and reusing the selected JSON file; this does not prove automatic Agensi project memory.

The current capability ledger is `CAPABILITY_STATUS.md`. The latest historical CI evidence from the 2026-12-31 baseline covered 6 Skills and 12 scripts; the v0.2.1 integration branch now expands the candidate to 26 scripts, with a fresh full-matrix CI run still required. Prior CI cannot validate the new code. The 0.2.1 work adds local utilities for subtitle delivery (ASS, dubbing CSV, mux/burn/preview), human cue editing, project context, unified stage reports, sequential batches/resume, targeted time-range reprocessing, optional FFmpeg denoising, Demucs music-stem separation, strict normalized-transcript conversion, generic TFLite audio-event scoring, YOLOX character-presence frame review, human-reviewed per-cue visibility, and independent transcript-to-cue temporal coverage checks. Each is only a local partial implementation. The latest 26-script integration still requires fresh CI and artifact inspection after the audio/visual evidence-tool additions; no live Agensi execution or anime-domain quality is claimed. A31 remains a comparator for two pre-existing files, not a runner or benchmark of ASR engines. Real anime-domain quality, Japanese/Persian accuracy, diarization, sound-event detection, visual character recognition, speaker/character identity mapping, omission detection, RTL/player rendering, audio synchronization, and end-to-end file delivery remain unverified.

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
9. Record whether a paid Agensi tool was selected, the quoted and actual charge, provider/destination, consent state, and whether media left the user's machine.

Until that probe passes, all local execution items remain **unknown for our target runtime**.

## Decision

The public documentation supports designing a Skill that delegates local processing to a command-capable connected agent, but it does **not** establish that the target agent can perform the complete workflow. The local video pipeline, media preflight/OCR, and A19 word-time segmentation are implemented and CI-verified; real Faster-Whisper inference and most expanded product capabilities remain pending. Per the agreed sequence, finish and review the local product first, then run one controlled real-agent probe. Do not interpret GitHub CI as Agensi compatibility evidence.


## v0.2.1 workflow expansion (2027-01-01)

The integration candidate is built on the already-approved adaptive runtime architecture, not the outdated local-only branch. It adds fourteen standalone workflow utilities, taking the product from 12 to 26 standalone scripts. Local foundations now include sequential batch processing with file-boundary resume, targeted interval transcription, optional FFT denoising, hash-locked human cue editing, evidence-backed project context, unified stage reporting, ASS/dubbing/mux/burn/preview delivery functions, and a strict normalized transcript-to-SRT/VTT converter. See the corresponding entries in `CAPABILITY_STATUS.md` for their boundaries and next acceptance gate.

Agensi's current official packaging documentation was rechecked on 2027-01-01. It still documents a 50 MB ZIP, 1,000 files, 50 skills, 20 KB per-script guideline, up to 100 files / 5 MB via agent upload, 6 million characters per listing, and standalone execution from temporary files. Official references: https://www.agensi.io/docs/packaging and https://www.agensi.io/docs/updates. A submitted update does not replace the live version until approved.

**Current marketplace distinction:** 0.1.1 remains the live approved version. The 0.2.0 update was still waiting for review at the start of this integration; 0.2.1 supersedes it only after the full new branch passes CI and the updated package is submitted. No buyer receives the new scripts while the candidate is pending review.


## Optional TTS/dubbing adapters for the next update

The primary Skill now documents two discovered Agensi voice-generation tools as optional and consent-gated: `fishaudio:text-to-speech.timestamps` returns MP3 plus word-level audio segments and supports multi-speaker IDs; `elevenlabs:v1.text-to-dialogue` renders ordered multi-speaker dialogue into one MP3. Both require exact live quotes and user approval/permission; their generated assets use Agensi storage with a default 7-day retention. Fish Audio is limited to 5,000 text characters per run; ElevenLabs accepts up to 20 ordered lines, 10 unique voices and 2,000 billed text characters per run. ElevenLabs does not return word-level timestamps; a separate forced-alignment quote is needed when precise subtitle timing is required. These two tools have been discovered and documented but are not yet attached to the live version or tested. Voice cloning is disallowed absent explicit speaker consent and rights. Current live listing continues to expose only the four previously attached ASR/alignment tools until the 0.2.1 update is approved.


## Human-reviewed speaker-to-character mapping

The candidate adds `subtitle_speaker_map.py`, a local, per-recording JSON workflow that associates provider/diarization speaker IDs with approved A24 character IDs using explicit cue/frame evidence. Mappings remain candidates until human review; only approved matches resolve. This supports controlled manual association (C04) but does not perform diarization, voice recognition or visual identity recognition. New speaker-map files are created with owner-only POSIX permissions and are not intended to contain local file paths in evidence.


## 2027-01-01 — Added audio/visual review foundations

- `media_event_detect.py` uses a buyer-selected local TFLite/YAMNet-compatible model and class-map file to score generic AudioSet-style classes over time windows. This supports candidate music/speech/vocal-event labels, not anime-specific event interpretation, transcription or reliable speech/music separation.
- `media_visual_review.py` uses a buyer-selected local YOLOX-s ONNX model with a single generic `character` class. It returns candidate bounding boxes at selected frames or subtitle cue midpoints; it does not identify named characters, detect faces or associate voices.
- `subtitle_visibility_map.py` records a human-reviewed per-cue visible/offscreen decision, requiring the same recording/series speaker map, currently approved A24 character and cue/frame evidence. A missing detection never implies offscreen.
- `subtitle_coverage_audit.py` compares an independently timestamped transcript with target cue intervals and flags low time coverage; it does not compare semantic text or prove omissions.

These are optional model-assisted and human-review foundations. No weights are packaged/downloaded and no paid external tool is invoked automatically. Their domain acceptance gates remain in `CAPABILITY_STATUS.md`.


## Audio-event, visual-presence, synchronization and omission-review foundations

- `media_event_detect.py` optionally scores generic AudioSet/YAMNet-compatible classes from a local TFLite model and class-map CSV. It supplies uncalibrated candidate event intervals, not anime-specific sound understanding.
- `media_visual_review.py` optionally runs a local YOLOX-s ONNX model for a generic `character` class at selected frame times or subtitle cue midpoints. It does not identify characters or speakers.
- `subtitle_visibility_map.py` records a human-approved visible/offscreen decision for a speaker/character at one cue, with sampled-frame evidence. It enforces the same recording and series speaker map and currently approved A24 character.
- `subtitle_coverage_audit.py` measures temporal cue coverage against an independently generated timestamped transcript; low coverage is a review flag, not proof of missing dialogue.

These additions support partial evidence for A05, A06, A11, A14, A15, A33 and A34. No model weights are bundled or downloaded; no model-based result is described as complete or anime-validated. The capability ledger now records 54 partial entries and zero complete entries.


**Current requirement ledger:** 54 approved requirements, 54 partial evidence states, 0 complete. The multimodal local review additions are candidate evidence collectors only; all anime-domain, connected-agent and output-delivery validation gates remain open.
