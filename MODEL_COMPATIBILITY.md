# Optional local model compatibility guide

Last reviewed: 2026-12-31

SubtitleCraft's core path remains local-first and does not download packages, model weights, or upload user media. Optional models are never auto-installed or silently fetched. The connected Agent must report whether the package, exact model assets, accelerator backend, runtime permission, and output path are available. A package being importable is not proof that its weights exist or inference works.

## Baseline transcription

**Faster-Whisper + CTranslate2** is the implemented local ASR path. The pipeline defaults to `device=auto` and `compute_type=auto`, with explicit CPU/CUDA/MPS and compute-type overrides where the installed CTranslate2 build supports them. CPU thread sizing is delegated to the runtime by default. Model loading is local-only; the chosen model directory must already contain the required assets. A live model-load and reference-audio inference test is still a separate release gate.

## Optional capabilities

| Capability | Candidate | What it can establish | Important constraints |
|---|---|---|---|
| Speaker diarization | [pyannote speaker-diarization-community-1](https://huggingface.co/pyannote/speaker-diarization-community-1) | Speaker turns and overlap-aware time regions | Model access is gated by accepted conditions and an HF token for initial acquisition; model card lists CC BY 4.0. Once model files are explicitly acquired, the model can run locally/offline. It does not identify anime character names. |
| Speech enhancement / denoising | [DeepFilterNet](https://github.com/Rikorose/DeepFilterNet) | Speech-focused noise suppression | Reference path operates on 48 kHz audio. Requires its runtime/model or a separately installed binary. Enhancement can alter speech; compare against original and keep it opt-in. It is not source separation. |
| Generic sound-event classification | [YAMNet](https://www.tensorflow.org/hub/tutorials/yamnet) | Broad AudioSet event labels (521 classes) | Requires TensorFlow or a compatible TFLite route and model weights. Generic event labels do not guarantee anime-specific music/effect semantics or reliable speech/music separation. |
| Music / vocal source separation | [Demucs](https://github.com/facebookresearch/demucs) | Separates vocal/instrumental stems for supported audio | The upstream repository is archived/read-only and no longer maintained. It requires its own model weights and framework dependencies; it is not an automatic baseline dependency. |
| Visible anime-character presence | [anime-character-detector](https://github.com/ksasao/anime-character-detector) | Detects a generic `character` class in frames | Its published model is a single-class detector, not character identity recognition. ONNX Runtime and the exact model file are required. Apache-2.0 is declared by that repository. |
| OCR | Tesseract | Reads text visible in sampled frames when language data is installed | Current implementation samples frames and reports the observed analysis window. It does not track animated text continuously or prove that OCR text is dialogue. |

## Integration rules

1. The probe may discover optional packages without importing or initializing them. It never scans unrelated model caches or reads access tokens.
2. A selected local model path must be explicitly supplied by the user and inspected only at that path. Missing weights mean unavailable; never download automatically.
3. Before enabling an optional model, verify its licence, model-card terms, redistribution rights, runtime compatibility and exact model checksum. Do not bundle gated weights or credentials.
4. Do not send media to a hosted provider. Remote processing is excluded from this product; if local ASR and included native capabilities are unavailable, report the step as unavailable.
5. Keep optional processing opt-in and preserve the original audio/video. Where practical, run the enhanced/separated path alongside the original and expose differences for review.
6. Never infer character identity from generic person/character detection, OCR, voice tone or diarization alone. Identity matching needs episode/series-specific visual evidence and human review.
7. Report capability status as `available (basic check)`, `unavailable`, or `not tested`. Model quality, runtime fit and accuracy remain unverified until representative tests pass.

## Release boundary

The listed optional candidates are compatibility research, not implemented features in this repository. Diarization, sound-event classification, source separation, character identification and voice-to-character matching must remain marked partial/planned until adapters, model handling, licence review, representative evaluation data and live-Agent tests are complete.


## Implemented lightweight denoising option

The local media_enhance.py utility exposes FFmpeg's built-in afftdn FFT noise-reduction filter and writes a new 16 kHz mono WAV file. It requires the user-selected FFmpeg binary and does not require model weights. This is a classical signal-processing filter, not DeepFilterNet, neural speech enhancement, source separation or music removal. Strong settings can suppress consonants or damage dialogue. Keep it optional, compare its result against the original and do not claim improved transcript accuracy without representative evaluation.


## CTranslate2 hardware behavior checked 2026-12-31

- `device="auto"` selects CUDA when a compatible GPU is available in a CUDA-enabled build, otherwise CPU. It does not choose MPS automatically.
- Apple Silicon MPS is experimental and must be requested explicitly with `device="mps"`.
- AMD RDNA2/RDNA3 ROCm builds expose their GPU through `device="cuda"`.
- Prebuilt CPU binaries support x86-64 (SSE 4.1+) and AArch64/ARM64 and select available CPU ISA/backend at runtime.
- `compute_type="auto"` selects a type supported by the active backend. An explicit unsupported device/build fails; auto-detection is not a guarantee of inference success, free memory, or OOM fallback.
- Buyers still need a compatible installed CTranslate2 build, drivers/runtime and a model that fits the connected Agent host.

Sources: [Whisper API](https://opennmt.net/CTranslate2/python/ctranslate2.models.Whisper.html), [hardware support](https://opennmt.net/CTranslate2/hardware_support.html), [installation](https://opennmt.net/CTranslate2/installation/), [performance](https://opennmt.net/CTranslate2/performance.html).


## Normalized transcript conversion

`transcript_to_subtitle.py` is model-independent. It accepts the internal `subtitlecraft.transcript.v1` JSON schema and exports SRT/WebVTT using supplied segment timestamps. It does not transcribe audio or infer missing times. Raw audio ASR remains local-only in this zero-cost build and requires an already-installed compatible model/runtime; no model weights or paid API are bundled.