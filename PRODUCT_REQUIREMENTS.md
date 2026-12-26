# Product Requirements — Anime-Subtitle for Agensi

Status: **Approved product scope / implementation not yet complete**

This document records the product owner's approval to include all capabilities below. Approval means these are requirements and roadmap goals; it does not mean they are implemented, available in Agensi, or guaranteed to work perfectly.

## Primary user outcome

The user gives the Skill an anime/video file. The Skill should understand the available media and runtime capabilities, process the audio and relevant visual information, produce accurately timed subtitles, optionally translate/localize them, run layered quality checks, and return subtitle files with an honest report. The user should not have to manually coordinate separate utility Skills.

## Approved capabilities

1. **Automatic language detection** — infer the spoken language and report uncertainty; allow user override.
2. **Multilingual and code-switching recognition** — detect language changes within a file and, where supported, within a segment.
3. **Speaker diarization** — distinguish speakers, preserve speaker labels, and mark uncertain attribution rather than inventing identities.
4. **Character-to-voice association** — optionally associate recurring voices with named/on-screen characters only when supported by reliable context; expose uncertainty and allow correction. Never present voice identity as certain when evidence is weak.
5. **Music and sound-effect handling** — detect meaningful non-speech audio and optionally create clearly differentiated captions; do not confuse sound-event captions with spoken dialogue.
6. **Visual OCR** — detect and extract relevant on-screen text such as signs, captions, labels, and embedded text, while distinguishing it from dialogue subtitles and avoiding duplicate transcription.
7. **Context-aware translation/localization** — preserve meaning, intent, humor, register, emotion, honorifics, and character voice as far as the model and context allow.
8. **Terminology and name consistency** — maintain stable character names, places, terms, honorifics, and spelling across scenes and episodes through project glossaries and continuity data.
9. **Story/context understanding** — use surrounding dialogue and user-provided episode/series context where available; do not fabricate plot facts or rely on unavailable episode knowledge.
10. **Audio/video synchronization** — use timestamps and, where the runtime supports video-frame inspection, visual context to improve cue placement and synchronization; flag uncertain boundaries.
11. **Automatic error correction** — run iterative checks for recognition, timing, formatting, translation, and consistency errors; corrections must be traceable and must not silently alter uncertain content.
12. **Uncertainty detection** — identify low-confidence, masked, overlapping, clipped, or unintelligible speech and route it to human review instead of guessing.
13. **Subtitle style profiles** — support styles such as natural conversational, formal, anime localization, literal, and user-defined profiles; make line length, line count, reading speed, punctuation, and formatting configurable.
14. **Multi-file / episode processing** — batch-process files with bounded resource use and preserve approved series-level glossary, character, terminology, and style continuity between episodes.
15. **Output quality controls** — configure SRT/WebVTT and, where feasible, additional formats; control line breaks, characters per line, reading speed, cue duration, timing, and optional bilingual output.
16. **Comprehensive processing report** — report input properties, detected languages, processing path, engine/model used, stages completed, warnings, failures, uncertainty/review markers, QA findings, output files, and any external data transfer.

## Quality and trust requirements

- “Perfect” output is an aspiration, not a guarantee. Never promise zero errors or fabricate a confidence score.
- Distinguish machine confidence from verified correctness. A high model confidence is not proof of semantic accuracy.
- Keep original media unchanged and never overwrite user files by default.
- Do not upload media, install packages, download model weights, or call external services without clear disclosure and consent.
- Keep the zero-paid-cost constraint. Do not introduce paid APIs, subscriptions, or hosted services. If a capability cannot be delivered within this constraint and the verified Agensi runtime, state that plainly and ask before proposing any exception.
- No silent telemetry or hidden transfers.
- Every feature must be labeled accurately as planned, implemented, tested, or verified in a real Agensi agent.
- Preserve source dialogue, timestamps, cue identity, glossary constraints, protected markup, and provenance through transformations.
- Provide graceful partial results and precise failure reports when a stage cannot complete.

## Technical feasibility and implementation notes

- The actual Agensi runtime must be tested for video/audio attachment access, file paths, script execution, subprocesses, FFmpeg/FFprobe, Python packages, model availability, network restrictions, memory/time/file-size limits, and output-file delivery.
- OCR and visual synchronization require frame extraction or frame inspection; implement only if Agensi supports safe access to frames.
- Diarization and character association are separate tasks. Diarization labels voices; character association requires additional contextual evidence and must remain optional/uncertain.
- Music/sound-effect captioning may require a separate audio event detection model; do not claim this is covered by speech-to-text.
- Batch continuity requires explicit project-scoped state or user-supplied context. Do not assume persistent memory across separate runs.
- The system must work incrementally and report unsupported capabilities rather than pretending they exist.

## Acceptance criteria

The defining end-to-end acceptance test remains: a real compatible Agensi-connected agent accepts a user-provided video, produces timestamped SRT or WebVTT, optionally applies requested translation/localization and supported visual/audio analysis, runs layered QA, and returns files plus a truthful report. Tests must include multilingual audio, code-switching, multiple speakers, overlapping/unclear speech, names and recurring terms, music/effects, on-screen text, long files, multi-episode continuity, malformed inputs, interruptions, and resource limits.

Passing unit tests or packaging checks alone does not satisfy this acceptance test.
