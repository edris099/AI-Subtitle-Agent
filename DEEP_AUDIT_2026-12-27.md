# Deep Audit — 2026-12-27

## Scope and disposition

Audited the public `edris099/AI-Subtitle-Agent` repository at code-bearing commit `fd54291ba686a6c9535223241c5e2df4301f4c5c`, the exact GitHub Actions package artifact, all 6 Skill instruction files, all 12 packaged Python scripts, package construction rules, CI configuration, product requirements, capability ledger, security/testing/roadmap documentation, and the current public Agensi packaging/security/Terms documentation.

**Disposition: local prototype and packaging checks pass; not ready to claim a complete or Agensi-verified subtitle-generation product.** No application code was changed during this audit. Documentation references were synchronized separately.

## Verified evidence

- CI run [52129141455](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/52129141455) passed on Python 3.11, 3.12 and 3.13: **192 tests + 25 subtests per matrix job**, compile checks and package validation.
- Exact built Skill ZIP: 83,888 bytes; SHA-256 `d100da424b0a61bdb7e6035ebb993365dc585d66798025a5972f444255a12d1b`.
- ZIP integrity: 20 entries, 19 payload files plus `MANIFEST.sha256`; CRC passed; all manifest hashes matched; 6 Skills and 12 scripts found.
- All 12 packaged scripts compiled and returned successfully for `--help`. Skill-to-script references resolved to files present in the package.
- Static inspection found no shell-enabled subprocess calls, `eval`/dynamic `exec`, direct HTTP/socket client imports, or environment-variable harvesting in the packaged scripts. The three subprocess execution sites use argument arrays, `shell=False`, and timeouts; the runtime probe's captured-output path is not size-bounded.
- Fresh local synthetic MP4 test: FFprobe identified H.264/AAC; FFmpeg audio preflight and scene analysis completed; Tesseract found `HELLO WORLD` in 3/3 sampled frames. SHA-256 of the input media was unchanged. Report marked no network, upload, install, model download or source modification.
- Basic SRT structural audit, SRT-to-WebVTT conversion, WebVTT audit and collision audit passed.
- Runtime probe environment was this audit container only: Linux, CPython 3.13.5, FFmpeg/FFprobe 7.1.5 and Tesseract available; Faster-Whisper and CTranslate2 unavailable. This is **not** evidence about the user's connected Agensi agent.
- All 54 approved capabilities (16 core + 38 supplementary) remain explicitly partial or planned; no capability is marked fully complete or Agensi-verified. Bilingual subtitle output and SDH remain excluded.

## Reproduced findings

### F-01 — Analysis duration cap can be reported as success (high priority)

`media_analysis.py` limits inspection to `min(media.duration, --max-duration)`, whose default is 1,800 seconds. A reproduced 35-second source analyzed with `--max-duration 30` returned overall `status: success`, despite processing only 30 seconds; the report did not expose a top-level truncation flag or mark the preflight partial. The audio subreport contained `assessment_limit_seconds: 30`, which is not sufficient to make the incomplete run unmistakable.

**Required code fix + regression test:** report the requested/actual assessment duration, add an explicit truncation indicator, and return a clearly partial status whenever the cap excludes source media. Propagate this to OCR and scene analysis too.

### F-02 — Runtime probe follows symbolic links while processing scripts reject them (medium priority)

A reproduced `--media` probe against a symlink returned `file_accessible` and reported the resolved target filename. `media_analysis.py` and `media_pipeline.py` reject a symlink supplied as the selected input path. This can make the preflight claim a file is usable when the actual processing path blocks it.

**Required code fix + regression test:** reject a selected symlink before path resolution, consistently with the downstream processors.

### F-03 — Absolute local paths are embedded in JSON reports (privacy review)

`media_analysis.py` writes an absolute `output_directory`; `media_pipeline.py` writes an absolute output directory in its JSON report. These paths can disclose local usernames, mount points or folder structure when a report is shared. The paths are operationally useful to a local agent, so this is not automatically an exploitable leak, but it should be an explicit disclosure decision.

**Recommended code/documentation fix:** prefer relative paths or report basenames in shareable JSON, and keep the actual delivery path in the agent's immediate response; otherwise document that reports may contain local paths and require review before sharing.

### F-04 — Pipeline report says “No timeout” without explaining the scope (clarity)

The media pipeline applies timeouts to FFmpeg/FFprobe subprocesses, but Faster-Whisper model inference has no internal hard timeout. The report's generic `"No timeout."` limitation is ambiguous and can be read as if every stage lacks a timeout.

**Required wording fix + test:** say explicitly that the model inference call has no internal hard timeout; retain the documented subprocess timeout behavior and agent-level job limit distinction.

### F-05 — Main media pipeline has only 14 bytes of script-size headroom (release engineering)

`media_pipeline.py` is 19,986 bytes. The local packager rejects scripts at 20,000 bytes or more, leaving only 14 bytes of headroom. It passes today, but even a tiny edit can break package generation and CI.

**Required before expanding this file:** refactor/split only after explicit code-change approval, or place future logic in another standalone script while preserving Agensi's no-sibling-import constraint.

### F-06 — Packager does not enforce the full current filename allowlist (low priority)

