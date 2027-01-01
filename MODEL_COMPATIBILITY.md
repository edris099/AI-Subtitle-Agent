# Optional local model compatibility guide

Last reviewed: 2027-01-01

SubtitleCraft uses adaptive, local-first capability routing. The primary Skill prefers an already-included native Agent media model, the optional local CTranslate2 adapter when its dependencies and weights already exist, or a user-supplied timestamped transcript. An external or paid ASR route may be offered only when actually exposed by the buyer's connected Agent; disclose provider, destination, purpose, known data handling/retention and exact price, then obtain explicit approval before transfer or use. No package or model is auto-installed or silently downloaded. The connected Agent must report whether the exact model assets, accelerator backend, runtime permission and output path are available. A package being importable is not proof that its weights exist or inference works.

## Baseline transcription

**Faster-Whisper + CTranslate2** is the implemented local ASR path. The pipeline defaults to `device=auto` and `compute_type=auto`. Its CLI exposes explicit `--device cpu|cuda|mps` selection; compute type remains automatically selected by the installed CTranslate2 backend and is not exposed as a CLI override. CPU thread sizing is delegated to the runtime by default. Model loading is local-only; the chosen model directory must already contain the required assets. A live model-load and reference-audio inference test is still a separate release gate.

## Research-only local capabilities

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
4. External providers and separate media-upload services are optional, not dependencies. Use them only when genuinely exposed by the buyer's connected Agent, after disclosing destination, purpose, data handling/retention and exact price and obtaining explicit approval. If no route is approved or available, report the limitation and use a user-supplied transcript for downstream subtitle work.
5. Keep optional processing opt-in and preserve the original audio/video. Where practical, run the enhanced/separated path alongside the original and expose differences for review.
6. Never infer character identity from generic person/character detection, OCR, voice tone or diarization alone. Identity matching needs episode/series-specific visual evidence and human review.
7. Report capability status as `available (basic check)`, `unavailable`, or `not tested`. Model quality, runtime fit and accuracy remain unverified until representative tests pass.

## Release boundary

The table above is a compatibility/research guide, not a list of complete product features. Partial local adapters now exist for pyannote speaker-turn estimation (C03), generic YAMNet event scoring (A11), generic YOLOX character-presence review (A14), and Demucs source-stem estimates (A12). These adapters require explicitly selected, pre-existing model assets and compatible local dependencies. Their inference quality and anime-domain behavior remain unvalidated. Named-character recognition, automatic voice-to-character matching, semantic speech/music/effect separation and lip-sync remain unimplemented or unverified. No requirement may be marked complete until representative evaluation and live-Agent acceptance pass.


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


## Consent-aware compatibility rule

The package does not bundle or require hosted ASR, paid providers, paid Agensi tools or third-party media-upload services. Prefer an already-included native Agent capability, local dependencies and model weights already present, or user-supplied transcript data. An external or paid route may be offered only when actually exposed by the buyer's connected Agent; disclose provider, destination, purpose, known data handling/retention and exact price, then obtain explicit approval before transfer or use. If no route is available or approved, report transcription unavailable and accept a user-supplied timestamped transcript for downstream work.

## Optional local model-assisted review (0.2.1)

- `media_event_detect.py` accepts an explicitly selected local YAMNet-compatible TFLite model and its matching AudioSet class-map CSV. TFLite Runtime/TensorFlow Lite, NumPy and FFmpeg must already exist. It produces uncalibrated window-level class scores only; not speech transcription, source separation, diarization or anime-specific event truth.
- `media_visual_review.py` accepts an explicitly selected local single-class YOLOX-s ONNX model. ONNX Runtime, OpenCV/NumPy, FFmpeg and FFprobe must already exist. It returns generic character-presence boxes and cue-midpoint frame references, not character identities, facial recognition, speaker recognition or lip-sync metrics. Only local ONNX Runtime providers are allowed; remote/Azure providers are rejected.
- These model files and dependencies are not bundled or downloaded. Verify model provenance, license and compatibility before use. If any prerequisite is absent, report the stage unavailable; do not install or fetch a replacement.


