# Project Context

## Mission

Build a professional, commercially useful subtitle skill pack for Agensi. The product should be substantially more capable than a basic subtitle generator while remaining lightweight, safe, transparent, agent-native, and practical to use.

## Non-negotiable product principles

1. **Maximum practical quality:** prioritize reliable results, robust edge-case handling, and useful workflows over superficial feature count.
2. **Zero-cost implementation:** do not spend even one cent on development tools, paid APIs, subscriptions, model endpoints, or hosted services. Prefer standard-library code and free local tools.
3. **No quality theater:** do not advertise an unimplemented feature, untested behavior, or unsupported accuracy claim.
4. **Privacy by default:** source media and subtitle files stay local in the scripts. No hidden telemetry, uploads, analytics, or unannounced network calls.
5. **Explicit consent:** do not install dependencies, download model weights, contact external services, overwrite user files, or delete user data without clear permission.
6. **Agensi-first design:** the deliverable must work as an Agensi skill pack, not merely as a desktop app copied into a ZIP.
7. **Separate repositories:** this repository is independent from Anime-Subtitle. Do not modify the original repository as part of this project's work.

## Product scope

The planned pack covers:
- subtitle localization using an AI agent, with cue IDs and timing preserved;
- project glossary and style-guide workflows;
- subtitle integrity and quality audits;
- deterministic glossary consistency and source/translation timing checks;
- safe timecode repair and format conversion;
- optional local video/audio transcription when required local tools are available;
- batch processing and repeatable project reports.

Initial formats: SRT and WebVTT. Other formats are added only after a defined parser, writer, round-trip tests, and documented limitations exist.

## Relationship to Anime-Subtitle

Original desktop app: https://github.com/edris099/Anime-Subtitle

It remains a standalone Windows GUI product. This repository may consult its user requirements, tests, and architecture, but must not import or assume its GUI, package layout, environment, or runtime dependencies. No code is copied until source ownership and licensing are verified and the reuse is technically suitable. New Agensi scripts should be purpose-built and independently testable.

## User / assistant working agreement

The product owner supplies goals, rough prompts, examples, and product decisions. The assistant is responsible for technical design, implementation, repository operations, tests, code review, documentation, and release preparation wherever connected tools permit. Ask the owner only for information or account actions that genuinely require their decision, consent, or private access.

Do not ask the owner to write code or run routine developer commands when the connected tools can perform the work. Be explicit when a task cannot be completed without local access or user action.

## Quality and change-control rules

Before every repository change:
- inspect the target branch and current file contents;
- work on a dedicated branch, not directly on main;
- keep changes focused and reviewable;
- inspect the resulting diff and repository state;
- run the relevant tests and security checks where execution is available;
- report exactly what ran, what passed, what failed, and what could not be tested.

Never say tests passed unless they were actually executed and the results were observed. Never call code production-ready solely because it looks correct.

## Truthful commercial claims

The target is Agensi, but marketplace approval, ranking, sales volume, conversion rate, and income are not guaranteed. Listing terms, payout requirements, platform limits, and competitor offerings must be rechecked before submission.
