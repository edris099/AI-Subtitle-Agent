# Changelog

All entries describe changes that have been committed and inspected. Test status is stated explicitly.

## 2026-12-26 — Glossary integrity prototype
- Added a fourth Agensi skill for glossary consistency and source/translation timing integrity.
- Added a standalone standard-library auditor for SRT/WebVTT, required terminology checks, cue-count comparison, and exact timestamp comparison.
- Added six unit tests for successful matches, missing terms, timing/count mismatches, whole-word behavior, invalid schemas, and target-language mismatch.
- Local verification: compileall completed; pytest reported 25 passed on Python 3.13. The new tests are not yet verified in GitHub Actions.

## 2026-12-26 — Core prototype and Agensi skill foundation
- Added three focused skills: Subtitle Localization, Subtitle QA Inspector, and Subtitle Timing and Format Toolkit.
- Added standalone standard-library scripts for SRT/WebVTT QA, conversion, time shifting/scaling, translation-batch preparation, and safe translation application.
- Added stable translation cue IDs, source SHA-256 fingerprint checks, complete cue coverage checks, and protected markup/placeholder validation.
- Added unit tests for parsers, audits, timing, WebVTT preservation, localization exchange, CLI round-trips, and file safety.
- Updated product documentation and roadmap to distinguish implemented prototype capabilities from future features.
- Local verification before GitHub upload: compileall completed; pytest reported 19 passed on Python 3.13.
- Not verified yet: Python 3.11/3.12 CI matrix, Agensi script execution, full ZIP security scan, semantic translation quality, and real subtitle synchronization against source media.

## 2026-12-26 — Project foundation
- Added durable project context, product scope, roadmap, architecture, competitor snapshot, Agensi packaging rules, security requirements, and decision register.
- Confirmed the repository is separate from Anime-Subtitle.
- No application code existed at this point; no runtime test suite was run.
