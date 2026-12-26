---
name: Subtitle Localization Workflow
description: Translate SRT and WebVTT subtitle projects with stable cue IDs, preserved timing, glossary guidance, and completeness checks.
summary: Prepare contextual translation batches, validate returned cues, and retain source timing.
version: 0.1.0
tags:
  - translation-localization
  - subtitles
  - video
keywords:
  - SRT translation
  - WebVTT translation
  - subtitle localization
  - subtitle glossary
  - bilingual subtitles
use_cases:
  - Translate an SRT or WebVTT subtitle file without changing cue timings.
  - Apply project glossary and character-name terminology consistently.
  - Review a translated subtitle file for missing or duplicated cues.
---

# Subtitle Localization Workflow

The agent performs the language translation; the local script protects cue identity, order, and timing.

## Inputs

Confirm the source file and target language. Ask for the target locale, tone, audience, and glossary/style guide when relevant. Do not invent terminology. Without style instructions, use natural concise dialogue while preserving meaning and character voice.

## Privacy and cost

The scripts do not call a translation API. The selected agent model performs translation, so its provider may process subtitle text under its own privacy and billing terms. Disclose this before sending sensitive content to a cloud model. A local agent model may be used where available; do not claim offline operation unless the selected model is local.

## Workflow

1. Inspect only the user-selected SRT or VTT file. Do not scan unrelated folders.
2. Ask before installing packages, downloading models, contacting external services, or overwriting files. The script requires only the Python standard library.
3. Fetch scripts/subtitle_localize.py from this skill pack's file index. Agensi supplies the exact script as a temporary file. Run that supplied file with:
   
   prepare "SOURCE.srt" --out "translation-batches.json" --target-language "TARGET LANGUAGE" --batch-size 40 --context 1

   Do not assume the ZIP is unpacked in a persistent folder. Do not retype or modify the script, and do not import a sibling helper. For local repository tests, prefix with python scripts/subtitle_localize.py.
4. Read the generated JSON and user glossary/style guide. Translate only each cue's source_text; use neighboring context only to resolve meaning. Preserve speaker labels, formatting tags, placeholders, and non-speech markers.
5. Return JSON with this structure:

   {"schema":"subtitlecraft.translations.v1","source_sha256":"COPY_EXACTLY_FROM_BATCH_FILE","target_language":"TARGET LANGUAGE","translations":[{"id":"cue-000001","text":"TRANSLATED TEXT"}]}

   Include every cue ID exactly once. Do not change IDs or add/remove cues. Do not fabricate unclear dialogue.
6. Apply translations with the same supplied temporary script:

   apply "SOURCE.srt" "translations.json" --out "SOURCE.translated.srt"

   For local tests, prefix with python scripts/subtitle_localize.py. Keep the output extension consistent with the source. The tool rejects missing, duplicate, extra, empty, or stale translations and checks protected tokens.
7. Run Subtitle QA Inspector on the result using target-language limits agreed with the user.
8. Report output paths, translated cue count, warnings, and model used if known. Structural checks do not prove semantic accuracy.

## Safety

- Never overwrite the source or change timestamps during translation.
- Never silently drop cue IDs, WebVTT identifiers/settings, header fields, NOTE, STYLE, or REGION blocks.
- If translation JSON is incomplete or its fingerprint does not match, do not produce a final file.
- Recommend human review for names, jokes, idioms, lyrics, legal/medical content, and culturally sensitive dialogue.
