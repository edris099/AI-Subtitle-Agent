## 2027-01-02 — exact-head PyTorch/Demucs safety verification

- Documented the PyTorch checkpoint trust boundary: upstream Demucs calls `torch.load`; PyTorch warns against untrusted checkpoints. The `weights_only=True` default from PyTorch 2.6 may reject some legacy serialized checkpoints; do not weaken protections for unknown files.
- Model repositories now have hard limits of 512 entries and 256 KiB per YAML bag. Checksummed local `.th` filenames require a non-empty lowercase hexadecimal SHA-256 prefix (1–64 characters).
- Diarization output and CLI summary report `partial` when the six-hour duration cap truncates the recording; timeout controls cover FFprobe/FFmpeg only.
- Exact-head CI run [53206062994](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/53206062994) passed: 382 tests + 65 subtests on each of Python 3.11/3.12/3.13 (four FFmpeg-dependent skips per matrix job), and 386 tests + 65 subtests in the FFmpeg-enabled job.
- Artifact `18427303998` was independently inspected: 37 ZIP entries, CRC and all 36 manifest hashes passed, six Skills at 0.2.1, 27 scripts compile and pass isolated `--help`, no symlinks/forbidden binaries, maximum script 19,844 bytes. Inner ZIP: 168,730 bytes; SHA-256 `31d22a163474ac5f21d912759cdc3ba24106ea33c29b7cff31be8e46b33c9d14`.
- All 54 approved capabilities remain partial; live connected-Agent workflow, anime-domain quality/RTL evaluation and Agensi submission remain outstanding.

## 2027-01-02 — Demucs checkpoint hardening and exact-head package verification

- Bounded Demucs model-repository scans to 512 entries and each YAML bag to 256 KiB; both are hard limits. Checksummed `.th` filenames now require a non-empty lowercase hexadecimal SHA-256 prefix (1–64 characters).
- Added an explicit warning that Demucs delegates `.th` loading to PyTorch `torch.load`; only independently trusted, licensed checkpoints may be used. A filename checksum does not authenticate source provenance.
- Diarization reports and CLI summaries now both return `partial` when the six-hour duration cap truncates the recording. The CLI timeout covers FFprobe/FFmpeg, not in-process pyannote inference; the outer Agent runtime remains the effective limit.
- Exact-head CI run [53205586205](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/53205586205) passed: 382 tests + 65 subtests on each of Python 3.11/3.12/3.13 (four FFmpeg-dependent skips in each matrix job), and 386 tests + 65 subtests in the FFmpeg-enabled job.
- Artifact `18428340697` was independently inspected: 37 ZIP entries, CRC and all 36 manifest hashes passed, six Skills at 0.2.1, 27 scripts compile and pass isolated `--help`, no symlinks/forbidden binaries, maximum script 19,844 bytes. Inner ZIP: 168,459 bytes; SHA-256 `404f0b428bb20471747dd1120f7c6246b1729d1231a459ba4f1228a73e8b9b57`.
- All 54 approved capabilities remain partial; live connected-Agent workflow, anime-domain quality/RTL evaluation and Agensi submission remain outstanding.

## 2027-01-01 — subtitle input hardening and current 27-script package verification

- Fixed subtitle validation order so subtitle_delivery.py checks its 100 MiB input cap before reading burn/preview subtitle content.
- Added a 32 MiB hard size cap to media_visual_review.py subtitle-reference input; oversize files are rejected by stat() before read_text.
- Added regression tests proving both oversized subtitle paths reject before file contents are read.
- Exact-head CI run [53198043743](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/53198043743) passed: 378 tests + 65 subtests on each of Python 3.11/3.12/3.13 (four FFmpeg-dependent skips per matrix job), and 382 tests + 65 subtests in the FFmpeg-enabled job.
- Artifact 18423604268 was independently inspected: 37 ZIP entries, CRC and all 36 manifest hashes passed, six Skills at 0.2.1, 27 scripts compile and pass isolated --help, no symlinks/forbidden binaries, maximum script 19,899 bytes. Inner ZIP: 167,277 bytes; SHA-256 42eaec6bb6821b882a63bfa9aae35b02a0039c95f77d4eafd1f2c5676a2a49a8.
- The product remains a partial prototype: all 54 capabilities remain partial, no live connected-Agent workflow or anime-domain quality/RTL evaluation has been accepted, and 0.2.1 has not been submitted.

## 2027-01-01 — Demucs/YAMNet hardening and 27-script package verification (previous)

- Fixed Demucs local model selection to accept the official `signature-checksum.th` filename form, while rejecting duplicate signatures and malformed filenames.
- Changed Demucs diagnostics to be drained and capped while the process runs; added a default 4 GiB combined stem-output cap monitored during execution. Explicit `--max-diagnostic-bytes 0`, `--max-output-bytes 0`, and `--timeout 0` disable their local caps.
- Added regression tests for checksummed model weights, YAML bags, duplicate signatures, live process termination on timeout/output caps, and output-cap opt-out.
- Corrected YAMNet event scoring to use a 0.48-second hop for its sliding-window inference and added regression tests.
- Exact-head CI run [53193272306](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/53193272306) passed: 376 tests + 65 subtests on each of Python 3.11/3.12/3.13 (four FFmpeg-dependent skips per matrix job), and 380 tests + 65 subtests in the FFmpeg-enabled job.
- Artifact `18422499742` was independently inspected: 37 ZIP entries, CRC and all 36 manifest hashes passed, six Skills at 0.2.1, 27 scripts compile and pass isolated `--help`, no symlinks/forbidden binaries, maximum script 19,899 bytes. The updated buyer ZIP (including the model-compatibility guide and README) is 167,104 bytes; SHA-256 `82bc0fabaae2a1543c246cd1450e66e20a59fa1e700353f3635b23ed1baef5bb`.
- This remains a partial local prototype. The 54 capabilities remain 54 partial, 0 planned, 0 complete. No live Agensi buyer-Agent test, anime-domain Japanese ASR/Persian RTL benchmark, or Agensi review has been completed.

