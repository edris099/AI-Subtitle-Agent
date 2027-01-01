# Product Requirements — Anime-Subtitle for Agensi

Status: **Approved scope / partial local implementation / Agensi runtime unverified**

This document records the product owner's approval to include all capabilities below. Approval means these are requirements and roadmap goals; it does not mean they are implemented, available in Agensi, or guaranteed to work perfectly.

For a single, current implementation view of all 16 core and 38 supplementary requirements, see `CAPABILITY_STATUS.md`. That ledger records local evidence, limitations and the next acceptance gate; this document remains the source of approved scope.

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
15. **Output quality controls** — configure SRT/WebVTT and, where feasible, additional formats; control line breaks, characters per line, reading speed, cue duration, timing, and configurable subtitle layout and readability constraints.
16. **Comprehensive processing report** — report input properties, detected languages, processing path, engine/model used, stages completed, warnings, failures, uncertainty/review markers, QA findings, output files, and any external data transfer.

## Quality and trust requirements

- “Perfect” output is an aspiration, not a guarantee. Never promise zero errors or fabricate a confidence score.
- Distinguish machine confidence from verified correctness. A high model confidence is not proof of semantic accuracy.
- Keep original media unchanged and never overwrite user files by default.
- Do not upload media, install packages, download model weights, or call external services silently; disclose relevant consequences and obtain explicit consent first.
- Do not silently incur costs. Free/local routes may be preferred when suitable, but buyers must not inherit the creator's personal budget. Paid APIs, subscriptions, or hosted services may be offered only when actually available, with provider, destination, data-handling disclosure, exact price, and explicit buyer approval.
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


## Additional approved capabilities (38 items)

The owner approved all 38 items below from the supplementary proposal. Proposal items 17 (bilingual subtitles) and 19 (SDH subtitles) were explicitly excluded. These are capabilities for the Skill to orchestrate using models, tools, and services already available and permitted in the Agensi agent runtime; this project does **not** build or train a new AI model. Each item remains subject to runtime feasibility, buyer-directed privacy/cost consent, and truthful-reporting gates.

### Story and dialogue intelligence
A1. **Character relationship tracking** — maintain evidence-based relationships between recurring characters.
A2. **Character profiles** — keep project-scoped profiles for names, aliases, voice notes, and approved context.
A3. **Figurative-language interpretation** — detect sarcasm, humor, idioms, cultural references, and wordplay.
A4. **Emotion and delivery cues** — classify apparent emotion and delivery style only when evidence supports it.
A5. **Vocal-event labels** — distinguish shouting, crying, laughter, whispering, and similar vocalizations.
A6. **Off-screen speaker context** — mark speech from outside the visible scene without inventing a visible identity.
A7. **Cross-episode story continuity** — reuse explicitly stored series context while avoiding fabricated plot knowledge.
A8. **Overlapping dialogue handling** — preserve concurrent speakers and flag unintelligible overlaps.

### Audio and visual analysis
A9. **Preflight audio assessment** — inspect audio quality before transcription and report likely obstacles.
A10. **Noise reduction** — apply available safe noise-reduction tools when supported, preserving the original audio.
A11. **Background-music detection** — identify music regions separately from speech.
A12. **Speech/music/effect separation** — distinguish dialogue, music, and sound effects where available tools support it.
A13. **Scene-change detection** — identify scene boundaries when video-frame analysis is available.
A14. **Visible-character detection** — identify on-screen characters only when supported by reliable visual evidence.
A15. **Voice/visible-character matching** — cautiously associate an already diarized voice with an on-screen character, with uncertainty and correction.
A16. **Animated/on-screen text detection** — detect relevant moving or stylized text when frame access and OCR support it.

### Subtitle engineering
A17. **Advanced ASS export** — support ASS subtitle output where implementation and validation are feasible.
A18. **Dubbing/voice-over script output** — prepare dialogue text for dubbing workflows without claiming to generate audio.
A19. **Intelligent cue segmentation** — use genuine model word timestamps when available; segment cues at sentence endings and meaningful pauses, enforce configurable cue duration/line/CPL/read-speed limits, and fall back to valid segment timestamps when word alignment is unavailable. The current local implementation uses a 6-second maximum cue duration, 42 characters per line, two lines, an optional locale-specific CPS limit, and a 0.8-second inter-word gap. It does not infer visual boundaries.
A20. **Subtitle collision prevention** — detect and resolve cue overlaps and conflicts. **Partial local implementation:** a standalone SRT/WebVTT tool detects timing conflicts and trims earlier cue ends only where a minimum retained duration is respected; optional forward shifting requires explicit approval. It cannot determine whether simultaneous dialogue is intentional, and audio synchronization still needs human review.
A21. **Persian and RTL support** — handle right-to-left text, shaping, punctuation, and mixed-direction text correctly. **Partial local foundation:** subtitle QA now reports per-cue Unicode bidirectional base/content direction and RTL/LTR/numeric character counts without changing source text. Actual shaping, punctuation behavior, and rendered output must still be verified in representative subtitle players; direction metadata alone does not satisfy the full requirement.
A22. **Subtitle styling preservation** — preserve or configure supported font, color, position, and style metadata. **Partial local implementation:** `subtitle_style.py` inspects existing WebVTT `STYLE`/`REGION` blocks, cue identifiers/settings and inline markup, and can apply three allowlisted WebVTT profiles while retaining custom style blocks and existing per-cue settings. SRT inline markup is preserved, but SRT has no standard embedded global stylesheet. Actual rendering, font availability, and cue placement must still be checked in target players.

