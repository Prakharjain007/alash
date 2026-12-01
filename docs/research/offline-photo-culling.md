# Offline photo culling for Studio Slate

## Comparison

| Approach | Fit on midrange Windows and Mac | Decision |
| --- | --- | --- |
| Image statistics and difference hash | Small footprint, predictable CPU use, interpretable. Focus can favour detailed clothing and backgrounds. A perceptual hash can miss a reframed burst. | Baseline for burst grouping and scoring. |
| YuNet plus image statistics | A small MIT-licensed detector lets the app prioritise measured focus near faces. Detection can miss small faces, side profiles and occlusion. YuNet does not measure blinking or recognise identity. | Selected for the first build, using the bundled March 2023 OpenCV Zoo model. |
| MediaPipe Face Landmarker | Optional blendshapes can surface blink scores. Adds a second model pipeline and must be calibrated for group shots, spectacles, occlusion and warm or dim lighting. | Benchmark as a second pass on the best few frames in a burst. |
| CLIP image embeddings | Useful candidate for broader scene similarity and ritual labels. More memory and compute than a perceptual hash. General semantic similarity is a poor stand-in for subtle focus and eye differences. | Evaluate for chaptering after culling accuracy is measured. |
| Trained burst preference ranker | Could rank eye state, focus and expressions jointly. Quality depends on consented, licensed pairwise labels and performance on weddings excluded from training. | Compare against the explainable baseline before replacing it. |
| Windows GPU and Apple GPU backends | Runtime-specific acceleration can help at volume. Hardware and operator support vary by model and device. | One CPU path for initial validation. Compare ONNX Runtime providers after profiling. |

[OpenCV Zoo YuNet and licence](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) · [MediaPipe Face Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker) · [CLIP model card](https://github.com/openai/CLIP/blob/main/model-card.md) · [ONNX Runtime installation](https://onnxruntime.ai/docs/install/)

## Implemented design

The pipeline enumerates JPEG, PNG, TIFF, WebP and supported camera RAW files. JPEGs use decoder downsampling where available. RAW-only frames are read using their embedded preview and unreadable frames appear in the skipped count. JPEG companions are preferred for scoring when paired with a RAW. It scores luminance clipping and Laplacian detail on a 640-pixel preview, runs YuNet at 320 pixels, and weights median face-region detail when detections are large enough.

Grouping uses EXIF capture time where available and filesystem modification time otherwise. It uses a bounded time window plus difference-hash distance to the first frame of a group. A strong frame in each detected burst and all singleton frames are suggested. Sensitivity changes grouping thresholds. Review overrides are in memory. Export writes copies into a separate directory and records outcomes with a CSV, preserving relative paths. Same-folder RAW companions travel with selected JPEGs. Photos and model inference stay local.

Model SHA-256 is 8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4. The model licence is bundled. Review third-party binary notices before commercial distribution. [RAW decoder](https://github.com/letmaik/rawpy) · [Packaging by platform](https://www.pyinstaller.org/en/stable/)

## Testing and competition

Windows source verification covered folder scan, manual rejection and re-selection, export through the desktop UI, and byte-for-byte equality of the exported JPEG. Automated tests also covered duplicate grouping, corrupt inputs, cancellation, and RAW companion copying. No real camera RAW fixture was used.

On the Windows Ryzen 9 5900HX host with about 16 GB RAM, a synthetic scan of 250 JPEG files at 1500×1000 scored all files in 12.81 seconds using the workspace Python runtime. The earlier 640-pixel detector pass took 16.11 seconds on the same synthetic workload. Both runs used repeated, generated test images. This workload does not establish real-world JPEG/RAW throughput, matching accuracy, Mac speed or parity with Wedza.

| Verification | Test workload |
| --- | --- |
| Hardware | Windows x64 at 8 and 16 GB, Apple Silicon at 8 and 16 GB, Intel Mac if supported by the target dependency versions. Measure decode and inference separately, cold and warm. |
| Accuracy | Hold out whole events. Include dark receptions, colour lighting, movement, mixed camera clocks, different lenses, glasses, profiles, wide groups and shallow depth of field. Label preferred frames and essential moments separately. |
| Measures | Recall of essential images, top-one agreement in bursts, falsely grouped scenes, missed duplicates, review time, peak RAM, wall time, and proportion of undecodable files. |
| Competitive test | Run identical consenting datasets through both products. Compare operator time from folder open to reviewed export. Report both JPEG and RAW mixes and verify copied originals by checksum. |

Wedza publicly advertises broader culling and production tools, including closed-eye detection, people and VIP grouping, multi-camera clock correction, and local editing. The current build covers local technical scoring and review. Remaining work includes calibrated blink scoring, clock correction across cameras, project persistence and restart recovery, and camera-level RAW fixture validation. [Wedza workflow](https://wedza.in/guides/photography-studio-management-software)
