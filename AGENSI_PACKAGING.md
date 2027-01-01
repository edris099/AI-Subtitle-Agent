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

The current tested release candidate is branch `release/subtitlecraft-0.2.1-hardening-2027-01-01`, buyer-package source head `5cd2991db2b407567b49b576fbbbbc12f66eb74c`. Its inner buyer ZIP contains six Skills, 27 standalone Python scripts, three shared root text files (`README.md`, `LIMITS.md`, and `MODEL_COMPATIBILITY.md`), plus `MANIFEST.sha256`: 37 entries (36 payload files plus the manifest). Tests, development ledgers, CI workflows and repository-only architecture/security documents are not shipped. Exact-head CI run [53206062994](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/53206062994) passed on Python 3.11–3.13 and in the FFmpeg-enabled job. Artifact `18427303998` was independently inspected: CRC passed, all 36 manifest hashes match, no symlinks or forbidden binaries were present, all 27 scripts compile and pass isolated `--help`, all six Skill versions are 0.2.1, and the largest script is 19,844 bytes. The inner ZIP is 168,730 bytes with SHA-256 `31d22a163474ac5f21d912759cdc3ba24106ea33c29b7cff31be8e46b33c9d14`; wrapper digest is `9f16b31bce454893e3b027c7d4c02168bf0c5eadfef5df931293e660d370d5d1`. Optional YAMNet/TFLite, YOLOX/ONNX, pyannote and Demucs model weights are not bundled. Demucs repository scanning has a 512-entry cap, YAML bags have a 256 KiB cap, checksum suffixes are validated, and only independently trusted PyTorch checkpoints may be loaded; PyTorch 2.6+ weights-only behaviour may reject some legacy checkpoints. Repository tests and archive validation do not constitute Agensi security approval, connected-Agent acceptance or model-quality validation.

A package upload does not make an update live immediately. The current live version continues serving buyers until Agensi approves the submitted higher version; if rejected, the live version remains. Never withdraw or replace the live listing just to force an update. The upload/update should happen only after repo CI and local package validation pass. The current 0.2.1 candidate is not live until Agensi reports approval.
