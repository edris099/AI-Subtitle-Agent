# Deep Audit — 2026-12-27

## Scope and disposition

Audited the public `edris099/AI-Subtitle-Agent` repository at code-bearing commit `fd54291ba686a6c9535223241c5e2df4301f4c5c`, the exact GitHub Actions package artifact, all 6 Skill instruction files, all 12 packaged Python scripts, package construction rules, CI configuration, product requirements, capability ledger, security/testing/roadmap documentation, and the current public Agensi packaging/security/Terms documentation.

**Final disposition:** findings F-01 through F-08 are resolved and documented. The final code-bearing commit `a5a10140788753223d61e88be602b9a10be39c15` was validated by CI run [52163374512](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/52163374512): Python 3.11, 3.12 and 3.13 all passed compilation, **199 tests + 62 subtests**, and package validation. The exact package and latest artifact are recorded in the final verification section below. Remaining release gates are external: real ASR against trusted subtitles and a controlled connected-Agent/Agensi test. The product is not yet a complete or Agensi-verified subtitle generator.

## Initial audit evidence (historical snapshot; superseded by final verification below)

- CI run [52129141455](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/52129141455) passed on Python 3.11, 3.12 and 3.13: **192 tests + 25 subtests per matrix job**, compile checks and package validation.
- Exact built Skill ZIP: 83,888 bytes; SHA-256 `d100da424b0a61bdb7e6035ebb993365dc585d66798025a5972f444255a12d1b`.
- ZIP integrity: 20 entries, 19 payload files plus `MANIFEST.sha256`; CRC passed; all manifest hashes matched; 6 Skills and 12 scripts found.
- All 12 packaged scripts compiled and returned successfully for `--help`. Skill-to-script references resolved to files present in the package.
- Static inspection found no shell-enabled subprocess calls, `eval`/dynamic `exec`, direct HTTP/socket client imports, or environment-variable harvesting in the packaged scripts. The three subprocess execution sites use argument arrays, `shell=False`, and timeouts; the runtime probe's captured-output path was not size-bounded at the initial audited revision; this was resolved under F-07.
- Fresh local synthetic MP4 test: FFprobe identified H.264/AAC; FFmpeg audio preflight and scene analysis completed; Tesseract found `HELLO WORLD` in 3/3 sampled frames. SHA-256 of the input media was unchanged. Report marked no network, upload, install, model download or source modification.
- Basic SRT structural audit, SRT-to-WebVTT conversion, WebVTT audit and collision audit passed.
- Runtime probe environment was this audit container only: Linux, CPython 3.13.5, FFmpeg/FFprobe 7.1.5 and Tesseract available; Faster-Whisper and CTranslate2 unavailable. This is **not** evidence about the user's connected Agensi agent.
- All 54 approved capabilities (16 core + 38 supplementary) remain explicitly partial or planned; no capability is marked fully complete or Agensi-verified. Bilingual subtitle output and SDH remain excluded.

## Reproduced findings

### F-01 — RESOLVED: analysis duration cap could be reported as success (high priority)

`media_analysis.py` limits inspection to `min(media.duration, --max-duration)`, whose default is 1,800 seconds. A reproduced 35-second source analyzed with `--max-duration 30` returned overall `status: success`, despite processing only 30 seconds; the report did not expose a top-level truncation flag or mark the preflight partial. The audio subreport contained `assessment_limit_seconds: 30`, which is not sufficient to make the incomplete run unmistakable.

**Resolution:** `media_analysis.py` now reports `analysis_window` (requested limit, processed duration, `truncated`, and status), exposes the assessed duration in audio, scene and OCR subreports, and returns top-level `partial` whenever the cap excludes the source tail. It explicitly states that the unprocessed tail was not inspected. Regression coverage reproduces the 35-second/30-second case and verifies partial status and report content.

### F-02 — RESOLVED: runtime probe followed symbolic links (medium priority)

A reproduced `--media` probe against a symlink returned `file_accessible` and reported the resolved target filename. `media_analysis.py` and `media_pipeline.py` reject a symlink supplied as the selected input path. This can make the preflight claim a file is usable when the actual processing path blocks it.

