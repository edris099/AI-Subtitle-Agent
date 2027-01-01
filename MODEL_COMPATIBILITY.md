# Optional local model compatibility guide

Last reviewed: 2027-01-01

SubtitleCraft uses adaptive capability routing. The primary Skill can use a native agent media model, the optional local CTranslate2 adapter, or a connected external provider when it is available and the user permits that route. This guide covers local model compatibility and optional research candidates; it does not make local processing mandatory. No package or model is auto-installed or silently downloaded. Any external media transfer or paid provider must be disclosed and approved before use. The connected Agent must report whether the package, exact model assets, accelerator backend, runtime permission, and output path are available. A package being importable is not proof that its weights exist or inference works.

## Baseline transcription

**Faster-Whisper + CTranslate2** is the implemented local ASR path. The pipeline defaults to `device=auto` and `compute_type=auto`. Its CLI exposes explicit `--device cpu|cuda|mps` selection; compute type remains automatically selected by the installed CTranslate2 backend and is not exposed as a CLI override. CPU thread sizing is delegated to the runtime by default. Model loading is local-only; the chosen model directory must already contain the required assets. A live model-load and reference-audio inference test is still a separate release gate.

## Optional capabilities

| Capability | Candidate | What it can establish | Important constraints |
|---|---|---|---|
| Speaker diarization | [pyannote speaker-diarization-community-1](https://huggingface.co/pyannote/speaker-diarization-community-1) | Speaker turns and overlap-aware time regions | Model access is gated by accepted conditions and an HF token for initial acquisition; model card lists CC BY 4.0. Once model files are explicitly acquired, the model can run locally/offline. It does not identify anime character names. |
| Speech enhancement / denoising | [DeepFilterNet](https://github.com/Rikorose/DeepFilterNet) | Speech-focused noise suppression | Reference path operates on 48 kHz audio. Requires its runtime/model or a separately installed binary. Enhancement can alter speech; compare against original and keep it opt-in. It is not source separation. |
| Generic sound-event scoring | YAMNet-compatible TFLite model via `media_event_detect.py` | Partial local adapter scores generic AudioSet event classes on overlapping mono 16 kHz windows and reports timestamped candidate labels. | Explicit existing model and indexed class-map CSV; NumPy, FFmpeg and TFLite runtime must already exist. No download/install. Scores are uncalibrated and do not distinguish foreground/background music or separate sources. Review model/label licence and provenance. |
| Music / vocal source separation | [Demucs](https://github.com/facebookresearch/demucs) | Separates vocal/instrumental stems for supported audio | The upstream repository is archived/read-only and no longer maintained. It requires its own model weights and framework dependencies; it is not an automatic baseline dependency. |
| Generic visible-character presence | YOLOX-s single-class ONNX detector via `media_visual_review.py` | Partial local adapter produces generic character bounding-box candidates on selected frames/cue midpoints. | Explicit existing ONNX model; ONNX Runtime, NumPy, OpenCV, FFmpeg/FFprobe must already exist. No download/install. One generic class only; not identity recognition, voice association or lip-sync. Review model/weight licence and provenance. |
| Offline speaker diarization | [pyannote.audio](https://github.com/pyannote/pyannote-audio) local pipeline via `media_diarize.py` | Partial local adapter returns recording-scoped speaker turns and preserves overlapping intervals. | Requires an explicitly selected existing local pipeline directory, accepted model terms and pre-installed pyannote.audio/PyTorch. The adapter forces offline mode, disables implicit tokens/telemetry during inference and restores the environment; it does not transcribe words or identify characters. No model weights are bundled or acquired. Anime-domain accuracy is untested. |
| Speech / music / effects separation | [BandIt v2 `v2-multi`](https://github.com/kwatcharasupat/bandit-v2) through [bandit-infer](https://github.com/openmirlab/bandit-infer) and `media_source_separate.py` | Partial local adapter returns three estimated 48 kHz stems from the official multi checkpoint. | Requires pre-installed `bandit-infer`/PyTorch, FFmpeg/FFprobe and the exact local `checkpoint-multi.ckpt` (446,680,129 bytes) with official SHA-256 `abcfccf65446752a057f4a302c941479a54b7560ebf8d7bca039d2ea98e64cfc`. The adapter passes a direct checkpoint path and checksum; it never invokes the automatic download/cache path. Weights are CC BY-SA 4.0; retain attribution and comply with share-alike. Do not bundle weights. Native rate 48 kHz; no anime-domain quality test yet. |
| OCR | Tesseract | Reads text visible in sampled frames when language data is installed | Current implementation samples frames and reports the observed analysis window. It does not track animated text continuously or prove that OCR text is dialogue. |

**BandIt v2 attribution and licence:** `v2-multi` is based on the work by Karn N. Watcharasupat, Chih-Wei Wu and Iroro Orife, *Remastering Divide and Remaster: A Cinematic Audio Source Separation Dataset with Multilingual Support* (Zenodo record 12701995; DOI 10.5281/zenodo.12701995). The checkpoint weights are CC BY-SA 4.0; the inference code and `bandit-infer` wrapper are Apache-2.0. This product does not bundle or rehost those weights. Users must obtain the official checkpoint separately, preserve attribution and follow the applicable share-alike terms when distributing adaptations. Official sources: [BandIt v2](https://github.com/kwatcharasupat/bandit-v2), [bandit-infer](https://github.com/openmirlab/bandit-infer), [Zenodo weights](https://zenodo.org/records/12701995).

## Integration rules

1. The probe may discover optional packages without importing or initializing them. It never scans unrelated model caches or reads access tokens.
2. A selected local model path must be explicitly supplied by the user and inspected only at that path. Missing weights mean unavailable; never download automatically.
3. Before enabling an optional model, verify its licence, model-card terms, redistribution rights, runtime compatibility and exact model checksum. Do not bundle gated weights or credentials.
4. An external provider is a separate, optional route. Before using one, disclose the provider, destination, data transfer, known retention/privacy terms, and exact current quote; obtain the user's required approval. A declined paid route must not trigger a different paid provider. Preserve local processing as an alternative when it is available and selected.
5. Keep optional processing opt-in and preserve the original audio/video. Where practical, run the enhanced/separated path alongside the original and expose differences for review.
6. Never infer character identity from generic person/character detection, OCR, voice tone or diarization alone. Identity matching needs episode/series-specific visual evidence and human review.
7. Report capability status as `available (basic check)`, `unavailable`, or `not tested`. Model quality, runtime fit and accuracy remain unverified until representative tests pass.

## Release boundary

The YAMNet-compatible event scorer, YOLOX-s generic character-presence reviewer, BandIt v2 source separator and offline pyannote diarizer have optional local adapters. All require exact user-selected existing model assets and compatible pre-installed runtimes; none bundles or downloads weights. A11 remains generic event candidate scoring (not background-music isolation); A12 is partial separation with no anime-domain validation; C03/A08 diarization returns speaker turns but does not transcribe words or identify characters; A14 is generic character presence only. `subtitle_coverage_audit.py` is temporal-only and `subtitle_visibility_map.py` is human-entered evidence, not automatic recognition. Verify model access terms, licences, attribution/share-alike obligations, provenance and checksums; do not bundle model weights.


## Implemented lightweight denoising option

The local media_enhance.py utility exposes FFmpeg's built-in afftdn FFT noise-reduction filter and writes a new 16 kHz mono WAV file. It requires the user-selected FFmpeg binary and does not require model weights. This is a classical signal-processing filter, not DeepFilterNet, neural speech enhancement, source separation or music removal. Strong settings can suppress consonants or damage dialogue. Keep it optional, compare its result against the original and do not claim improved transcript accuracy without representative evaluation.


## CTranslate2 hardware behavior checked 2027-01-01

- `device="auto"` selects CUDA when a compatible GPU is available in a CUDA-enabled build, otherwise CPU. It does not choose MPS automatically.
- Apple Silicon MPS is experimental and must be requested explicitly with `device="mps"`.
- AMD RDNA2/RDNA3 ROCm builds expose their GPU through `device="cuda"`.
- Prebuilt CPU binaries support x86-64 (SSE 4.1+) and AArch64/ARM64 and select available CPU ISA/backend at runtime.
- `compute_type="auto"` selects a type supported by the active backend. An explicit unsupported device/build fails; auto-detection is not a guarantee of inference success, free memory, or OOM fallback.
- Buyers still need a compatible installed CTranslate2 build, drivers/runtime and a model that fits the connected Agent host.

Sources: [Whisper API](https://opennmt.net/CTranslate2/python/ctranslate2.models.Whisper.html), [hardware support](https://opennmt.net/CTranslate2/hardware_support.html), [installation](https://opennmt.net/CTranslate2/installation/), [performance](https://opennmt.net/CTranslate2/performance.html).


## Release 0.2.1 local workflow additions

The standalone batch, project-context, job-report, range-reprocessing, human-edit, delivery and normalized-transcript conversion scripts are file workflow utilities, not speech models. They do not change the local ASR model's accuracy or add diarization, sound-event recognition, character identity, or semantic translation. The normalized transcript converter accepts only the internal `subtitlecraft.transcript.v1` schema; provider-specific responses must be mapped from actual returned fields before conversion.
