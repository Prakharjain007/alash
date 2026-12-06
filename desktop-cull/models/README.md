# Models

All run on the CPU, offline. Licences allow commercial use; keep this file, `LICENSE` and `LICENSE-APACHE-2.0.txt` with any build. `package_app.py --fetch-sface` fetches the ignored SFace file during setup and verifies its SHA-256 before packaging.

| File | What it does | Licence | Size | SHA-256 |
| --- | --- | --- | --- | --- |
| `yunet.onnx` | Face detection (OpenCV Zoo YuNet, 2023-03) | MIT (see `LICENSE`) | 0.2 MB | 8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4 |
| `face_landmarker.task` | Eye closure, mouth, smile, gaze (MediaPipe Face Landmarker, float16 v1) | Apache-2.0 | 3.8 MB | 64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff |
| `sface.onnx` | Face embeddings for People (OpenCV Zoo SFace, 2021-12) | Apache-2.0 | 37 MB | 0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79 |
| `scene_clip_visual.onnx` + `scene_labels.npz` (optional, not bundled) | Chapter names (OpenCLIP ViT-B-32, LAION-2B) | MIT | ~350 MB | made by `tools/export_scene_model.py` |

Sources: [OpenCV Zoo](https://github.com/opencv/opencv_zoo) · [MediaPipe Face Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker) · [OpenCLIP](https://github.com/mlfoundations/open_clip)

Not used, on purpose: InsightFace pretrained weights (non-commercial), Apple MobileCLIP (research licence), and the LAION aesthetic heads (licence unclear).

## Enhanced engines

DINOv2 Small (Meta) and SigLIP 2 Base patch16-224 (Google) are public Apache-2.0 checkpoints.
The export tool creates local ONNX files and SigLIP prompt embeddings. Keep the
Apache-2.0 notice with distributed copies. Enhanced engines use the same SFace model as Classic.

`--face-model auraface` selects the studio's private fine-tuned checkpoint. The base model is
Apache-2.0. Publishing a studio checkpoint also depends on the studio's rights to the training data.
The package asset allowlist excludes this checkpoint.

[Meta model card](https://huggingface.co/facebook/dinov2-small) · [Google model card](https://huggingface.co/google/siglip2-base-patch16-224)

## Culling, ranking, and photo development

- **Technical culling.** Use the existing YuNet detection and MediaPipe Face Landmarker for eye and expression signals, with Slate's measurable focus, exposure, and duplicate signals. Deep modes already use SigLIP 2 prompt scores and DINOv2 embeddings. These are separate signals, so a good aesthetic score alone should never reject an irreplaceable wedding frame. [Google Face Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker) · [OpenCV Zoo](https://github.com/opencv/opencv_zoo)
- **Best photo ranking.** Retain the event-aware Slate score and review flow, using SigLIP 2 as an optional aesthetic signal within each moment. A separately trained wedding-ranking checkpoint would need consented training pairs and held-out event validation. The LAION/CLIP aesthetic head is a useful research comparator for generic image appeal, but would require a separate CLIP backbone and weight clearance under Slate's existing shipping policy. [Aesthetic predictor](https://github.com/christophschuhmann/improved-aesthetic-predictor)
- **AI Edit.** Auto-adjust tone currently uses a conservative exposure suggestion and a neutral-pixel estimate of the color cast. Both are editable. It deliberately uses bounded adjustments rather than a downloaded model that predicts an entire look. HDRNet is built around reference looks and specific input conventions. Retinexformer targets low-light enhancement. Neither establishes a wedding-wide auto-adjustment baseline. [HDRNet](https://github.com/google/hdrnet) · [Retinexformer](https://github.com/caiyuanhao1998/Retinexformer)
- **AI Retouch.** MediaPipe SelfieMulticlass float32 v1, Apache-2.0, identifies face/body skin for optional bilateral smoothing. 16,371,837 bytes, SHA-256 c6748b1253a99067ef71f7e26ca71096cd449baefa8f101900ea23016507e0e0. Preview the mask's effect before export, especially around jewelry and fine detail. Run `python -m cull.release_check --fetch-skin-model` during setup or give `--fetch-skin-model` to the package builder. [Official model card](https://huggingface.co/litert-community/MediaPipe-ImageSegmenter-Selfie-Multiclass)
- **Imagenomic Portraiture.** Use the full-size edited JPEG as a handoff to a licensed installation in Photoshop, Lightroom Classic, or Affinity. Imagenomic lists those host applications. There is no Slate-hosted integration in this build. [Imagenomic Portraiture](https://www.imagenomic.com/Products/Portraiture)

Current workflow: open a processed photo in the loupe, choose **Edit photo**, optionally auto-adjust tone, tune exposure/warmth/skin, toggle the original, and download a separate JPEG. This is a single-photo workflow. Settings are session-local and originals are read only. RAW-only export uses local demosaicing. Group-portrait mask quality, processing speed, and keeper ranking still need a common labelled wedding benchmark before making comparative claims.