**Resolution:** `agensi_runtime_probe.py` rejects a selected symbolic link before calling `resolve()`, reports `symbolic_link_rejected`, and never invokes FFprobe for that path. Regression test added.

### F-03 — RESOLVED: absolute local paths in reports and diagnostics (privacy review)

`media_analysis.py` writes an absolute `output_directory`; `media_pipeline.py` writes an absolute output directory in its JSON report. These paths can disclose local usernames, mount points or folder structure when a report is shared. The paths are operationally useful to a local agent, so this is not automatically an exploitable leak, but it should be an explicit disclosure decision.

**Resolution:** media-analysis reports now contain `output_directory_name`; pipeline reports contain `output.directory_name`. Neither stores the absolute output directory. Runtime-probe, media-analysis and media-pipeline diagnostics redact absolute path arguments from returned error text. Three regression tests verify path redaction; Skill and security documentation explain reconstructing a local path from the exact selected base directory plus the generated folder name. Output caps and stderr details are still checked after the child process exits.

### F-04 — RESOLVED: ambiguous pipeline timeout wording (clarity)

The media pipeline applies timeouts to FFmpeg/FFprobe subprocesses, but Faster-Whisper model inference has no internal hard timeout. The report's generic `"No timeout."` limitation is ambiguous and can be read as if every stage lacks a timeout.

**Resolution:** the report now states that Faster-Whisper model inference has no internal hard timeout, while FFmpeg/FFprobe subprocesses are timeout-bounded subject to the outer Agent/job limit. Regression test checks all three distinctions.

### F-05 — RESOLVED: insufficient media pipeline size headroom (release engineering)

`media_pipeline.py` is 19,986 bytes. The local packager rejects scripts at 20,000 bytes or more, leaving only 14 bytes of headroom. It passes today, but even a tiny edit can break package generation and CI.

**Resolution:** `media_pipeline.py` was reduced to 19,402 bytes at this commit (598 bytes below the 20,000-byte hard ceiling). The builder now requires at least 500 bytes of headroom specifically for this script and at least 100 bytes for every other script. CI enforces these budgets.

### F-06 — RESOLVED: packager filename allowlist enforcement (low priority)

The current 20 ZIP entries manually conform to Agensi's published filename/folder naming rules. The local builder validates path traversal and ZIP safety, but does not yet enforce every platform filename character/length restriction. A future filename could therefore pass local packaging and be rejected at upload.

**Resolution:** the builder validates each ZIP path component for permitted letters/marks/numbers, spaces, dots, dashes and underscores; it rejects leading dashes, forbidden punctuation, control/invisible characters, traversal and components over 255 UTF-8 bytes. Tests cover allowed names, forbidden punctuation and Unicode/control edge cases.

### F-07 — RESOLVED: runtime probe output capture had no explicit byte ceiling (low priority)

`agensi_runtime_probe.py` uses `subprocess.run(capture_output=True)` with fixed commands and finite timeouts. Its FFprobe query is restricted to selected metadata fields, so the exposure is limited, but output size is not independently capped as it is in the media-analysis/pipeline wrappers.

**Resolution:** runtime-probe stdout/stderr are written to temporary files, total output is capped at 1 MB, and oversized output returns `output_limit_exceeded`. The cap is checked after process exit, not enforced as a real-time disk quota; this limitation is explicit in the Skill and security docs. Timeout and shell-free execution remain enforced.

### F-08 — RESOLVED: stale documentation baseline

`CAPABILITY_STATUS.md`, `TESTING.md`, `ROADMAP.md` and `CHANGELOG.md` referenced an earlier CI run/commit/artifact. `PROJECT_CONTEXT.md` referred to a development branch although the current repository default and active branch is `main`. These references were synchronized to the latest code-bearing CI evidence.

## Remaining release blockers / unverified claims