## Offline pyannote diarization

`media_diarize.py` expects an existing local pyannote pipeline directory with `config.yaml` and all referenced model assets already present. The current pyannote documentation describes loading a pipeline from a local directory for offline use. The script enables `HF_HUB_OFFLINE`, `TRANSFORMERS_OFFLINE`, disables telemetry flags, provides no token, and performs no download or installation. See the [official pyannote community diarization pipeline](https://huggingface.co/pyannote/speaker-diarization-community-1) and its model terms before selecting assets. The repository does not redistribute the model. Pyannote's current documentation notes that local pipelines can be stored with their internal models and loaded from disk without internet access. <https://github.com/pyannote/pyannote-audio/blob/main/CHANGELOG.md>

The speaker IDs emitted by this utility are local to one recording. Concurrent turns remain concurrent; the output is not speech transcription, emotion recognition or character identification. If the six-hour default duration cap truncates input, the report and CLI summary are marked `partial`. The CLI `--timeout` limits only FFprobe/FFmpeg calls; the in-process pyannote inference itself has no internal hard timeout and relies on the connected Agent's outer execution limit. Accuracy on anime/dubbed audio is unvalidated.

## Optional local source separation (A12 — partial)

`scripts/media_separate.py` is an opt-in wrapper around an already installed Demucs package. It requires an explicitly selected local model repository with Demucs `.th` model weights and/or a `.yaml` model bag, plus the model's referenced local weights. The wrapper always supplies `--repo`; Demucs then constructs a `LocalRepo` rather than the default remote repository. It accepts standard `signature-checksum.th` local weight filenames only when the checksum suffix is a non-empty lowercase hexadecimal SHA-256 prefix (1–64 characters), plus YAML model bags. The repository scan is limited to 512 entries and each YAML bag to 256 KiB; these hard limits cannot be disabled. Missing models fail locally; no model or package is downloaded. By default, the child process is limited to six hours, combined stdout/stderr diagnostics to 2 MiB, and total generated stem files to 4 GiB. Use `--timeout 0`, `--max-diagnostic-bytes 0` or `--max-output-bytes 0` to remove an individual execution/output cap after considering runtime and storage consequences.

Demucs provides generic source stems such as vocals, drums, bass and other, or a vocals-versus-rest estimate. It is not an anime-dialogue separator and does not isolate sound effects. Singing can be included in vocals, dialogue can leak into accompaniment, and music/effects can leak into every stem. Do not treat these files as corrected speech or use them without listening and review. Only use `.th` checkpoints from an independently trusted source, verify provenance/licence, and do not redistribute weights in the Skill ZIP. Demucs' upstream loader calls `torch.load(path, 'cpu')`; PyTorch documents that this uses an unpickler and warns never to load untrusted data. A checksum suffix is an integrity check against the suffix text, not proof of who produced the file. See [PyTorch torch.load security](https://docs.pytorch.org/docs/stable/generated/torch.load.html) and [Demucs states.py](https://github.com/facebookresearch/demucs/blob/main/demucs/states.py). The Demucs loader does not pass an explicit `weights_only` argument. PyTorch changed the default to `weights_only=True` in version 2.6, so some legacy checkpoints containing non-allowlisted objects may fail under newer runtimes. Verify the exact Demucs/PyTorch/checkpoint combination; never disable this protection or allowlist arbitrary objects to make an untrusted file load. See [PyTorch serialization notes](https://docs.pytorch.org/docs/stable/notes/serialization.html).

The original `facebookresearch/demucs` repository was archived on 2025-01-01; its maintainer describes the fork as maintenance-only with slow support. Treat compatibility as optional and verify the exact local installation before use. Sources: [Demucs README](https://github.com/facebookresearch/demucs), [Demucs pretrained loader](https://github.com/facebookresearch/demucs/blob/main/demucs/pretrained.py), [Demucs local repository implementation](https://github.com/facebookresearch/demucs/blob/main/demucs/repo.py).