## 2027-01-01 — A12 local source-separation foundation (0.2.1 candidate)

- Added `media_separate.py`, an opt-in local Demucs adapter requiring a pre-installed package and an explicitly selected local model repository.
- The wrapper always passes Demucs `--repo` to use its local model loader; it does not download model weights, install dependencies, transfer media or overwrite source files.
- Generic model stems and vocals-versus-rest are estimates only. Dialogue/music/effect separation is not validated for anime; A12 remains partial pending labelled evaluation.
- Added mocked tests for offline routing, local model path validation, symlinks, no-overwrite, timeout and failure reporting.

## 2027-01-01 — Earlier 27-script release verification (superseded by the hardening run above)

- Current PR #17 branch head: `9e0b8811936eb975bc63c202abe6354519b2afda`; GitHub Actions run [53189440224](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/53189440224) passed on Python 3.11, 3.12 and 3.13 plus the FFmpeg-enabled security job.
- Each Python matrix job reported 369 passed, 4 skipped and 65 subtests; FFmpeg-enabled job reported 373 passed and 65 subtests.
- The current buyer ZIP contains six Skills, 27 standalone scripts, three shared root documents and `MANIFEST.sha256`: 37 entries. Independent inspection confirmed CRC, all 36 manifest hashes, all six Skill versions 0.2.1, compilation of every script, no symlinks, and a maximum script size of 19,899 bytes.
- Inner ZIP size: 165,672 bytes; SHA-256: `e592bb1c4731a90ced9817703c6c6663766123ccab5ac1b2a306df7ddfdd2e04`. All 27 scripts passed isolated `--help`; the Demucs model inference remains mocked in tests.
- The 54 approved capabilities remain partial, not complete or Agensi-verified. No live connected-Agent test, Agensi security review, Japanese/Persian anime benchmark or RTL/player validation has passed. Version 0.2.1 is not submitted or live.

## 2027-01-01 — Earlier 26-script hardening candidate (historical; superseded)

- Current release branch: `release/subtitlecraft-0.2.1-hardening-2027-01-01`, head `14b7c076bab705c02fd895f61c675ec2cdf1e153`.
- This historical candidate contained six Skills, 26 standalone scripts, three shared root documents and `MANIFEST.sha256`: 36 entries total. Its artifact does not validate the current 27-script release branch.
- The current additions include offline local diarization, generic YAMNet event scoring, generic YOLOX character-presence/frame review, temporal transcript-coverage flags, and human-reviewed visible/off-screen evidence mapping. None proves character identity, speech/music separation, semantic omission, lip-sync or anime-domain accuracy.
- `media_diarize.py` is a partial optional local adapter. It requires an already-present user-selected pyannote pipeline and keeps recording-local overlapping speaker turns; no model weights are bundled or downloaded.
- At that point in the project, 53 capabilities were partial and A12 source separation remained planned; the current 27-script candidate adds only a partial Demucs foundation. No capability is Agensi-verified.
- Historical exact-head GitHub Actions run [53183529189](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/53183529189) passed: Python 3.11, 3.12 and 3.13 each reported 361 passed, 4 skipped and 65 subtests passed; the FFmpeg-enabled security job reported 365 passed and 65 subtests passed.
- Independently inspected the downloaded package: inner ZIP has 36 entries, valid CRCs, all 35 manifest hashes match, all six Skills declare version 0.2.1, all 26 scripts compile, no symlinks were present, and the largest script is 19,899 bytes. Inner ZIP size: 160,259 bytes; SHA-256: `9f1f299ca36ba76f578206295d8854613336609de06f090aff37d6458de30e5c`.
- CI/package verification is not Agensi security approval, live connected-Agent execution, Japanese/Persian anime quality validation, RTL player rendering, or proof of output delivery. Version 0.2.1 has not been submitted or published.

## 2027-01-01 — Release audit and safety-cap controls

- Added explicit per-command resource-cap overrides and documented global `--no-safety-limits` opt-outs; batch manifests record the mode and preserve compatibility with legacy manifests.
- Hardened private batch and speaker-map file creation, required human approval against an explicit character database, and rejected duplicate JSON keys in batch, delivery and reprocessing reports.
- Added per-recording speaker-to-character mapping candidates with evidence references; no automatic voice/visual identity claim is made.
- Corrected the media pipeline report version and CLI documentation; compute type remains backend-selected and is not exposed as a CLI override.
- Verified the 21-script, 6-Skill candidate on Python 3.11–3.13: 301 tests + 65 subtests per job, one FFmpeg integration skip. The 31-entry CI artifact passed ZIP CRC and all 30 manifest hashes.
- Repository verification is not Agensi security review, live connected-Agent acceptance or anime-domain quality validation. Capability status remains 52 partial, 2 planned and 0 complete; the candidate has not been submitted or delivered.