1. Real Faster-Whisper inference, installed model weights, language detection quality, WER/CER and timestamp accuracy are unverified. This audit environment did not contain Faster-Whisper or CTranslate2, and no model was downloaded.
2. Actual connected Agensi-agent behavior is unverified: input attachment/path access, temporary script execution permissions, FFmpeg/FFprobe/Tesseract availability, package availability, resource limits, command permissions and output-file delivery.
3. No real multilingual anime sample with trusted reference subtitles was tested. Synthetic tone/text proves only the media-analysis/OCR plumbing.
4. Speaker diarization, music/effect classification, visual-character recognition, voice-character association, ASS export, batch orchestration, resumable processing, preview/editing and several other approved capabilities remain planned or partial per `CAPABILITY_STATUS.md`.
5. Persian/RTL rendering, font availability, rendered pixel width/grapheme metrics, cross-player styling and real A/V synchronization remain unverified.
6. Windows/macOS execution, fuzzing, high-volume stress and malformed-media adversarial testing are incomplete.
7. No LICENSE file was found in the original `Anime-Subtitle` repository or this development repository. No original source code was copied; keep provenance clean and decide the development repository's redistribution licence before third-party distribution.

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

## Remaining governance and external acceptance gates

- **Branch protection:** `main` remains unprotected. The connected GitHub tools available in this session expose reads but no branch-protection write operation; this must be enabled manually in repository Settings if desired. Until then, the documented maintenance policy is not technically enforced.
- **License:** no LICENSE file was found in the original repository or this development repository. Do not copy or redistribute original-project source until rights are confirmed; choose a license for this new repository before third-party reuse.
- **Real ASR and ground truth:** no real Faster-Whisper inference, WER/CER measurement, timing-accuracy measurement, or per-cue confidence calibration has been completed. Do not download models or upload media as part of this remediation.
- **Agensi-connected agent:** no private Agent execution has yet verified temporary-file execution, permissions, local files, installed tools/models, resource limits or output-file delivery. A local package/CI pass is not an Agensi live test.
- **Other capability gates:** diarization, music/effect classification, visual-character recognition, voice-character association, RTL rendering and other planned/partial items remain as recorded in `CAPABILITY_STATUS.md`.

## Next acceptance sequence

1. **Completed:** final code-bearing commit `a5a10140788753223d61e88be602b9a10be39c15` passed CI run [52163374512](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/52163374512) on Python 3.11/3.12/3.13, with 199 tests + 62 subtests per job, compilation and package validation. Latest wrapper artifact: `17997800103`, 83,600 bytes, SHA-256 `1766fb7da26edddf4fdf2fadb8d9c81ba6a1b8c44ae819effaa3db2633cf929e`; it expires 2027-01-03 19:58:59 UTC. The inner Skill ZIP remains 84,708 bytes with SHA-256 `a617c8eea7f8d7f70ae9451caff293067ec12b5891812c9e3dc8b64e35f46db4`.
2. Run a no-network local test using a user-approved short media sample and trusted subtitle reference; do not install packages or download weights without separate explicit consent.
3. Test the packaged Skills in a permitted isolated connected-Agent environment and record actual file input, subprocess, runtime and output-delivery evidence. Do not treat this as marketplace publication.
4. Only after those gates pass, consider product demo/listing preparation subject to Agensi eligibility and current policies. No publish, payout or paid-marketplace action is part of this remediation.

## Final package-input verification after README clarification

The README now explicitly labels development documents as repository-only and not part of the buyer ZIP. The latest package-input commit is `b2c30e5544ceaa3c9d2b945b282869c77e577096`; CI run [52160896714](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/52160896714) passed on Python 3.11/3.12/3.13 with 192 tests plus 25 subtests in each job. The validated final Skill ZIP is 83,935 bytes with SHA-256 `c38d8ae416aa548f635343edb5e2a3027d6b965ffced41b62ffac71875492b2f`; wrapper artifact `17996482688` is 82,815 bytes with SHA-256 `997533c850c60f8c35a2f63c4a2f2d6fa3aa83cef1abe567ec31211f0e11aac0`. All 20 ZIP entries pass CRC and manifest checks, and all current paths pass the official filename character/length checks. Documentation-only commits after this package-input commit do not change the contents of the buyer ZIP.