The current 20 ZIP entries manually conform to Agensi's published filename/folder naming rules. The local builder validates path traversal and ZIP safety, but does not yet enforce every platform filename character/length restriction. A future filename could therefore pass local packaging and be rejected at upload.

**Recommended code fix + tests:** mirror the current official allowlist in the builder. This is not a current-package failure.

### F-07 — Runtime probe output capture has no explicit byte ceiling (low priority)

`agensi_runtime_probe.py` uses `subprocess.run(capture_output=True)` with fixed commands and finite timeouts. Its FFprobe query is restricted to selected metadata fields, so the exposure is limited, but output size is not independently capped as it is in the media-analysis/pipeline wrappers.

**Recommended hardening:** add bounded capture or document why the fixed command/output is sufficiently constrained.

### F-08 — Documentation baseline was stale (resolved in this documentation refresh)

`CAPABILITY_STATUS.md`, `TESTING.md`, `ROADMAP.md` and `CHANGELOG.md` referenced an earlier CI run/commit/artifact. `PROJECT_CONTEXT.md` referred to a development branch although the current repository default and active branch is `main`. These references were synchronized to the latest code-bearing CI evidence.

## Remaining release blockers / unverified claims

1. Real Faster-Whisper inference, installed model weights, language detection quality, WER/CER and timestamp accuracy are unverified. This audit environment did not contain Faster-Whisper or CTranslate2, and no model was downloaded.
2. Actual connected Agensi-agent behavior is unverified: input attachment/path access, temporary script execution permissions, FFmpeg/FFprobe/Tesseract availability, package availability, resource limits, command permissions and output-file delivery.
3. No real multilingual anime sample with trusted reference subtitles was tested. Synthetic tone/text proves only the media-analysis/OCR plumbing.
4. Speaker diarization, music/effect classification, visual-character recognition, voice-character association, ASS export, batch orchestration, resumable processing, preview/editing and several other approved capabilities remain planned or partial per `CAPABILITY_STATUS.md`.
5. Persian/RTL rendering, font availability, rendered pixel width/grapheme metrics, cross-player styling and real A/V synchronization remain unverified.
6. Windows/macOS execution, fuzzing, high-volume stress and malformed-media adversarial testing are incomplete.
7. No LICENSE file was found in the original `Anime-Subtitle` repository or this development repository. No original source code was copied; keep provenance clean and decide the development repository's redistribution licence before third-party distribution.
8. The package builder does not yet automatically check every platform filename naming constraint (F-06).

## Repository governance

- The repository is public and currently has only the `main` branch; there are no open pull requests or issues.
- GitHub reports `main` as **unprotected**. The project decision register now distinguishes owner-authorized low-risk documentation fixes from non-trivial changes, but that policy is not enforced by branch protection.
- This is not a package/runtime defect. Before external collaboration or sustained production work, consider requiring pull requests, successful CI and review for non-trivial changes. Do not enable protection without confirming the desired owner workflow.

## Agensi documentation recheck

Public docs rechecked 2026-12-27:

- Packaging: https://www.agensi.io/docs/packaging
- How agents load skills: https://www.agensi.io/docs/how-agents-load-skills
- How Agensi works: https://www.agensi.io/docs/how-it-works
- Security: https://www.agensi.io/docs/security
- Creator quickstart: https://www.agensi.io/docs/creator-quickstart
- Terms: https://www.agensi.io/terms

The current packaging guide says scripts are run unchanged from temporary files and removed; each script must be standalone; the ZIP upload limit is 50 MB; package size/count and filename rules apply; and creators should test with their own agent first. Agensi serves marketplace listings only once live. A private/manual test must not be represented as a live listing test. The Terms set an 18+ eligibility threshold; this audit performs no account, payout, paid-listing or submission action.

## Next acceptance sequence

1. Obtain code-change approval and fix F-01/F-02 first; address F-03/F-04/F-06/F-07 in the same carefully scoped hardening pass if approved. Re-run complete CI and package checks.
2. Reduce the size pressure in F-05 before adding any more logic to `media_pipeline.py`.
3. Test locally with a short, user-provided media sample plus trusted reference subtitles, without uploads, paid tools, package installation or model downloads.
4. Test the same packaged skills in a permitted isolated agent environment; record exact agent/model/runtime permissions and whether actual files are delivered.
5. Only after these gates pass, prepare truthful listing/demo materials and re-evaluate current Agensi requirements. No publishing or paid-marketplace action is part of this audit.

## Final package-input verification after README clarification

The README now explicitly labels development documents as repository-only and not part of the buyer ZIP. The latest package-input commit is `b2c30e5544ceaa3c9d2b945b282869c77e577096`; CI run [52160896714](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/52160896714) passed on Python 3.11/3.12/3.13 with 192 tests plus 25 subtests in each job. The validated final Skill ZIP is 83,935 bytes with SHA-256 `c38d8ae416aa548f635343edb5e2a3027d6b965ffced41b62ffac71875492b2f`; wrapper artifact `17996482688` is 82,815 bytes with SHA-256 `997533c850c60f8c35a2f63c4a2f2d6fa3aa83cef1abe567ec31211f0e11aac0`. All 20 ZIP entries pass CRC and manifest checks, and all current paths pass the official filename character/length checks. Documentation-only commits after this package-input commit do not change the contents of the buyer ZIP.