### Project and workflow management
A23. **Series glossary** — maintain project-specific terms, names, aliases, and preferred translations. **Partial local implementation:** `subtitle_glossary_store.py` creates, validates, extends, and changes review state for a portable series JSON glossary. Entries store a stable ID, category, canonical source/target, source aliases, acceptable target aliases, review notes, and matching/required flags. New entries must start as candidates; an explicit separate status-change action is required to approve them. Every mutation writes a new copy. `subtitle_glossary.py` audits only approved entries and accepts source/target aliases. Cross-episode continuity depends on the user/agent explicitly reusing the glossary file; no automatic persistent memory is assumed.
A24. **Character database** — maintain structured character records and approved aliases. **Partial local implementation:** `subtitle_character_store.py` creates, validates, adds, updates, and changes review state for a portable series character database. Records include stable IDs, canonical names and aliases keyed by language tag, a broad character kind, user-supplied description/notes, and candidate/approved/rejected status. New records must start as candidates; a separate human-reviewed status change is required for approval. Approved aliases must be unambiguous per language. Exact NFKC/case-insensitive name lookup resolves only approved records; candidate-only matches return `review_required`, and no fuzzy match is performed. Every mutation writes a new version. This is a manual reference database, not automatic character recognition, voice diarization/association, relationship inference, or persistent Agensi memory.
A25. **Episode/project memory** — persist explicit project-scoped context when Agensi provides a supported mechanism; never assume memory persistence.
A26. **Translation version comparison** — compare alternative translations and explain meaningful differences.
A27. **Targeted reprocessing** — allow selected cues or time ranges to be corrected and regenerated without unnecessarily reprocessing the whole file.
A28. **Interruption recovery** — resume safely after interruption where the runtime supports checkpoints.
A29. **Batch video processing** — process multiple files with bounded resource use and per-file results.
A30. **User preference profiles** — save and apply user-approved subtitle and localization preferences when supported.

### Quality, preview, and delivery
A31. **Multi-engine comparison** — compare independent available transcription results on difficult segments only when this can be done without paid services or undisclosed transfers.
A32. **Per-cue confidence reporting** — expose genuine engine confidence where available; never fabricate numeric confidence.
A33. **Omission detection** — identify possible missing dialogue by comparing available audio evidence with transcript coverage.
A34. **Visual synchronization review** — review cue placement against frames only when video inspection is available.
A35. **Video preview with subtitles** — provide a preview when Agensi can safely render or display it.
A36. **Subtitle editing workflow** — let users correct cues and validate the resulting file.
A37. **Hard-subtitle rendering** — optionally burn subtitles into a new video file when supported; never overwrite the source.
A38. **Embedded subtitle track output** — optionally mux subtitles as a separate track when supported, preserving the original input.

### Explicit exclusions
- Bilingual subtitle output (proposal item 17): **not approved**.
- SDH subtitle output (proposal item 19): **not approved**.

All items above are approved as product requirements only. They are not claims of current implementation or Agensi availability.


## v0.2.1 implementation note

The full-audit candidate adds three optional local ML adapters without changing the approved scope: A11 generic event candidates from a user-selected YAMNet-compatible TFLite model; A14 generic character-presence/cue-frame evidence from a user-selected one-class YOLOX ONNX model; and A12 speech/music/effects source separation through BandIt v2. The A12 adapter requires the exact official `v2-multi` 48 kHz checkpoint (446,680,129 bytes; SHA-256 recorded in the script) and pre-installed `bandit-infer`/PyTorch. It uses direct local checkpoint loading and performs no automatic download or install. The BandIt v2 weights are CC BY-SA 4.0 and are not bundled. A11 does not distinguish background from foreground music or separate sources; A14 does not identify named characters, speakers, faces or voice matches. These are partial foundations only; all real anime-domain and connected-Agent acceptance gates remain required.

The 54 approved requirements remain the product scope; v0.2.1 does not mark them all complete. The current capability ledger records exact evidence for every requirement. The release adds partial local foundations for output delivery, human editing, evidence-backed episode context, reporting, file batches and recovery, targeted range reprocessing, optional conventional noise reduction, and canonical transcript conversion. The full-audit candidate additionally adds opt-in generic TFLite/YAMNet event scoring (A11 partial) and one-class YOLOX character-presence/cue-frame review (A14/A34 partial). They are not trained on the user's target anime set, do not isolate background music, do not separate sources, and do not identify named characters or speakers; model weights are not bundled or downloaded. A12 source separation and automatic voice/character matching remain incomplete. The acceptance criteria still require real runtime and domain validation. A user can choose native-agent, local, or connected-provider routes; no creator-specific hardware, OS, language or budget is imposed. External media transfer and paid usage remain disclosure- and approval-gated.
