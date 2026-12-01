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