## Final remediation verification — 2026-12-27

The complete remediation set was committed and validated in CI run [52163186665](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/52163186665), package-input commit `75014b2512247276803777abdc86404f496f2299`. Python 3.11, 3.12 and 3.13 each passed **199 tests plus 62 subtests**, compilation and package validation.

The exact buyer ZIP rebuilt by CI is **84,708 bytes**, SHA-256 `a617c8eea7f8d7f70ae9451caff293067ec12b5891812c9e3dc8b64e35f46db4`. Artifact `17997268266` is 83,600 bytes (wrapper SHA-256 `e1b67d66a68697d9be101511fa1c5a02d103f81e5300fa829dd9b8eb5705f`; expires 2027-01-03 19:57:16 UTC). The inner Skill ZIP was independently downloaded, extracted and verified: 20 entries, 19 manifest payloads, all CRC and SHA-256 checks passed, 6 Skills and 12 scripts. All 12 packaged scripts compiled and returned successful `--help`; every path passed Agensi's exact filename allowlist and 255-byte check.

Final script sizes include:
- `media_pipeline.py`: 19,402 bytes; 598 bytes below the 20,000-byte guideline. The builder requires at least 500 bytes of headroom for this script.
- `media_analysis.py`: 19,028 bytes.
- `subtitle_qc.py`: 19,740 bytes.
- `subtitle_localize.py`: 19,896 bytes.
- Every other script also retains at least the builder's 100-byte reserve.

A manual synthetic 35-second audio/video file was analyzed with a 30-second cap using the exact final packaged `media_analysis.py`. The real FFmpeg/FFprobe run returned exit code 3 and `partial`; the top-level `analysis_window.truncated` was true, and audio/scene windows both reported 30 seconds. The saved JSON contained no absolute local path. Running the final packaged Runtime Probe against a symbolic link returned `symbolic_link_rejected`. CI adds regressions for error-message path redaction in all three subprocess wrappers, bounded runtime-probe output, timeout-report semantics, filename edge cases and manifest path validation.

**Resolution status:** F-01 through F-08 are resolved and covered by tests or documentation updates. The exact package was independently verified, and the final documentation-only repository HEAD also passed CI. The only outstanding repository governance items from this audit are manual branch-protection setup (the connected GitHub integration exposes only reads for that setting) and an owner decision on the development repository's LICENSE. Neither was silently changed.

The remaining product acceptance gates are external to these fixes: real Faster-Whisper inference against trusted human-labelled subtitles, actual connected-Agent/Agensi execution and output-file delivery, real RTL/player rendering, and the planned/partial capabilities in `CAPABILITY_STATUS.md`. This remediation does not claim these have passed.


## Verified documentation-only synchronization — 2026-12-27

The last code-bearing commit is `a5a10140788753223d61e88be602b9a10be39c15`; it passed CI run [52163374512](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/52163374512). The subsequent documentation-only synchronization commit `9a32965de944a8c706ce228f80dadf6c02fc96c7` also passed CI run [52163861675](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/52163861675) on Python 3.11, 3.12 and 3.13 (199 tests plus 62 subtests per job, compile and package validation all successful). That run produced wrapper artifact `17996553998` (83,600 bytes; SHA-256 `5fd3d32bc3004ae6c82cb5d9a9a0823bd7841aefd911c8b6538f08a4d10f6f01`; expires 2027-01-03 20:02:54 UTC). I downloaded and checked the exact wrapper and inner ZIP: wrapper CRC passed; inner ZIP is 84,708 bytes, SHA-256 `a617c8eea7f8d7f70ae9451caff293067ec12b5891812c9e3dc8b64e35f46db4`; all 20 entries passed CRC and all 19 manifest hashes matched, with 6 Skills and 12 scripts. The repository's `main` remains unprotected, there are no open pull requests or issues, and no LICENSE has been selected. Real Faster-Whisper inference and connected-Agent/Agensi execution remain unverified; no publishing, payout, package/model installation or media upload was performed.
