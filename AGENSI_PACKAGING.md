# Agensi Packaging and Submission Rules

This document records Agensi public requirements rechecked on 2027-01-01. Recheck the live documentation before every submission because limits and policies may change.

## Product status references

Approved scope is defined in `PRODUCT_REQUIREMENTS.md`; current feature status and acceptance gates are in `CAPABILITY_STATUS.md`. Do not infer completion from package inclusion alone.

## Package format

- Upload one ZIP.
- A valid SKILL.md must contain YAML frontmatter with `name` and `description`.
- Agensi reads optional frontmatter fields including `summary`, `version`, `tags`, `keywords`, and `use_cases`.
- One SKILL.md creates one skill; two or more SKILL.md files create a skill pack.
- A README heading can provide the pack name.
- Scripts, references, templates, configuration examples, and other text files can be included.

## Current documented limits

- Website ZIP upload: maximum 50 MB.
- Website package: maximum 1,000 files.
- A pack can contain up to 50 skills.
- Agent upload path: up to 100 files / 5 MB / text only.
- The buyer's agent receives every SKILL.md plus up to 200 other text files, within 6 million characters per listing.
- Bundled dependencies such as node_modules, site-packages, and Python virtual environments are not allowed.
- Executables and compiled files are rejected or flagged.
- Images and PDFs may be in a ZIP, but the agent cannot read them; use text for all essential instructions and data.
- File and folder names must follow Agensi's published character allowlist and 255-byte name limit; reject leading dashes and control/invisible characters.

## Before testing and upload

- Agensi's packaging guide says to test the Skill with your own agent first; a marketplace listing is served to users only once it is live. A local package test or a private/manual agent test must not be described as a live marketplace test.
- The package builder enforces the published filename rules on every path component: letters and numbers plus spaces, dots, dashes and underscores; it rejects leading dashes, prohibited punctuation, control/invisible characters and components longer than 255 UTF-8 bytes.

## Critical script execution behavior

Agensi documents that scripts are written unchanged to a temporary file, run in the buyer's session, and removed. A script cannot import a separate sibling helper from the package. Every script must be standalone. The builder rejects scripts at 20,000 bytes and applies an additional safety reserve: at least 100 bytes for every script and at least 150 bytes for `media_pipeline.py`. It reports each script's remaining headroom; every script remains standalone and embeds any small constants/schema it needs.

## Security review

Every submission undergoes an automated 8-point scan covering:
1. File structure validation.
2. File type screening.
3. Dangerous command patterns.
4. Secrets detection.
5. Environment-variable harvesting.
6. Network access auditing.
7. Obfuscation detection.
8. Prompt-injection screening.

The platform also performs human review. Passing an automated scan does not guarantee marketplace approval.

## Creator eligibility and IP terms

Agensi's Terms of Service, last updated 2026-12-17, state that a person must be at least 18 and have legal capacity to enter a binding agreement to use the platform, including listing a skill for sale. Use accurate account details; do not falsify age or identity or attempt to bypass eligibility controls. If a parent/guardian may act as the actual account holder and creator under their own details and responsibility, obtain confirmation from Agensi first rather than assuming this is permitted.

The same Terms state that creators retain full ownership and grant Agensi a non-exclusive, worldwide licence to display, distribute, and deliver the listed skill through the platform and agent connection. A buyer receives a permanent, personal, non-transferable licence and may not copy, export, redistribute, or resell the skill. Verify the current Terms again before listing.

## Our packaging policy

- Keep the ZIP below 50 MB with a substantial safety margin.
- Confirm creator eligibility and account/payout requirements before any submission or paid listing.
- Target far below 1,000 files.
- Include only necessary text and source scripts.
- Never package model weights, installers, binaries, or virtual environments.
- Declare optional requirements transparently; do not auto-install them.
- Use explicit input/output file paths and safe defaults.
- Document every external command or domain and why it is used.
- Test scripts in the same standalone form in which the buyer's agent will execute them.

Official references:
- https://www.agensi.io/docs/packaging
- https://www.agensi.io/security
- https://www.agensi.io/docs/creator-quickstart
- https://www.agensi.io/docs/submit-on-the-website


## SubtitleCraft 0.2.1 package layout and validation