## 2027-01-01 — Initial no-incremental-cost draft (superseded)

- Reworked the primary Anime-Subtitle workflow to use only no-extra-charge native Agent capabilities, local tools/models already available, or user-supplied transcripts.
- Removed creator-specific assumptions about operating system, hardware, model, language, agent, and budget. The local runtime probe is now optional and does not block native-agent or subtitle-only workflows.
- Removed paid/hosted provider adapters and quote/run/poll instructions from the buyer-facing Skill. Third-party media transfer, paid processing and additional per-use charges are excluded, not consent-gated options.
- Made the local CTranslate2 path explicitly optional and hardware-adaptive; CPU, CUDA, and experimental MPS are not imposed on buyers.
- Aligned all six Skill frontmatter versions to 0.2.1 and updated product requirements, decisions, runtime evidence, capability status, and roadmap.
- The initial strict no-incremental-cost draft did not make unavailable transcription possible. The current policy instead prefers local/native processing and permits an external route only when actually exposed by the buyer's Agent after exact privacy/cost disclosure and explicit approval; if no route is approved or available, use a user-supplied transcript. Live Agensi execution, anime-domain accuracy and output delivery still require real-agent validation.

## 2026-12-31 — Hardware-adaptive transcription and full-window OCR

- Removed the pipeline's unconditional CPU/INT8 choice. Faster-Whisper now receives CTranslate2 `device=auto` and `compute_type=auto` by default; explicit CPU/CUDA/MPS device overrides are available, with MPS documented as experimental and explicit-only. CPU threads default to 0 for CTranslate2's runtime-selected behavior.
- The processing report records backend and compute details exposed by the loaded engine; an unresolved `auto` value is not proof that an accelerator was selected. Existing model weights remain local-only; no install, model download, network transfer or paid service was introduced.
- Corrected OCR frame sampling so the bounded frame budget is spread across the selected analysis window rather than exhausted at the beginning of a long video.
- Removed arbitrary upper/lower bounds on user-selected chunk size/overlap, beam size, cue duration/CPL/line/CPS/word-gap, OCR interval/frame count and scene-candidate count; values are validated for finiteness and mathematical validity. The default settings remain conservative; actual Agent resources are still the practical constraint.
- Exposed the transcription duration and chunk-count safeguards independently: defaults remain 6 hours and 1,000 chunks, `--max-duration 0`/`--max-chunks 0` disable the corresponding cap explicitly, and the report records the configuration. The report records requested/effective interval, sample count and last sampled timestamp. `--max-frames` accepts any positive count; `--max-duration 0` means explicitly analyze the full media.
- Hardened subtitle QA so direct API calls and CLI reject NaN/infinite CPL, line-count and CPS thresholds.
- Added regression tests for backend selection, uniform OCR coverage, expanded frame limits, unlimited-duration analysis and non-finite QA limits.
- These changes are local implementation work only. Actual CUDA/MPS behavior, live Agensi script execution/file delivery, anime-domain accuracy, Persian/RTL player rendering and the remaining planned capabilities are still release gates.

## 2026-12-27 — Final repository and evidence synchronization

- Rechecked the GitHub default branch. The final code-bearing commit is `a5a10140788753223d61e88be602b9a10be39c15`; the following documentation-only sync commit `9a32965de944a8c706ce228f80dadf6c02fc96c7` was also verified.
- Verified code CI run [52163374512](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/52163374512) and subsequent docs-only CI run [52163861675](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/52163861675): Python 3.11, 3.12 and 3.13 all passed compilation, 199 tests plus 62 subtests per job, and package validation in both runs.
- Synchronized the current CI/artifact baseline in `TESTING.md`, `CAPABILITY_STATUS.md`, and `AGENSI_CAPABILITY_MATRIX.md`; clarified historical versus current evidence in `DEEP_AUDIT_2026-12-27.md`.
- Latest checked Actions wrapper artifact: `17996553998`, 83,600 bytes, SHA-256 `5fd3d32bc3004ae6c82cb5d9a9a0823bd7841aefd911c8b6538f08a4d10f6f01`; exact inner Skill ZIP remains 84,708 bytes, SHA-256 `a617c8eea7f8d7f70ae9451caff293067ec12b5891812c9e3dc8b64e35f46db4` and passed all CRC/manifest checks.
- Confirmed there are no open PRs or issues, `main` is unprotected, and no LICENSE has been selected. These owner/governance decisions remain open; no settings, licensing or publication changes were made.
- Real Faster-Whisper inference, trusted-subtitle accuracy, connected-Agent/Agensi execution and output delivery remain unverified. No models or packages were installed, no media was uploaded, and no marketplace listing or payout action was taken.

## 2026-12-27 — Remediation of deep-audit findings

