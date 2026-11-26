# Face detection models for tiny back-row faces in 24 MP wedding photos (2026)

Baseline being compared against: "FaceFinder" = YuNet (OpenCV zoo, MIT) full pass on a 2048 px copy + native-resolution tiles + mirror pass + weighted box fusion. On a 1,000-image WIDER test subset it scored about 81.3% overall AP and 67.7% tiny-face AP (plain YuNet: 72.3%). These are internal figures supplied by the caller, not from a public source.

Important caveat on all WIDER FACE numbers: they are not comparable across papers unless the test protocol matches. "VGA single-scale", "original image scale" and "multi-scale + flip" can differ by 20+ points on Hard. For example RetinaFace-R50 is 64.17 Hard at VGA ([YOLO5Face README](https://github.com/deepcam-cn/yolov5-face)), 84.43 at original scale and 89.60 with MXNet-matched test settings ([biubug6/Pytorch_Retinaface](https://github.com/biubug6/Pytorch_Retinaface)), and 91.4 on the test set with multi-scale testing (as cited in [search summary of papers](https://arxiv.org/pdf/1905.01585v3)).

## Q1. State of the art on WIDER FACE Hard, and the comparison table

### Takeaway
Heavy research detectors (TinaFace, ASFD, RetinaFace-R50 with multi-scale) reach about 91–92% Hard AP on the test set. Among practical CPU-friendly detectors, SCRFD-34G/10G (85.3/83.1 Hard at VGA) and YOLOv5/YOLO11-face (about 85–86 Hard) lead. YuNet is about 75–81 Hard depending on the checkpoint and protocol. No 2024–2026 paper was found that clearly beats TinaFace/ASFD on Hard; recent work is mostly YOLO11/12-face ports and small-face DETR variants with no widely verified leaderboard numbers.

### Cited Findings

Comparison table (WIDER FACE validation unless noted; "VGA" = single scale at 640 px)

| Detector | Easy | Medium | Hard | Protocol | Params / FLOPs | Speed | 5-pt landmarks | ONNX | Code licence | Weights licence | Training data |
|---|---|---|---|---|---|---|---|---|---|---|---|
| YuNet (OpenCV zoo 2023mar) | 88.44 | 86.56 | 75.03 | zoo eval tool ([opencv_zoo](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet)); intro on the same page says 83.4/82.4/70.8 | ~75.9k params ([ufme summary](https://ufme-docs.pages.dev/research/sota-detection)) | 1.6 ms at 320×320 on i7-12700K ([EurekAlert](https://www.eurekalert.org/news-releases/1011032)) | Yes ([libfacedetection.train](https://github.com/ShiqiYu/libfacedetection.train)) | Yes (native) | MIT (zoo dir) | MIT ("All files in this directory") ([opencv_zoo](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet)) | **WIDER FACE**, labels from SCRFD (`labelv2`) ([libfacedetection.train](https://github.com/ShiqiYu/libfacedetection.train)) |
| YuNet_n (libfacedetection.train release) | 89.2 | 88.3 | 81.1 | repo eval ([libfacedetection.train](https://github.com/ShiqiYu/libfacedetection.train)) | n/s | same | Yes | Yes | BSD-3-Clause | BSD-3 (repo) | WIDER FACE |
| SCRFD_500M / _KPS | 90.57 / 90.97 | 88.12 / 88.44 | 68.51 / 69.49 | VGA | 0.57M / 0.5 GF | 3.6 ms (GPU, VGA) | KPS variants | Yes | MIT ([insightface](https://github.com/deepinsight/insightface)) | **Non-commercial research only** | WIDER FACE |
| SCRFD_2.5G / _KPS | 93.78 / 93.80 | 92.16 / 92.02 | 77.87 / 77.13 | VGA | 0.67–0.82M / 2.5 GF | 4.2 ms | KPS | Yes | MIT | Non-commercial | WIDER FACE |
| SCRFD_10G / _KPS | 95.16 / 95.40 | 93.87 / 94.01 | 83.05 / 82.80 | VGA | 3.86–4.23M / 10 GF | 4.9 ms; ~80 ms CPU VGA ([ufme](https://ufme-docs.pages.dev/research/sota-detection)) | KPS | Yes | MIT | Non-commercial (bundled in buffalo_l) | WIDER FACE |
| SCRFD_34G | 96.06 | 94.92 | 85.29 | VGA | 9.80M / 34 GF | 11.7 ms | No | Yes | MIT | Non-commercial | WIDER FACE |
| RetinaFace-R50 (biubug6 PyTorch) | 94.82 | 93.84 | 89.60 | MXNet-matched test scale; 95.48/94.04/84.43 at original scale ([repo](https://github.com/biubug6/Pytorch_Retinaface)) | 29.5M / 37.6 GF ([YOLO5Face](https://github.com/deepcam-cn/yolov5-face)) | slow on CPU | Yes | community | MIT ([repo](https://github.com/biubug6/Pytorch_Retinaface)) | Repo MIT, but trained on WIDER FACE + InsightFace's landmark annotations (InsightFace says its annotations and models trained with them are non-commercial ([insightface](https://github.com/deepinsight/insightface))) | WIDER FACE |
| RetinaFace-MobileNet0.25 (biubug6) | 88.67 | 87.09 | 80.99 | as above; 90.70/88.16/73.82 original scale | 0.44M / 0.8 GF | fast | Yes | community | MIT | same caveat | WIDER FACE |
| YOLO5Face YOLOv5s | 94.67 | 92.75 | 83.03 | VGA | 7.1M / 5.75 GF | n/s | Yes | export.py + ONNXRuntime demos | **GPL-3.0** ([repo](https://github.com/deepcam-cn/yolov5-face)) | GPL-3.0 (repo) | WIDER FACE |
| YOLO5Face YOLOv5m | 95.30 | 93.76 | 85.28 | VGA | 21.1M / 18.1 GF | n/s | Yes | Yes | GPL-3.0 | GPL-3.0 | WIDER FACE |
| YOLO5Face YOLOv5l | 95.78 | 94.30 | 86.13 | VGA | 46.6M / 41.6 GF | n/s | Yes | Yes | GPL-3.0 | GPL-3.0 | WIDER FACE |
| YOLO5Face YOLOv5n (ShuffleNetv2) | 93.74 | 91.54 | 80.32 | VGA | 1.7M / 2.1 GF | n/s | Yes | Yes | GPL-3.0 | GPL-3.0 | WIDER FACE |
| YOLO11-face (zjykzj/yolo11face) | 95.72 | 94.19 | 85.24 | val, protocol n/s ([search summary](https://science.ecosyste.ms/projects/14521)) | n/s | n/s | Yes (keypoints) | Ultralytics export | Ultralytics-based, so AGPL-3.0 lineage | not verified | WIDER FACE |
| YOLO11n-face (AdamCodd, HF) | 94.20 | 92.10 | 81.00 | val ([HF](https://huggingface.co/AdamCodd/YOLOv11n-face-detection)) | n/s | n/s | n/s | Yes | Ultralytics (AGPL-3.0) | HF card licence not verified; one aggregator says Apache-2.0 ([edenai](https://www.edenai.co/post/top-free-face-detection-tools-apis-and-open-source-models)) | WIDER FACE |
| YOLOv8n-face (akanametov etc.) | 94.5–94.6 | 92.2–92.3 | 79.0–79.6 | ([ufme](https://ufme-docs.pages.dev/research/sota-detection)) | ~6 MB | fast | Yes | Yes | GPL/AGPL (Ultralytics) ([gitee mirror](https://gitee.com/zzb32/yolov8-face)) | conflicting HF metadata (Apache vs AGPL) ([arnabdhar HF](https://huggingface.co/arnabdhar/YOLOv8-Face-Detection/blob/49d4953eae726766c99a579355be862d53d56715/README.md); [PromptLayer](https://www.promptlayer.com/models/yolov8-face-detection)) | WIDER FACE |
| DamoFD-0.5G (Alibaba, ICLR'23) | 90.32 | 88.36 | 71.03 | val (vs SCRFD-0.5G 68.51) ([proginn repost](https://proginn.com/w/1543921)) | 0.5 GF | n/s | Yes | ModelScope | MIT per repost, unverified | unverified | WIDER FACE |
| TinaFace (R50, 2020) | 95.61 | 94.25 | 81.43 | VGA ([YOLO5Face](https://github.com/deepcam-cn/yolov5-face)); **92.1 Hard on test set**, single model/single scale per paper summary ([search](https://arxiv.org/pdf/1905.01585v3)) | 38M / 173 GF | slow | No | n/s | Apache-2.0 (vedadet; not verified) | n/s | WIDER FACE |
| ASFD-D6 | 96.7 | 96.2 | 92.1 | **test set** ([ufme](https://ufme-docs.pages.dev/research/sota-detection)) | large | slow | n/s | n/s | research | research | WIDER FACE |
| DSFD (R152) | 94.29 | 91.47 | 71.39 | VGA ([YOLO5Face](https://github.com/deepcam-cn/yolov5-face)) | 120M / 260 GF | slow | No | n/s | n/s | n/s | WIDER FACE |
| HAMBox (R50) | 95.27 | 93.76 | 76.75 | VGA ([YOLO5Face](https://github.com/deepcam-cn/yolov5-face)) | 30M / 43 GF | n/s | n/s | n/s | n/s | n/s | WIDER FACE |
| ISRN | – | – | 90.3 test / 90.9 val | multi-scale ([arXiv 1901.06651](https://arxiv.org/pdf/1901.06651)) | n/s | slow | n/s | n/s | n/s | n/s | WIDER FACE |
| MediaPipe BlazeFace full-range | not published on WIDER | | | Google model card ([PDF](https://storage.googleapis.com/mediapipe-assets/MediaPipe%20BlazeFace%20Model%20Card%20(Full%20Range).pdf)) | small (TFLite) | very fast | 6 keypoints | TFLite (ONNX via conversion) | Apache-2.0 | Apache-2.0 per model card ([PDF](https://storage.googleapis.com/mediapipe-assets/MediaPipe%20BlazeFace%20Model%20Card%20(Full%20Range).pdf); [HF re-host](https://huggingface.co/langminer/blaze-face-full-range)) | Google in-house smartphone photos (not WIDER) per card summary; aimed at faces within ~5 m |
| FaceBoxes | 76.17 | 57.17 | 24.18 | VGA ([YOLO5Face](https://github.com/deepcam-cn/yolov5-face)) | 1.0M | fast | No | | | | WIDER FACE |

Other recent work:
- SFE-DETR (Sensors, 2025/26): a DETR-style face detector for small faces; reported to beat YOLOv8-Face on WIDER Hard but trail it on Easy/Medium; exact numbers not retrieved — [doi 10.3390/s26010125](https://doi.org/10.3390/s26010125)
- "The Impact of Image Resolution on Face Detection" (arXiv 2507.23341, 2025): compares YOLOv11, YOLOv12 and MTCNN on WIDER val; MTCNN struggles on the smallest faces — [arXiv](https://arxiv.org/pdf/2507.23341)
- YOLOv12-Face ONNX models released December 2025; Hard about 80+ (approximate, secondary source) — [ufme](https://ufme-docs.pages.dev/research/sota-detection)
- YOLO5Face's own VGA-protocol table puts SCRFD-34G (85.29) and YOLOv5l (86.13) above TinaFace (81.43) and RetinaFace-R50 (64.17) on Hard at VGA, showing how much the protocol matters — [YOLO5Face](https://github.com/deepcam-cn/yolov5-face)

### Inferences
- Our pipeline is evaluated on a 1,000-image WIDER *test* subset with tiling, so its 81.3% overall cannot be placed directly in the table. As a rough guide, plain YuNet's 72.3% on our harness is near YuNet's published 70.8–75.0 Hard, which suggests the harness's numbers are Hard-like. The tiled version lands near SCRFD-10G and YOLO-n-class VGA numbers.
- On 24 MP originals the limit is mostly scale, not model capacity. A stronger detector at VGA (SCRFD-34G, YOLOv5l) still misses tiny faces unless it is run on tiles. Tiling helps every detector, so the gap between YuNet+tiling and SCRFD+tiling will be smaller than the VGA tables suggest.
- The best gain-per-risk is probably a mid-size detector trained in-house on commercially clean data, run on the same tiling and WBF pipeline (see Q3).

### Gaps
- Papers with Code (now offline/redirecting) and the hyper.ai leaderboard page could not be read, so there is no consolidated leaderboard for 2024–2026. No 2024–2026 detector with verified Hard AP above 92.1 (test) was found.
- MOS (2021) and YOLO-FaceV2 numbers and licences were not retrieved.
- CPU latency is reported inconsistently (GPU ms for SCRFD, i7 at 320 px for YuNet). No apples-to-apples CPU benchmark at tile resolution was found.
- FDDB numbers and dedicated small-face benchmarks (e.g. TinyFace) were not collected.
- The MediaPipe full-range model card PDF was not machine-readable here. Training-data detail and WIDER-style accuracy are unconfirmed, apart from the Apache-2.0 link and the summary that it targets faces within about 5 m.

## Q2. Licences: code vs pretrained weights vs training data

### Takeaway
Almost every public face detector, **YuNet included**, is trained on WIDER FACE, whose published dataset licence is CC BY-NC-ND 4.0 (non-commercial). The code licence (MIT/BSD/Apache) does not clear the weights. Only Google's MediaPipe BlazeFace weights are both permissively licensed (Apache-2.0) and documented as trained on the vendor's own data. InsightFace explicitly marks SCRFD/RetinaFace weights as non-commercial. Ultralytics-derived face models carry AGPL-3.0 (or GPL-3.0 for YOLO5Face).

### Cited Findings
- InsightFace: "The code of InsightFace is released under the MIT License. There is no limitation for both academic and commercial usage", but the training data with annotations "and the models trained with these data" are "for non-commercial research purposes only". A 2025-11-24 update routes commercial licensing of models to contact@insightface.ai / recognition-oss-pack@insightface.ai — [insightface GitHub](https://github.com/deepinsight/insightface)
- WIDER FACE: Hugging Face dataset card and loading script list the licence as CC BY-NC-ND 4.0 — [HF wider_face](https://huggingface.co/datasets/wider_face/blob/main/wider_face.py); [HF README](https://huggingface.co/datasets/wider_face/blob/main/README.md?code=true). Another archive lists it as "Unknown" — [Superb-AI](https://archive.superb-ai.com/resources/datasets-detail/widerface). The official site (shuoyang1213.me/WIDERFACE) could not be fetched (TLS error), so its own terms are unverified.
- YuNet: the OpenCV zoo directory says all files, including the ONNX weights, are MIT — [opencv_zoo](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet). The training repo is BSD-3-Clause and trains on WIDER FACE with `labelv2` annotations taken from SCRFD (InsightFace) — [libfacedetection.train](https://github.com/ShiqiYu/libfacedetection.train)
- biubug6 RetinaFace: MIT repo; trained on WIDER FACE with 5-landmark annotations — [repo](https://github.com/biubug6/Pytorch_Retinaface)
- YOLO5Face: GPL-3.0 — [deepcam-cn/yolov5-face](https://github.com/deepcam-cn/yolov5-face)
- YOLOv8-face forks: GPL-3.0 on mirrors; Ultralytics offers AGPL-3.0 or an Enterprise licence — [gitee mirror](https://gitee.com/zzb32/yolov8-face). HF YOLOv8-face metadata says Apache-2.0 while PromptLayer lists the same model as AGPL-3.0 — [HF](https://huggingface.co/arnabdhar/YOLOv8-Face-Detection/blob/49d4953eae726766c99a579355be862d53d56715/README.md); [PromptLayer](https://www.promptlayer.com/models/yolov8-face-detection)
- An aggregator lists YOLO-Face as "AGPL-3.0, enterprise license needed", and says dlib HOG is Boost-licensed (commercial-friendly, no WIDER result) — [Eden AI 2026](https://www.edenai.co/post/top-free-face-detection-tools-apis-and-open-source-models)
- The retinaface.com site claims MIT for weights, which conflicts with InsightFace's statement — [Eden AI summary](https://www.edenai.co/post/top-free-face-detection-tools-apis-and-open-source-models); [retinaface.com](https://retinaface.com/)
- MediaPipe BlazeFace full-range: the model card links to Apache License 2.0 — [model card PDF](https://storage.googleapis.com/mediapipe-assets/MediaPipe%20BlazeFace%20Model%20Card%20(Full%20Range).pdf); HF re-host labels it Apache-2.0, byte-identical to Google's file — [HF](https://huggingface.co/langminer/blaze-face-full-range)
- DamoFD: listed as MIT on ModelScope per a third-party repost (unverified) — [proginn](https://proginn.com/w/1543921)

Licence clearance summary:

| Detector | Code | Weights | Training-data risk | Commercial status |
|---|---|---|---|---|
| MediaPipe BlazeFace (short/full range) | Apache-2.0 | Apache-2.0 | Google's own data (not WIDER) | **Cleared**, but weak on tiny faces |
| YuNet (OpenCV zoo) | MIT / BSD-3 | MIT | WIDER FACE (CC BY-NC-ND) + SCRFD-derived labels | Licence text permits it; **residual data risk** |
| biubug6 RetinaFace | MIT | MIT (repo) | WIDER + InsightFace landmark labels | Licence permits; **residual data risk** |
| DamoFD | MIT (unverified) | MIT (unverified) | WIDER | Same residual risk; verify |
| SCRFD / InsightFace RetinaFace | MIT | **Non-commercial** | WIDER | **Not cleared** without an InsightFace licence |
| YOLO5Face | GPL-3.0 | GPL-3.0 | WIDER | Copyleft; network use of a server-side model is a grey area under GPL but not AGPL; treat as not cleared |
| YOLOv8/11/12-face (Ultralytics) | AGPL-3.0 | AGPL-3.0 / mixed HF tags | WIDER | **Not cleared** without an Ultralytics Enterprise licence |
| TinaFace, ASFD, DSFD, HAMBox | research | research | WIDER | Not cleared / unclear |

### Inferences
- The project's CLAUDE.md lists YuNet as a "clean candidate". That holds for the code and the stated weight licence, but the weights are trained on WIDER FACE (CC BY-NC-ND) using annotations derived from InsightFace SCRFD, whose annotations InsightFace marks non-commercial. Whether weights trained on NC data are bound by the data licence is legally unsettled. It is a risk to flag to counsel, not a clear blocker. This is the same class of risk as AuraFace's training data and should be documented the same way.
- "Mirror pass + WBF + tiling" adds no licence risk; it is inference technique only.
- The fully clean path is to train or fine-tune an Apache/MIT architecture (YuNet, SCRFD-style or RT-DETR/RF-DETR code) on commercially usable data. See Q3.

### Gaps
- No primary statement from WIDER FACE's authors on commercial use was retrieved.
- No court or regulator position (India or elsewhere) on whether model weights inherit dataset licence terms was found.
- TinaFace (vedadet) and DamoFD licence files were not verified directly.

## Q3. Detectors trained on commercially usable data

### Takeaway
No public face detector with competitive WIDER Hard accuracy was found that is documented as trained on commercially licensed data (e.g. the Open Images "Human face" class). MediaPipe BlazeFace is the only well-known permissively licensed detector trained on non-WIDER (Google in-house) data, but it is designed for selfie/phone range, not tiny crowd faces. Training a detector yourself on Open Images faces (or your own consented data) is the realistic clean route.

### Cited Findings
- A search for detectors trained on Open Images "Human face" found no such released model; the main aggregator stresses that model licence and training-data licence are separate questions — [Eden AI 2026](https://www.edenai.co/post/top-free-face-detection-tools-apis-and-open-source-models)
- RF-DETR is Apache-2.0 but is a general detector you would fine-tune on face data; the fine-tuning data licence would still matter — [Roboflow blog](https://roboflow.com/blog/yolo-face)
- MediaPipe BlazeFace full-range is aimed at back-camera phone photos with faces up to about 5 m away; the card describes an evaluation set from 17 geographic subregions — search summary of the [model card](https://storage.googleapis.com/mediapipe-assets/MediaPipe%20BlazeFace%20Model%20Card%20(Full%20Range).pdf)

### Inferences
- Open Images V7 includes a "Human face" box class. Its annotations are generally released as CC BY 4.0 and its images as CC BY 2.0 (from general knowledge; not verified in this session). A YuNet/SCRFD-architecture model trained on it plus in-house consented wedding data would be the cleanest high-accuracy option. Expect lower recall on tiny faces than WIDER-trained models unless small-face data is added, since Open Images face boxes are often coarse/group boxes.
- The existing tiling + WBF pipeline would carry over unchanged to such a model.

### Gaps
- No measured WIDER Hard AP was found for any detector trained only on Open Images or other CC data.
- Open Images face licence terms were not verified in this session.

## Q4. Techniques that raise small-face recall (measured gains)

### Takeaway
Slicing/tiling is the biggest proven lever: SAHI reports +5 to +7 AP from slicing at inference alone and +12.7 to +14.5 AP with slice-aware fine-tuning (aerial datasets). Our internal result (YuNet 72.3 → 81.3 overall, tiny-face 67.7) is consistent with that. Multi-scale testing is why research detectors report about 90+ Hard versus about 80–85 at VGA.

### Cited Findings
- SAHI (ICIP 2022): slicing at inference raised AP by 6.8 / 5.1 / 5.3 for FCOS / VFNet / TOOD on VisDrone and xView; adding slice-aided fine-tuning gave cumulative gains of 12.7 / 13.4 / 14.5 AP — [arXiv 2202.06934](https://arxiv.org/pdf/2202.06934); [HF papers](https://huggingface.co/papers/2202.06934)
- SAHI: 25% slice overlap improves small/medium AP; adding a full-image pass recovers large-object AP but slightly lowers small/medium AP — [arXiv 2202.06934](https://arxiv.org/pdf/2202.06934)
- Test scale effect, same weights: RetinaFace-R50 Hard 84.43 (original scale) vs 89.60 (MXNet-matched test scales); MobileNet0.25 73.82 vs 80.99 — [biubug6](https://github.com/biubug6/Pytorch_Retinaface). Same model at VGA: 64.17 Hard — [YOLO5Face](https://github.com/deepcam-cn/yolov5-face)
- YuNet's training scheme limits it to faces of about 10×10 to 300×300 px — [opencv_zoo](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet). This is why it needs both tiles (for tiny faces) and a downscaled full pass (for large faces).
- Multi-scale + NMS improved one YOLOv8-face fork's Hard AP to 0.6356 (from lower single-scale figures) — [search summary of Yusepp YOLOv8-Face](https://awesome.ecosyste.ms/projects/github.com%2FYusepp%2FYOLOv8-Face)
- "Robust Face Detection via Learning Small Faces on Hard Images" (hard-image mining) reports 89.7 Hard (val) — [arXiv 1811.11662](https://arxiv.org/abs/1811.11662)

### Inferences
- Since YuNet works best at about 10–300 px faces, a 24 MP frame (about 6000×4000) should be tiled at native resolution with about 20–25% overlap, plus a downscaled pass. FaceFinder already does this. Next steps likely to help: (a) slice-aware fine-tuning, the second SAHI gain, on tiles from consented or clean data; (b) a 1.5–2× upscaled tile pass only on regions with person-like content, to keep CPU cost down.
- Super-resolution before detection is unproven here; no measured face-detection gain was found.

### Gaps
- No primary source was fetched for Weighted Boxes Fusion's measured gain (Solovyev et al., arXiv 1910.13302, from general knowledge) or for flip-TTA gains on WIDER.
- No measured gain from super-resolution pre-processing for face detection was found.

## Q5. Commercial detection APIs and minimum face sizes

### Takeaway
Cloud APIs are worse than our tiled pipeline for back-row faces. AWS Rekognition needs at least 40×40 px faces at 1920×1080 (scaled up proportionally for larger images) and takes at most 5 MB raw / 15 MB from S3. Azure Face needs at least 36×36 px at 1920×1080 (also scaled). Both would miss tiny faces in a 24 MP frame unless we tile before calling them, which multiplies cost.

### Cited Findings
- AWS Rekognition: "a face must be no smaller than 40x40 pixels in an image with 1920X1080 pixels. Images with dimensions higher than 1920X1080 pixels will need a larger minimum face size proportionally." Max image 15 MB from S3, 5 MB as raw bytes; minimum image 80×80 — [AWS Rekognition quotas](https://docs.aws.amazon.com/rekognition/latest/dg/limits.html)
- Azure Face: minimum 36×36 px for images up to 1920×1080, larger images need proportionally larger faces; detectable range 36×36 to 4096×4096; `detection_03` improves accuracy on small faces (64×64) and rotated faces — [Microsoft Learn](https://learn.microsoft.com/en-us/azure/ai-services/face/concept-face-detection)
- Azure Face identification/verification features are gated behind Microsoft's Limited Access policy (general knowledge; not verified here).

### Inferences
- At 24 MP (about 3.1× the width of 1080p), the AWS proportional rule implies a minimum of roughly 125 px faces on the full frame. Tiny back-row faces (10–30 px) would be missed unless tiled, which multiplies per-image API cost and sends biometric data off-box. That conflicts with the project's cost-first and DPDP posture.

### Gaps
- Google Cloud Vision face-detection minimum face size and max faces per image were not found.
- Rekognition's maximum faces returned per DetectFaces / IndexFaces call was not confirmed in this session.