**Marketplace status rechecked 2027-01-01:** Agensi reports version 0.2.0 as live and security-approved, with no pending update. The 0.2.1 candidate described below is repository-only, unsubmitted and not live.

The 0.2.1 candidate contains six Skills, twenty-three standalone Python scripts, three shared root text files (`README.md`, `LIMITS.md`, and `MODEL_COMPATIBILITY.md`), plus `MANIFEST.sha256`: 31 ZIP entries (30 source files plus the manifest). Tests, development ledgers, CI workflows and repository-only architecture/security documents are not shipped. The builder executes every script's `--help` from an isolated temporary file, checks the 20 KB script ceiling and internal size budgets, portable non-symlink paths, ZIP CRC and every manifest hash. Both CI runs [53167336060](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/53167336060) and [53167344417](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/53167344417) passed on Python 3.11–3.13 with 301 tests + 65 subtests per job and one FFmpeg skip. Artifact 18411844502 was independently inspected: outer wrapper 134,604 bytes (SHA-256 `c86038979192cf4e4755cfa020e03e8b3c83bf2950b7fd06bbf179187f16aa81`); inner ZIP 136,356 bytes (SHA-256 `9848baa6265fd0f4e10c721b7e7ec043f40bc89dff05edb6441307f87c684e93`), 31 entries, 30/30 manifest hashes match, CRC passes, no symlinks or oversized scripts. This is repository evidence, not Agensi security approval or live Agent acceptance.

A package upload does not make an update live immediately. The current live version continues serving buyers until Agensi approves the submitted higher version; if rejected, the live version remains. Never withdraw or replace the live listing just to force an update. The upload/update should happen only after repo CI and local package validation pass. The current 0.2.1 candidate is not live until Agensi reports approval.


## Strict zero-cost integration rule

The 0.2.1 buyer package excludes paid tool integrations. Do not attach or invoke paid Agensi tools, external ASR APIs, hosted inference, subscription services or third-party media upload/relay. The only permitted processing routes are already-included native Agent capabilities that do not add per-use cost, local tools/model weights already available, and user-supplied transcript/subtitle data. Platform marketplace listings in the capability matrix are research evidence only.

## 0.2.1 security verification

The FFmpeg workflow uses file-protocol and demuxer allowlists. Burn/preview rejects nested playlist references. A dedicated CI job installs FFmpeg on the runner and tests that an HLS playlist cannot read an unselected local file. This is repository-side validation; it does not imply that FFmpeg is installed in every buyer Agent.

## Optional local model tools (0.2.1)

The package includes generic offline TFLite audio-event scoring and YOLOX-s generic character-presence review as optional tools. Model files and runtime dependencies are not bundled or downloaded. Buyers must select existing local model assets with suitable licences. Reports identify them as candidate outputs requiring human review; they do not claim transcription, diarization, named identity or synchronization accuracy.

The audio-event and visual-review scripts are optional local-only tools. Their model files and runtime dependencies are not included in the ZIP; buyers must already have a compatible local model and runtime, and verify licence terms.

## Offline diarization packaging

The 0.2.1 buyer ZIP includes the standalone `media_diarize.py` script only. It does not bundle pyannote, model weights or third-party packages. Buyers must already have pyannote.audio and a complete local pipeline directory; the script loads it offline without a token or download. Model use remains subject to the selected model's license/terms, and anime-domain accuracy requires separate validation.


## Local Demucs integration scope

The 0.2.1 package includes the standalone `media_source_separate.py` script only. It does not bundle Demucs, PyTorch or model checkpoints. Buyers need an existing local Demucs installation and explicitly selected local `.th` or `.yaml` model repository. The runner passes `--repo` to Demucs and never uses its remote model repository. This provides optional music-stem separation only; dialogue/music/effect separation and anime-specific quality remain unverified.


## Offline emotion-model packaging

The 0.2.1 package includes the standalone `media_emotion_detect.py` script only. It does not bundle Transformers, PyTorch, model weights or class files. The buyer must already have an audio-classification model saved locally with its feature extractor and recognized emotion labels. The script uses `local_files_only=True`, offline mode and a temporary empty cache; it never searches/downloads remote models. Model quality, label semantics and anime/dub calibration remain unverified.
