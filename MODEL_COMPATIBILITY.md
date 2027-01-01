# Optional local model compatibility guide

Last reviewed: 2027-01-01

SubtitleCraft uses adaptive capability routing. The primary Skill can use a native agent media model, the optional local CTranslate2 adapter, or a connected external provider when it is available and the user permits that route. This guide covers local model compatibility and optional research candidates; it does not make local processing mandatory. No package or model is auto-installed or silently downloaded. Any external media transfer or paid provider must be disclosed and approved before use. The connected Agent must report whether the package, exact model assets, accelerator backend, runtime permission, and output path are available. A package being importable is not proof that its weights exist or inference works.

## Baseline transcription

**Faster-Whisper + CTranslate2** is the implemented local ASR path. The pipeline defaults to `device=auto` and `compute_type=auto`, with explicit CPU/CUDA/MPS device overrides where the installed CTranslate2 build supports them. The script does not expose a compute-type CLI override; CTranslate2 selects `compute_type=auto` internally. CPU thread sizing is delegated to the runtime by default. Model loading is local-only; the chosen model directory must already contain the required assets. A live model-load and reference-audio inference test is still a separate release gate.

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
4. An external provider is a separate, optional route. Before using one, disclose the provider, destination, data transfer, known retention/privacy terms, and exact current quote; obtain the user's required approval. A declined paid route must not trigger a different paid provider. Preserve local processing as an alternative when it is available and selected.
5. Keep optional processing opt-in and preserve the original audio/video. Where practical, run the enhanced/separated path alongside the original and expose differences for review.
6. Never infer character identity from generic person/character detection, OCR, voice tone or diarization alone. Identity matching needs episode/series-specific visual evidence and human review.
7. Report capability status as `available (basic check)`, `unavailable`, or `not tested`. Model quality, runtime fit and accuracy remain unverified until representative tests pass.

## Release boundary

The listed model candidates are compatibility research, not implemented features in this repository. Diarization, sound-event classification, source separation, character identification and voice-to-character matching must remain marked partial/planned until adapters, model handling, licence review, representative evaluation data and live-Agent tests are complete.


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


## Optional local music-stem separation — Demucs

The buyer package includes `scripts/media_separate.py`. It requires an already installed Demucs/PyTorch runtime and a user-selected local model repository containing trusted `.th` or `.yaml` files. The wrapper calls Demucs `list_models(repo)` and `Separator(repo=repo)` using that exact local repository; if the requested model is absent, the operation fails before constructing a separator. It does not use a remote model repository or download weights. `--mode vocals` writes a vocals stem and the sum of the remaining stems as accompaniment; `--mode all` exports every model stem.

This is music source separation, not reliable anime dialogue extraction, sound-effect separation, speaker diarization or character identification. The vocals stem can include singing, dialogue leakage and artifacts. PyTorch checkpoints are executable model artifacts; only use trusted local weights. CUDA/CPU memory and processing time depend on the selected model and host; no universal runtime or quality guarantee is made. Upstream technical references: [Demucs README](https://github.com/facebookresearch/demucs) and [Demucs API](https://github.com/facebookresearch/demucs/blob/main/demucs/api.py).


## Speaker-to-character association is not a model

`subtitle_speaker_map.py` is a human-review data workflow. It accepts speaker labels from a diarization-capable route (local or connected provider) and records candidate associations with approved A24 character IDs and explicit cue/frame evidence. A human approves or rejects each mapping. It does not recognize voices, identify faces, infer characters or improve diarization accuracy. Provider confidence scores remain uncalibrated and are not compared between providers.


## Implemented local evidence models (0.2.1 candidate)

### YAMNet-compatible TFLite audio-event scorer

`media_event_detect.py` requires an existing, user-selected YAMNet-compatible `.tflite` file, its matching class-map CSV (the `display_name` column is used), FFmpeg, and either `tflite_runtime` or TensorFlow Lite already installed. The wrapper prepares 16 kHz mono audio and scores overlapping waveform windows using the selected model. Standard YAMNet was trained on AudioSet and contains 521 generic classes; classes such as Music, Speech, Singing, Laughter and Crying are broad candidate labels. YAMNet does not isolate sources, recognize anime characters, transcribe dialogue, or guarantee music detection in mixed soundtracks. Scores are not calibrated probabilities. Do not assume that every TFLite model with 521 outputs is YAMNet-compatible; use the matching model and class map. No model or runtime is downloaded or installed.

### YOLOX-s generic character-presence reviewer

`media_visual_review.py` requires a user-selected local ONNX export of the YOLOX-s anime-character detector, ONNX Runtime, NumPy, OpenCV, FFmpeg and FFprobe already available. The wrapper expects the documented NCHW 640×640 single-class raw YOLOX output layout. It samples frames at selected intervals or SRT/VTT cue midpoints and returns a generic `character` class and bounding boxes only. It does not recognize named characters, face identities, speaker turns or voice-to-character links; small, stylized or occluded characters may be missed. Use trusted model files and verify licensing for the model export. No model weights or binaries are packaged or downloaded.

### Human-visible/offscreen evidence and coverage review

`subtitle_visibility_map.py` is a deterministic data workflow, not a visual model. It requires a current approved A24 character entry and a speaker-map record with matching recording ID/series; each per-cue decision references frame IDs from `media_visual_review.py` and remains a candidate until a human approves it. `subtitle_coverage_audit.py` compares target cue time ranges with an independently generated normalized transcript; it does not compare meaning or infer from audio. These tools do not require model weights.

Technical references: [YAMNet overview](https://www.tensorflow.org/hub/tutorials/yamnet), [YOLOX anime-character detector](https://github.com/ksasao/anime-character-detector), [ONNX Runtime](https://onnxruntime.ai/docs/).
