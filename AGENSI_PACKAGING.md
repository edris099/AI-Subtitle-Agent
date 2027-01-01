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

The planned buyer package contains six Skills, twenty-six standalone Python scripts, and three shared root text files (`README.md`, `LIMITS.md`, and `MODEL_COMPATIBILITY.md`), plus `MANIFEST.sha256`. Tests, development ledgers, CI workflows and repository-only architecture/security documents are not shipped. The expected archive therefore contains 36 ZIP entries (35 source files plus the manifest). The builder checks that every script is independently executable from a temporary file, each remains below Agensi's 20 KB guideline with an internal reserve, all package paths are portable and non-symlinked, ZIP CRC is valid, every source file matches the SHA-256 manifest, and the archive stays below 50 MB. The final count/hash/size are not considered verified until the newly generated CI artifact is independently inspected.

A package upload does not make an update live immediately. The current live version continues serving buyers until Agensi approves the submitted higher version; if rejected, the live version remains. Never withdraw or replace the live listing just to force an update. The upload/update should happen only after repo CI and local package validation pass. The current 0.2.1 candidate is not live until Agensi reports approval.


The batch resume manifest is privacy-sensitive because it stores absolute selected paths; it is created with owner-only POSIX permissions and updated atomically. The speaker-map JSON is also created with owner-only POSIX permissions. Windows access is governed by the buyer's user/ACL configuration.


The 0.2.1 candidate's 26 standalone scripts include optional local TFLite event scoring, local YOLOX generic-character frame review, human-reviewed per-cue visibility evidence and independent transcript-to-subtitle temporal coverage audit. These tools require model/runtime assets selected by the buyer when applicable; model weights are not bundled. The expected 36-member ZIP layout is six Skills + 26 scripts + README/LIMITS/MODEL_COMPATIBILITY + MANIFEST.sha256. Recount and verify every member against the freshly generated artifact; do not rely on the count alone.


The 0.2.1 candidate now includes four additional review tools: local TFLite audio-event scoring, local YOLOX generic character-presence review, a human-approved per-cue visibility map, and temporal subtitle coverage against an independent transcript. The expected buyer archive contains 36 entries (6 Skills + 26 scripts + 3 shared root documents + SHA-256 manifest). Only a fresh CI artifact after all final changes can verify this count and its hashes; prior artifacts are stale.