- Fixed media-analysis duration-cap reporting: the analysis now records requested and processed duration, propagates its actual window to audio/scene/OCR stages, and returns `partial` whenever the duration cap truncates the source.
- Made the runtime capability probe reject symbolic links before resolving paths; added disk-backed temporary stdout/stderr capture with a 1 MB combined output ceiling and explicit `output_limit_exceeded` status.
- Removed absolute output-directory paths from media-analysis and transcription JSON reports. Local paths are redacted from subprocess diagnostics in both media scripts and the runtime probe.
- Clarified in the pipeline report that only Faster-Whisper inference lacks an internal hard timeout; FFmpeg/FFprobe subprocesses retain explicit timeouts and are still bounded by the outer job runtime.
- Reduced `media_pipeline.py` to 19,402 bytes and made the builder enforce 500 bytes of headroom for it plus 100 bytes for each other script.
- Added exact Agensi ZIP filename validation for every path component, including prohibited punctuation, leading dashes, control/invisible characters and the 255-byte UTF-8 limit. Hardened manifest verification so malformed or split paths are rejected before archive lookup.
- Added regression tests for duration truncation, symbolic links, output-size caps, error-path redaction, timeout semantics, filename edge cases and script-size reserves.
- Final CI run [52163186665](https://github.com/edris099/AI-Subtitle-Agent/actions/runs/52163186665) passed **199 tests + 62 subtests** on Python 3.11/3.12/3.13. Exact package: 84,708 bytes, SHA-256 `a617c8eea7f8d7f70ae9451caff293067ec12b5891812c9e3dc8b64e35f46db4`; artifact `17997268266` is 83,600 bytes (SHA-256 `e1b67d66a68697d9be101511fa1c5a02d103f81e5300fa829dd9b8eb5705f`).
- Independently unpacked the exact artifact and verified 6 Skills, 12 scripts, 20 ZIP entries, 19 matching manifest hashes, all CRCs, every script's compilation and `--help`, and all package path names. Real synthetic 35-second FFmpeg analysis with a 30-second cap correctly returned `partial`; symlink probe returned `symbolic_link_rejected`.
- No model weights were downloaded, no packages were installed, no user media was uploaded, and no Agensi marketplace submission or publication was performed.

## 2026-12-27 — Deep audit and evidence refresh

- Rechecked the current main-branch code-bearing commit and CI: run `52160896714`, package-input commit `b2c30e5544ceaa3c9d2b945b282869c77e577096`, with 192 tests plus 25 subtests passing on Python 3.11, 3.12 and 3.13.
- Independently downloaded and verified the exact CI package: 6 Skills, 12 standalone scripts, 20 ZIP entries, 19 manifest entries, valid CRCs and matching SHA-256 hashes. The final Skill ZIP is 83,935 bytes (SHA-256 `c38d8ae416aa548f635343edb5e2a3027d6b965ffced41b62ffac71875492b2f`); `media_pipeline.py` is 19,986 bytes.
- Re-ran local synthetic media-analysis with FFmpeg, FFprobe and Tesseract; OCR recovered `HELLO WORLD` in all 3 sampled frames, and the source media hash was unchanged. Basic SRT QA, SRT-to-WebVTT conversion, WebVTT QA and collision audit also passed.
- Re-ran the runtime probe only in the audit container; Faster-Whisper and CTranslate2 were unavailable. This is not an Agensi-agent test and does not validate ASR inference.
- Reproduced a duration-cap reporting defect in `media_analysis.py` and a symbolic-link handling inconsistency in `agensi_runtime_probe.py`; also recorded report-path privacy, timeout wording, packaging filename-validation and script-size-headroom risks in `DEEP_AUDIT_2026-12-27.md`.
- Synchronized the CI baseline and Agensi documentation references. **No application code or packaged script was changed during this audit. The final package artifact is `17996482688` (82,815 bytes; SHA-256 `997533c850c60f8c35a2f63c4a2f2d6fa3aa83cef1abe567ec31211f0e11aac0`).**

## 2026-12-27 — Subprocess and WebVTT parser hardening

- Corrected embedded-NUL validation in both media subprocess wrappers so invalid arguments are rejected before invoking the operating-system process API.
- Corrected whitespace normalization for FFmpeg/tool error details, keeping diagnostic messages compact and predictable.
- Fixed glossary auditing of valid WebVTT NOTE/REGION metadata blocks that use a tab after the reserved keyword.
- Added regression tests for both subprocess wrappers and the tab-separated NOTE case.
- Re-ran the packaged media-analysis CLI against a generated 5-second MP4: FFprobe identified H.264/AAC, FFmpeg reported audio levels, scene analysis completed, and Tesseract recovered `HELLO WORLD` from all 3 sampled frames. No upload or source modification occurred.
- CI run `52126403594` passed on Python 3.11/3.12/3.13. Package: 6 Skills, 12 scripts, 20 ZIP entries; built ZIP 83,447 bytes. Artifact `17982733115` is 82,340 bytes (SHA-256 `c121971bc1b195e4ac9e098505e4cbecfb1e773c7b7b5fc4e6ee288aee4eeceb`).
- These checks do not prove ASR accuracy, Faster-Whisper runtime availability, or Agensi end-to-end compatibility.

## 2026-12-27 — Deep review validation fixes

- Rejected non-finite `--max-duration` values before media processing; added a regression test for NaN.
- Made glossary QA fail on empty translated cues even when no required glossary term happens to occur in the corresponding source cue.
- Tightened WebVTT signature validation across localization, glossary audit, structural QA, style inspection and collision repair. The parser now requires the exact `WEBVTT` header token (with only the permitted header whitespace/text form) and rejects malformed prefix strings.
- Added regression coverage for all five WebVTT parser entry points, plus empty-translation and NaN-duration cases.
- Final CI run `52125354789` passed on Python 3.11/3.12/3.13. The pack contains 6 Skills, 12 scripts and 20 ZIP entries; built archive 83,452 bytes. Artifact `17982107600` is 82,346 bytes (SHA-256 `e9bfba9b41a5e955978e42d0b876d94cb60bf8609388f4c100c7c2ef510f48f8`).
- These checks do not substitute for real Faster-Whisper inference, human-labelled accuracy evaluation, or a live Agensi end-to-end test.

## 2026-12-27 — Per-cue word probability reporting (A32, partial local)

- Extended the local Faster-Whisper pipeline to preserve native per-word `probability` values and report each cue's mean/min only when every word in that cue has a valid numeric probability in `[0,1]`.
- Missing/invalid values and segment-level fallback cues stay unavailable; the report explicitly sets `calibrated: false`. Scores are not correctness percentages, are not used to drop cues, and do not borrow language-detection probability.
- Added tests for per-cue aggregation, invalid/missing score handling, segment fallback, report metadata and numeric scalar conversion.
- CI PR run `52121980613` passed 174 tests plus 14 subtests on Python 3.11/3.12/3.13; package validation passed with 6 Skills, 12 scripts and 20 ZIP entries (82,920-byte built archive; artifact `17981316750`, 81,810 bytes, SHA-256 `0411fe41b9ce6d0e0a9f18564408c82dddcb6c4dcc0447dd84cfec2b87fb6db7`). `media_pipeline.py` is 19,989 bytes, below the enforced 20,000-byte limit.
- Real Faster-Whisper inference and calibration against human-labelled multilingual audio remain release gates.

## 2026-12-27 — Multi-engine ASR output comparison (A31, partial local)

- Added `subtitle_engine_compare.py` to compare two existing SRT/WebVTT outputs without executing, installing, downloading, or transferring media to an engine.
- Uses bounded temporal-overlap components to report literal text agreement/disagreement, unmatched cues, split/merged segmentation, timing deltas, transcript SHA-256 and optional user-supplied engine/run metadata including elapsed time, memory and CPU fields.
- Added 13 tests covering SRT/VTT, overlap matching, split/merge, unmatched semantics, interval selection, metadata, tolerance, output safety, malformed input, pair-check bounds and report-detail bounds.
- The comparison is heuristic. It does not measure WER/CER or semantic correctness, prove omitted dialogue, independently verify user-supplied metrics, or select a winner. Two permitted engines must still be run separately on a user-approved difficult segment in the actual target environment.
- CI run `52104803265` passed 171 tests plus 14 subtests on Python 3.11/3.12/3.13; package validation passed with 6 Skills, 12 scripts and 20 ZIP entries (82,834-byte built archive; artifact `17973857934`, 81,722 bytes, SHA-256 `16c5c2e2012122700dec2c264781e1bba48bda6d95bf14df256f3bd5be860e30`).

## 2026-12-27 — User preference profiles (A30, local foundation)

- Added an explicit user-managed JSON preference profile with typed subtitle/localization preferences, schema version and monotonically increasing revision.
- Added default settings and per-project overrides, validate/resolve/set/reset CLI commands, duplicate-key rejection, 1 MB/500-project limits, and versioned no-overwrite output.
- Connected both primary/localization Skills to optional user-selected profiles only; direct request instructions win and no automatic profile search, saving, or application occurs.
- Added the preferences script to the Agensi package and regression tests for lifecycle, validation, revision history, project isolation, symlinks, and package inclusion.
- Profile settings are only applied where the selected localization/QA/style tool supports them. Real Agensi execution and end-user workflow compatibility remain unverified.
- CI PR run `52103519419` passed 158 tests plus 14 subtests on Python 3.11/3.12/3.13; package validation passed with 6 Skills, 11 scripts and 19 ZIP entries (76,492-byte built archive; artifact `17973638325`, uploaded SHA-256 `2fc8f072258c32553de35fc5038b78a3a941baee4cee8199cefadd81b038aee1`).


## 2026-12-27 — Translation version comparison (A26)

- Added a local `compare` command to the subtitle localization script for two SRT/WebVTT candidates against the source.
- Reports literal cue-text differences, cue-count gaps, source-relative time deltas, labels and source/version SHA-256 fingerprints; expanded details and text previews are bounded.
- Added regression coverage for different translations, missing/extra cues, timing tolerance, mixed SRT/WebVTT inputs, CLI report writing, overwrite protection and invalid arguments.
- The script does not judge semantic accuracy or rank a winner; positional alignment can drift after inserted/deleted cues and requires contextual human review.
- CI PR run `52102619277` passed 149 tests plus seven subtests on Python 3.11, 3.12 and 3.13; the 18-entry package passed ZIP/manifest checks (72,276-byte archive; artifact `17973231940`, SHA-256 `870c2a50de494ebf742c60e1fc70d39d3df6188b3ad5f31db42c2138e4ac1282`).

## 2026-12-27 — Capability ledger and consistency/security hardening

- Added `CAPABILITY_STATUS.md` as the canonical status and acceptance ledger for all 16 core and 38 supplementary approved capabilities. It distinguishes partial local foundations, planned work, exclusions and Agensi verification gates.
- Linked the capability ledger from the product requirements, README, project context, architecture and roadmap; aligned roadmap checkboxes with the current primary Skill and support-script behavior.
- Hardened A23/A24 stores so a newly written JSON file cannot exceed the reader's 2 MB limit; made missing legacy character status consistently resolve as candidate.
- Corrected WebVTT metadata recognition so valid cue identifiers such as `NOTEBOOK`, `STYLEGUIDE` and `REGION_NAME` are not mistaken for NOTE/STYLE/REGION blocks. Exact reserved identifiers are treated as cues when a timing line is present; regression tests cover both exact names and prefixes.
- Added safe cue-count limits and symlink checks to subtitle parsing/localization paths; documented CJK exact-substring matching rather than implying linguistic word-boundary detection.
- Hardened the Skill pack builder against symlinked sources/outputs and verified every ZIP entry's SHA-256 against `MANIFEST.sha256`.
- Changed media-tool subprocess capture to disk-backed temporary files with combined stdout+stderr output limits; documented that Faster-Whisper inference itself has no internal hard timeout.
- Added regression coverage for legacy status defaults, oversize database writes, reserved-prefix WebVTT cues, CJK matching, symlinks, archive tampering and bounded subprocess output.
- CI verification: PR run `52099409071` on `b660e291cfce9aa6901756d60a46ff95fae93e70` passed 143 tests plus four parameterized subtests on Python 3.11, 3.12 and 3.13. The package contains 6 Skills, 10 scripts and 18 ZIP entries (70,744 bytes); artifact `17971744358` uploaded successfully (69,763 bytes; SHA-256 `22934bdfd25b115c8f5d567cc2668770b0b17be56a59a5367205a6b8fd6a11b7`). Script sizes are 15,317; 19,710; 15,411; 8,466; 19,939; 18,046; 19,292; 17,923; 11,452; and 16,908 bytes. Exact/prefix reserved WebVTT IDs, combined stdout/stderr limits, and per-entry manifest checks passed. This does not verify real ASR accuracy or Agensi runtime compatibility.

## 2026-12-27 — Human-reviewed series character database (A24)
- Added portable `subtitle_character_store.py` for character-database initialization, validation, candidate insertion, record updates, review-state changes, and exact name resolution.
- Added stable character IDs, per-language canonical names and aliases, broad character kind, user-provided description/notes, and candidate/approved/rejected states.
- New characters always start as candidates; a separate explicit review-state change is required for approval.
- Approved names/aliases must be unambiguous per language; candidate matches require review and rejected records are ignored.
- Resolution uses exact names after Unicode NFKC normalization and case folding; no fuzzy matching is performed.
- All changes write new files, reject symlinks and refuse overwrite.
- Updated the primary and localization Skills to use approved records as manual references only; no visual identification, diarization or voice/character association is implied.
- Added lifecycle, ambiguity, locale, Unicode, resolution and file-safety regression tests.

## 2026-12-27 — Series glossary lifecycle and approved terminology (A23)
- Added portable `subtitle_glossary_store.py` for glossary initialization, validation, candidate-term addition, and explicit status changes.
- Added stable entry IDs, series/source/target language metadata, categories, canonical source/target terms, source aliases, acceptable target aliases, matching flags, required-term flags, and review notes.
- New entries are always candidates; an explicit separate `set-status` action is required before a term becomes approved.
- Every mutation writes a new file version, refuses source overwrite and existing destination paths, and rejects symlinks.
- Extended `subtitle_glossary.py` to audit the series-glossary schema, use only approved entries, and accept source/target aliases.
- Added tests for aliases, approved-only behavior, missing canonical target, language mismatch, lifecycle and safe file handling.
- Persistent series continuity depends on explicitly retaining and reusing the project JSON file; no automatic Agensi memory is assumed.

## 2026-12-27 — Subtitle style preservation and WebVTT profiles (A22)
- Added standalone `subtitle_style.py` for read-only inspection of SRT/WebVTT style metadata and allowlisted WebVTT presentation profiles.
- Added `standard`, `high-contrast`, and `compact` profiles using WebVTT STYLE rules for color, background, font family/size/weight/style and text shadow.
- Added default line/position/size/alignment cue settings only when those settings are absent; existing cue settings are not overwritten.
- Preserved custom STYLE/REGION/NOTE blocks, header metadata, cue identifiers and inline markup; repeated application replaces only the previous SubtitleCraft-managed profile block.
- SRT inline markup remains preserved, but standard SRT cannot embed global font/color/position styles.
- Added regression coverage for inspection, profile idempotency, WebVTT metadata retention, translation/collision round-trips, SRT limitations, and safe output handling.
- Actual player rendering and font availability remain unverified.

## 2026-12-27 — Conservative subtitle collision repair (A20)
- Added standalone standard-library SRT/WebVTT collision audit and repair commands; audit is read-only and resolve writes a new copy.
- The default repair trims conflicting earlier cue ends only when all affected cues retain the configured minimum duration; otherwise it preserves and reports the conflict.
- Forward shifts are disabled by default and require the explicit `--allow-shift` option because they can reduce audio synchronization.
- The tool preserves source text, cue ordering, WebVTT identifiers/settings and NOTE/STYLE/REGION blocks, and writes a new output file without overwriting the input.
- Added bounded input/cue/concurrent-cue limits and regression tests for safe trimming, partial results, explicit shifting, chronology, metadata preservation, and output safety.
- Intentional simultaneous dialogue and actual source-audio synchronization still require review.

## 2026-12-27 — RTL-aware subtitle QA foundation
- Added dependency-free Unicode bidirectional profiling to subtitle audits: per-cue base direction, mixed-direction content, and RTL/LTR/numeric character counts.
- Added aggregate RTL/LTR/mixed/neutral cue counts to audit JSON.
- Preserved original subtitle characters; no manual reversal, automatic bidi-control insertion, language detection, or player-rendering claim is made.
- Added regression coverage for Persian, mixed Persian/Latin/digits, numeric-only cues, audit summaries, and Unicode round-trip preservation.
- Actual visual RTL rendering in target subtitle players remains unverified.

## 2026-12-26 — Word-timed subtitle cue segmentation (A19)

- Added genuine Faster-Whisper word timestamps to the local pipeline and segmented cues using sentence endings, inter-word pauses, maximum cue duration, line count, CPL, and optional locale-specific CPS.
- Added safe fallback to actual segment timestamps when word alignment is unavailable or invalid; the processing report records word-timed segments and fallback counts.
- Added regression coverage for timestamp preservation, sentence boundaries, word-boundary line wrapping, fallback behavior, and multi-chunk partial output.
- Enforced a conservative 20,000-byte maximum for every packaged standalone script; `media_pipeline.py` is 19,902 bytes.
- GitHub Actions run 52004777952 passed 70 tests and package validation on Python 3.11, 3.12, and 3.13. The pack contains 6 Skills, 6 scripts, and 14 ZIP entries; the ZIP is 45,705 bytes.
- Real Faster-Whisper inference and Agensi execution remain unverified.

## 2026-12-26 — Offline audio/visual analysis and OCR stage

- Added standalone `scripts/media_analysis.py` for FFprobe media inspection, FFmpeg audio-level and silence statistics, scene-change candidate timestamps, and optional sampled-frame Tesseract OCR.
- OCR checks installed language data (for example `eng+jpn+fas`) and never downloads it. Frames are removed after OCR by default; `--keep-frames` explicitly retains timestamp-indexed samples for a runtime that can inspect them.
- Added limits on analysis duration, frame count, scene candidates, command timeouts, output size and local-file protocol; subprocess execution is shell-free and the source media is never modified.
- Added 14 focused regression tests. Local integration smoke test with real FFmpeg and Tesseract detected audio/video streams, produced audio statistics and scene candidates, and extracted the test overlay `HELLO WORLD`; source media remained intact.
- Not implemented by this stage: speaker diarization, speech/music/effect separation, semantic scene understanding, visible-character identification, and voice-to-character matching. Agensi execution remains unverified.

## 2026-12-26 — Local video-to-subtitle pipeline foundation

- Added standalone `scripts/media_pipeline.py`: local FFprobe inspection, FFmpeg mono/16 kHz audio chunk extraction, overlap-aware chunk handling, and Faster-Whisper CPU/int8 transcription from an existing local CTranslate2 model.
- The loader requires local model assets and `local_files_only=True`; no dependency install, model download, online fallback, paid service, or media upload is performed.
- Added SRT/WebVTT rendering, per-chunk language metadata, partial-failure reports, unique output workspaces, and no-overwrite file creation.
- Added focused tests for local-file safety, shell-free subprocesses, model/offline gates, chunking, timestamps, reconciliation, and success/partial/failure output paths.
- Local verification: pipeline tests and compilation passed. Real FFmpeg/Whisper inference and Agensi runtime execution are not yet verified.

## 2026-12-26 — Primary Anime-Subtitle workflow entry point

- Added `skills/anime-subtitle/SKILL.md` as the single user-facing entry point for video-to-subtitle requests, with capability preflight, local/native processing gates, consent boundaries, QA and delivery reporting.
- The Skill explicitly states that the current package still lacks a verified Agensi video-ingestion, audio-extraction and speech-to-text pipeline; it must stop rather than invent subtitles when no supported route exists.
- Updated package tests to require the primary Skill. GitHub Actions run 51995182480 passed all 40 tests on Python 3.11, 3.12 and 3.13; the 12-entry, 32,495-byte ZIP passed CRC and manifest checks.

## 2026-12-26 — Offline Agensi runtime capability probe

- Added an offline, read-only diagnostic Skill and standalone Python script to report local Python, subprocess, temporary write, FFmpeg/FFprobe, ASR-package discovery, and optional explicitly selected media metadata.
- Media inspection restricts FFprobe to the local file protocol; the probe does not use network, install packages, download model weights, upload media, invoke paid Agensi tools, read environment-variable values, or modify source media.
- Added 10 automated tests covering command safety, media metadata, missing paths, temporary write handling, privacy flags and JSON output; expanded the package to five Skills and four scripts.
- Verification: GitHub Actions run 51994237827 passed **40 tests** and package validation on Python 3.11, 3.12 and 3.13. The 11-entry ZIP measured 28,851 bytes and passed CRC validation.
- Not verified: execution of this diagnostic inside a real Agensi-connected agent.

## 2026-12-26 — Agensi runtime capability probe

- Added an offline, read-only diagnostic Skill and standalone Python script to report local Python, subprocess, temporary write, FFmpeg/FFprobe, ASR-package discovery, and optional explicitly selected media metadata.
- The diagnostic does not use the network, install dependencies, download model weights, upload media, invoke paid Agensi tools, read environment-variable values, or modify source media.
- Added automated tests for command safety, media metadata, missing paths, temporary write handling, privacy flags, and package inclusion.
- The live check has not yet been run in a real Agensi-connected agent.

# Changelog

All entries describe changes that have been committed and inspected. Test status is stated explicitly.

## 2026-12-26 — Creator eligibility and IP terms
- Rechecked the current Agensi Terms of Service and Creator documentation.
- Recorded the 18+ eligibility/legal-capacity requirement and the non-exclusive worldwide distribution licence that applies when a creator lists a skill.
- Release/payout compliance must be confirmed before any marketplace submission; do not falsify age or account details.

## 2026-12-26 — Agensi package builder
- Added a deterministic ZIP builder that includes only the selected product files and checks SKILL.md frontmatter, unique Skill names, per-script size, archive paths, ZIP CRC, SHA-256 manifest, and the 50 MB ceiling.
- Added five package-builder tests and made the CI workflow build/verify the ZIP on every Python matrix job.
- Pinned CI to Ubuntu 24.04 and corrected an escaped Python-version input discovered in the first workflow run. Verification: the corrected workflow passed all 30 tests and package build on Python 3.11, 3.12, and 3.13 (run 51988700816). Each ZIP contained 9 files and measured 23,896 bytes with CRC validation passed.

## 2026-12-26 — Glossary integrity prototype
- Added a fourth Agensi skill for glossary consistency and source/translation timing integrity.
- Added a standalone standard-library auditor for SRT/WebVTT, required terminology checks, cue-count comparison, and exact timestamp comparison.
- Added six unit tests for successful matches, missing terms, timing/count mismatches, whole-word behavior, invalid schemas, and target-language mismatch.
- Verification: compileall completed; GitHub Actions passed all 25 tests on Python 3.11, 3.12, and 3.13 (run 51988173132).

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


## 2027-01-01 — Paid-provider route removal and manual speaker map

- Removed all paid/hosted ASR adapters, tool quote/run/poll instructions and third-party media-transfer workflows from the buyer-facing Skill.
- Kept Agensi marketplace tool descriptions only as platform research; the buyer package does not attach or call them.
- Added a standalone manual per-recording speaker-to-character mapping file workflow, requiring cue/frame evidence and explicit human approval against an approved A24 character record. It does not diarize audio or identify characters automatically.
- Reclassified diarization, audio emotion/delivery and vocal-event detection as planned/unavailable in the zero-cost package.


## 2027-01-01 — FFmpeg demuxer isolation and nested-playlist hardening

- Added explicit media/subtitle demuxer allowlists to FFprobe and all FFmpeg media-input commands.
- Validated burn/preview subtitle files and blocked nested HLS/concat/DASH, remote and `file://` references from the subtitle filter.
- Added integration coverage for an HLS playlist that points to an unselected local media file and a dedicated CI job with FFmpeg installed.
- Made project character-database byte/record caps explicitly disableable without disabling schema, path, symlink or relationship-approval validation.

## 2027-01-01 — Optional offline audio-event and visual presence review

- Added a local YAMNet-compatible TFLite audio-event scorer for candidate music/speech/singing and vocal-event windows. The model and class map must already exist locally; output scores are uncalibrated and not anime-domain validated.
- Added a local single-class YOLOX-s ONNX generic character-presence and cue-midpoint frame review tool. Only local ONNX providers are allowed; it does not identify character names, perform diarization or measure lip sync.
- Applied FFmpeg/FFprobe file-protocol and demuxer allowlists; frame/audio extraction keeps media local and bounded by explicit caps.
- Expanded the package from 21 to 23 standalone scripts and added model-mocked tests. These features remain partial local foundations pending anime-domain evaluation and live Agent validation.


## 2027-01-01 — Generic local audio events and visual presence

- Added `media_event_detect.py` using a selected local YAMNet-compatible TFLite model and matching class map to score generic AudioSet event windows.
- Added `media_visual_review.py` using a selected local single-class YOLOX-s ONNX model to propose generic character-presence boxes and cue-midpoint frame evidence.
- Restricted ONNX execution providers to local providers and FFmpeg/FFprobe media inputs to approved demuxers; added sampling/memory and extraction-duration safeguards.
- The models/weights are not bundled, installed, downloaded or uploaded. These outputs are uncalibrated candidates and not anime-domain accuracy, diarization, identity recognition, source separation or lip-sync claims.

## 2027-01-01 — Offline local speaker diarization foundation

- Added `media_diarize.py`, an opt-in runner for an explicitly selected local pyannote pipeline directory.
- Enabled Hugging Face/Transformers offline flags before import; no token, model download, package installation or hosted inference is used.
- Preserved overlapping speaker turns, normalized recording-local IDs and added duration/symlink/output safety checks.
- Added mocked tests for local-only behavior and diarization interval handling. Anime-domain diarization accuracy remains unvalidated.
