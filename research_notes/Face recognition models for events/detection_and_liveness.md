# Face Detection Models and Browser Liveness (Blink) Detection for an Indian Wedding/Event Photo SaaS (2025-2026)

Research date: 2026-11-09. Short licence phrases are quoted from the source. Anything not confirmed from a fetched or search-surfaced source is listed under Gaps or marked "unverified".

---

## 1. Detectors: accuracy (WIDER FACE E/M/H), speed, licence, deployability

### Takeaway
SCRFD (InsightFace) has the best accuracy for its compute on WIDER FACE Hard (SCRFD_10G 83.05, SCRFD_34G 85.29 at VGA). YOLOv5-face is about as good (l: 86.13 Hard). The InsightFace code is MIT, but its **pretrained models are "for non-commercial research purposes only."** YOLOv5/v8/v11-face repos are GPL-3.0, and Ultralytics-based code and weights fall under AGPL-3.0 / Enterprise licensing, which explicitly covers SaaS use. YuNet (OpenCV Zoo, MIT) and the MIT RetinaFace ports are the cleanest licences, but they are much weaker on hard/tiny faces. Every detector in this list is trained on WIDER FACE, whose licence appears to be non-commercial (CC BY-NC-ND 4.0 per HF metadata), so the weights carry some residual data-licence risk whatever the code licence says.

### Cited Findings

**SCRFD (InsightFace, ICLR 2022)**
- WIDER FACE val AP (Easy/Medium/Hard) at VGA 640x480: SCRFD_500M 90.57/88.12/68.51; SCRFD_1G 92.38/90.57/74.80; SCRFD_2.5G 93.78/92.16/77.87; SCRFD_10G 95.16/93.87/83.05; SCRFD_34G 96.06/94.92/85.29. KPS (5-landmark) variants: 500M_KPS 90.97/88.44/69.49; 2.5G_KPS 93.80/92.02/77.13; 10G_KPS 95.40/94.01/82.80 — [SCRFD README](https://github.com/deepinsight/insightface/tree/master/detection/scrfd)
- Params: 0.57M (500M) up to 9.80M (34G). Listed inference times: 3.6 ms (500M), 4.9 ms (10G), 11.7 ms (34G). The pretrained table does not name the hardware. The mobile-family numbers are "evaluated on AMD Ryzen 9 3950X". SCRFD-0.5GF single-thread CPU (PyTorch, OMP_NUM_THREADS=1, no mkldnn): 28.3 ms at 640x480 and 11.4 ms at 320x240 — [SCRFD README](https://github.com/deepinsight/insightface/tree/master/detection/scrfd)
- Same README's comparison table at VGA (E/M/H, ms): DSFD ResNet152 94.29/91.47/71.39 at 55.6 ms (259.55 GFLOPs); RetinaFace R50 94.92/91.90/64.17 at 21.7 ms; TinaFace R50 95.61/94.25/81.43 at 38.9 ms (172.95 GFLOPs); HAMBox R50 95.27/93.76/76.75; RetinaFace MobileNet0.25 87.78/81.16/47.32; FaceBoxes 76.17/57.17/24.18 — [SCRFD README](https://github.com/deepinsight/insightface/tree/master/detection/scrfd). Note: these are single-scale VGA numbers. Papers usually report RetinaFace/TinaFace Hard AP with multi-scale testing, which is much higher.
- InsightFace licence: "The code of InsightFace is released under the MIT License. There is no limitation for both academic and commercial usage." Training data and models "are available for non-commercial research purposes only." Models auto-downloaded via the Python library "follow the above license policy". For commercial use of the recognition packs (e.g., buffalo_l, which bundles SCRFD-10G): "please contact recognition-oss-pack@insightface.ai for licensing" (2025-11-24 update) — [InsightFace README](https://github.com/deepinsight/insightface)
- No new InsightFace face *detection* model appeared in 2024-2026. Recent releases are InsightFace 1.0 (2026-05, desktop GUI), InsightFace Server with INT8 embedding quantization (2026-07), InsightFace 2.0 with an "optional RGB liveness addon" (2026-09), and 2.1 PersonAnalysis (2026-10). InspireFace C/C++ SDK dates from 2024-05 — [InsightFace README](https://github.com/deepinsight/insightface)

**RetinaFace ports**
- serengil/retinaface: "This project is licensed under the MIT License". It uses the same structure and pretrained weights as Stanislas Bertrand's TF re-implementation, and the README states "All of those reference studies are licensed under MIT license." It provides `extract_faces(align=True)`, and cites deepface experiments in which alignment improved recognition accuracy "by almost 7%" — [serengil/retinaface](https://github.com/serengil/retinaface). Caveat: the weights originally descend from InsightFace RetinaFace training on WIDER FACE, and the README does not address data licence.
- RetinaFace R50 single-scale VGA Hard AP is only 64.17, and MobileNet0.25 only 47.32, which is far below SCRFD at similar compute — [SCRFD README](https://github.com/deepinsight/insightface/tree/master/detection/scrfd)

**YOLOv5-face (deepcam-cn)**
- WIDER FACE E/M/H, single-scale with max side 640: n-0.5 90.76/88.12/73.82 (0.447M params, 0.571 GFLOPs); n 93.74/91.54/80.32; s 94.67/92.75/83.03 (5.75 GFLOPs); s6 95.48/93.66/82.8; m 95.30/93.76/85.28 (18.1 GFLOPs); m6 95.66/94.1/85.2; l 95.78/94.30/86.13 (41.6 GFLOPs); l6 96.38/94.90/85.88 — [deepcam-cn/yolov5-face](https://github.com/deepcam-cn/yolov5-face)
- Licence: repo labelled "GPL-3.0 license" — [deepcam-cn/yolov5-face](https://github.com/deepcam-cn/yolov5-face)

**YOLOv8 / YOLO11 / YOLO12 / YOLO26-face (akanametov/yolo-face)**
- The repo provides face weights for YOLO26 (n, s), YOLOv12 (n, s, m, l), YOLOv11 (n, s, m, l), YOLOv10, YOLOv8 (n, m, l) and YOLOv6, all in release 1.0.0. The README has **no WIDER FACE E/M/H table**. It trains at `imgsz=640` and its example inference uses `imgsz=1280` — [akanametov/yolo-face](https://github.com/akanametov/yolo-face)
- Licence: repo labelled "GPL-3.0 license" — [akanametov/yolo-face](https://github.com/akanametov/yolo-face)
- Ultralytics licensing: "All Ultralytics YOLO trained models fall under the AGPL-3.0 License by default", and the licence "covers the training code and the models produced by that training code." An Enterprise License is needed to avoid open-sourcing when you "Deploy through a SaaS platform, API, or other private system". The paid list includes "SaaS platforms, APIs, or cloud systems that use YOLO behind the scenes." Pricing is not published (quote form) — [Ultralytics License](https://www.ultralytics.com/license)

**YuNet (OpenCV Zoo)**
- The model card intro says WIDER FACE val "0.834(AP_easy), 0.824(AP_medium), 0.708(AP_hard)". The evaluation table on the same page gives 0.8844/0.8656/0.7503 (int8: 0.8810/0.8629/0.7503). The two sets disagree and the page does not explain why. Detectable face range is about 10x10 to 300x300 px. No latency figures. Licence: "All files in this directory are licensed under" MIT — [HF opencv/face_detection_yunet](https://huggingface.co/opencv/face_detection_yunet)

**MediaPipe BlazeFace**
- Models: short-range (128x128, fp16, "selfie-like images", Pixel 6 CPU 2.94 ms / GPU 7.41 ms), full-range (128x128), and full-range sparse (about 60% smaller). The docs page states no licence — [MediaPipe Face Detector](https://developers.google.com/edge/mediapipe/solutions/vision/face_detector)
- The 128x128 input makes BlazeFace unsuitable for crowd photos. It is fine for the selfie side, where it ships inside Face Landmarker — [MediaPipe Face Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker)

**DamoFD (Alibaba DAMO, ICLR 2023)**
- Variants: DamoFD-0.5G/2.5G/10G/34G, released in the EasyFace repo. The README shows AP only as an image and states no licence text — [EasyFace DamoFD README](https://github.com/ly19965/EasyFace/blob/master/face_project/face_detection/DamoFD/README.md)
- Paper claim: beats SCRFD-0.5GF by about 2.5 AP on WIDER Hard at the same FLOPs — [DamoFD paper (ICLR 2023)](https://ibug.doc.ic.ac.uk/media/uploads/documents/594_damofd_digging_into_backbone_d.pdf)

**WIDER FACE dataset licence**
- The HF dataset script/card lists CC BY-NC-ND 4.0 (`cc-by-nc-nd-4.0`). The licence field was added in a later commit. A Kaggle mirror says CC0, but that is a re-host and not authoritative. The official homepage (shuoyang1213.me/WIDERFACE) could not be fetched (TLS certificate error) — [HF wider_face](https://huggingface.co/datasets/CUHK-CSE/wider_face); [HF wider_face README](https://huggingface.co/datasets/wider_face/blob/main/README.md)
- WIDER FACE "Hard" contains all faces taller than 10 px, so Hard AP is the right proxy for back-of-crowd faces — [WIDER FACE CVPR 2016 paper](https://openaccess.thecvf.com/content_cvpr_2016/papers/Yang_WIDER_FACE_A_CVPR_2016_paper.pdf)

### Inferences
- **Hard-AP ranking at about 640 px single-scale:** YOLOv5l-face 86.1 ≈ YOLOv5m-face 85.3 ≈ SCRFD_34G 85.3 > SCRFD_10G 83.05 ≈ YOLOv5s-face 83.0 > TinaFace 81.4 (much slower) > SCRFD_2.5G 77.9 > YuNet 71-75 > DSFD 71.4 > SCRFD_500M 68.5 > RetinaFace-R50 64.2 (single-scale) > RetinaFace-mnet 47.3. BlazeFace and MTCNN are not competitive for crowds. MTCNN numbers were not retrieved, but it is an older (2016) design.
- **Licence ranking for a commercial SaaS (code and weights):** YuNet (MIT, OpenCV) and serengil/retinaface (MIT) are the cleanest. SCRFD code is MIT, but the official weights are non-commercial, so you need to retrain on licensable data or buy a licence from InsightFace. YOLOv5-face and akanametov weights are GPL-3.0, which is arguably usable server-side without distribution (GPL is not AGPL), but YOLOv8+ runs inside Ultralytics (AGPL), and Ultralytics says the SaaS case needs an Enterprise licence. Get legal review.
- **Common risk:** all these weights are trained on WIDER FACE, which is NC/ND per HF metadata. Some lawyers treat the model trained on such data as not a "derivative" of it. This is unsettled, so flag it as a risk rather than a blocker.
- **Practical pick:** for best accuracy, SCRFD_10G_KPS/34G (ONNX, landmarks included) under a commercial InsightFace licence, or self-trained SCRFD. Self-training is feasible because the code is MIT, but it needs a commercially licensed dataset. For a zero-licence-risk baseline, YuNet plus tiling.
- All of SCRFD, YuNet and YOLO-face export to ONNX and run on ONNX Runtime CPU/GPU. SCRFD ONNX files ship in the InsightFace model packs (inferred from the buffalo_l packaging; the exact files were not verified this session).

### Gaps
- No verified WIDER E/M/H numbers for the YOLOv8/YOLO11-face weights (akanametov publishes none), for MTCNN, or for DamoFD (shown only as an image).
- WIDER FACE official licence text was not retrievable. The CC BY-NC-ND attribution comes only from HF metadata.
- No 2024-2026 detector with clearly better licensing and accuracy was found. Search returned no new SOTA.
- The SCRFD LICENSE file inside the detection folder was not read.
- No standardized CPU/GPU latency at 1280-2048 px for these detectors. Latency at VGA was found only for SCRFD.
- MediaPipe model licence: the docs page does not state it. The repo is generally Apache-2.0 (unverified this session).

---

## 2. Input resolution and tiling for small faces in 24-45 MP photos

### Takeaway
A 2048 px long-edge downscale of a 6000x4000 (24 MP) frame shrinks faces by about 2.9x (about 4x for 45 MP / 8192 px). A back-row face that is 30 px wide in the original becomes about 10 px, which is at the edge of detectability (WIDER Hard floor, YuNet's 10 px minimum) and well below useful recognition size. So 2048 px is enough for detecting near and mid faces, but not for recognising back-row faces. Use a coarse full-frame pass plus tiled passes at native (or about 0.5x) resolution, then map boxes back and crop faces for recognition from the full-resolution original.

### Cited Findings
- YuNet detects faces of about 10x10 to 300x300 px. Larger faces need downscaling and smaller faces are missed — [HF YuNet](https://huggingface.co/opencv/face_detection_yunet)
- WIDER Hard includes faces down to 10 px tall — [WIDER FACE paper](https://openaccess.thecvf.com/content_cvpr_2016/papers/Yang_WIDER_FACE_A_CVPR_2016_paper.pdf)
- The yolo-face README demos inference at `imgsz=1280`, double its 640 training size, which suggests upscaling the inference size to catch small faces — [akanametov/yolo-face](https://github.com/akanametov/yolo-face)
- Published Hard AP figures are for about 640 px single-scale. Accuracy on very small faces depends heavily on test scale — [SCRFD README](https://github.com/deepinsight/insightface/tree/master/detection/scrfd); [yolov5-face](https://github.com/deepcam-cn/yolov5-face)
- Recognition guidance: NIST found no benefit above about 96 px inter-eye distance, with some matchers degrading below 96 — [NIST](https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=908515). Prior work cited in a patent reports "a sudden and severe loss in performance at approximately 12 pixels" inter-pupillary distance. A low-quality face recognition survey says tight boxes below 32x32 "begin to present significant accuracy challenges" and that there is no single agreed criterion — [Low-quality FR survey](https://arxiv.org/pdf/1805.11519). A 2025 study found human accuracy at or below chance at 5-10 px IPD — [Peepers & Pixels 2025](https://arxiv.org/pdf/2503.20108)
- Alignment with 5-point landmarks improved recognition by "almost 7%" in deepface experiments — [serengil/retinaface](https://github.com/serengil/retinaface)

### Inferences (rules of thumb, not sourced benchmarks)
- **Target:** detect faces of 16 px and up in the *original* frame. Only send faces of about 40-48 px and up (IPD of roughly 15-20 px) to recognition, since ArcFace-style models upsample to 112x112. Below about 32 px, keep the face but flag it low-confidence or suppress auto-matching.
- **Pipeline:** (1) Full-frame pass at 1280-2048 px long edge for medium and large faces. (2) Tile the original at native resolution, or about 0.5x for 45 MP, using 1280 px (or 960 px) tiles with 15-20% overlap. That is roughly 12-24 tiles per 24 MP image at native scale; fewer at 0.5x. (3) Merge with NMS or WBF across tiles and scales, mapped to original coordinates. (4) Crop and align (5 landmarks to 112x112) from the full-resolution original, not the downscaled copy. This is SAHI-style slicing; no face-specific SAHI benchmark was found.
- Compute is roughly linear in pixels. SCRFD_10G at about 5 ms per VGA frame on GPU implies about 0.1-0.3 s per 24 MP image with tiling on GPU (an extrapolation, not measured). CPU-only would be several seconds per image with SCRFD_10G, so consider 2.5G for tiles and 10G/34G for the full pass.
- **Indian wedding specifics:** veils, dupattas, sehra and heavy jewellery occlude the forehead and eyes, and stage lighting causes blown highlights and low light. Prefer detectors with high Hard AP, keep low score thresholds (about 0.3-0.4) for recall, then filter with quality scores (section 3) rather than raising detector thresholds.

### Gaps
- No published benchmark found for face detection recall vs. downscale factor on 24-45 MP event photos, and no face-specific SAHI study.
- No measured latency for tiled SCRFD/YOLO-face on 24-45 MP images.

---

## 3. Face image quality assessment (FIQA) models and licences

### Takeaway
For commercial use, **eDifFIQA (MIT)** and **MagFace (Apache-2.0)** are usable. MagFace has the advantage that its embedding norm is the quality score, so it can double as the recognition embedder. **CR-FIQA (CC BY-NC 4.0)** and **SER-FIQ (CC BY-NC-SA 4.0)** are non-commercial. Even permissively licensed code carries weights trained on MS1MV2/CASIA-WebFace, which have research-only terms.

### Cited Findings
- CR-FIQA (CVPR 2023) repo licence: Attribution-NonCommercial 4.0 International (CC BY-NC 4.0). The repo says to "strictly follow the licence distribution" for MS1MV2 and CASIA-WebFace — [fdbtrs/CR-FIQA](https://github.com/fdbtrs/CR-FIQA)
- eDifFIQA (IEEE TBIOM) repo listed under MIT — [LSIbabnikz/eDifFIQA](https://github.com/LSIbabnikz/eDifFIQA)
- MagFace: Apache-2.0 per the comparison table in the CR-FIQA paper. It provides a universal representation for both recognition and quality — [CR-FIQA paper](https://arxiv.org/pdf/2112.06592); [MagFace paper](https://arxiv.org/pdf/2103.06627)
- SER-FIQ (pterhoer/FaceImageQuality): CC BY-NC-SA 4.0, per survey tables — [FIQA state of the art survey](https://arxiv.org/pdf/2211.08030)
- A related method, IG-FIQA (2024), exists; its licence was not checked — [IG-FIQA](https://arxiv.org/pdf/2403.08256)

### Inferences
- **Cheap pre-filter with no licence risk:** reject faces by min box size (for example, shorter side under 32-40 px), Laplacian-variance blur, landmark-based yaw/pitch (from the 5 KPS points), detector score, and exposure histogram. Then apply a learned FIQA (eDifFIQA or MagFace norm) on the survivors to rank and choose "best face per person" for cluster centroids.
- The licence results came via a search summary and were not all verified against the LICENSE files (marked as such in the source search).

### Gaps
- Licences of the *pretrained weights* for eDifFIQA and MagFace, as distinct from the code, and their training-data provenance were not verified.
- No benchmark of FIQA on South Asian wedding imagery (makeup, veils) was found.

---

## 4. Clustering faces per event

### Takeaway
Production open-source photo apps use DBSCAN-style density clustering on ArcFace-type embeddings. Immich's is "derived from DBSCAN", with a min-faces (core point) setting and a distance threshold. Thresholds are model- and normalization-specific and have to be tuned on your own data. HDBSCAN is a common alternative. Academic graph-based methods beat DBSCAN on benchmarks. No reliable source was found for Chinese Whispers or FINCH in this context.

### Cited Findings
- Immich facial recognition is "derived from DBSCAN". "Minimum Recognized Faces" sets the core-point requirement and a separate max distance threshold controls neighbour radius. Per the docs, a threshold that is too low mostly means merging duplicates later, while one that is too high can produce "unsalvageable" merged clusters — [Immich docs](https://docs.immich.app/features/facial-recognition/)
- LibrePhotos uses HDBSCAN. A 2024-25 issue reports that the `cluster_selection_epsilon` values were tuned on the old 128-dim dlib scale and had no effect after moving to unnormalized 512-dim ArcFace. This shows that thresholds must be re-derived for each embedding model and normalization — [LibrePhotos issue #1996](https://github.com/LibrePhotos/librephotos/issues/1996)
- On IJB-B with ArcFace features, DBSCAN gets about 72-74% F-score versus about 80-85% for graph-based L-GCN — [Learn to Cluster Faces via Pairwise Classification](https://arxiv.org/pdf/2205.13117)
- A practitioner blog found HDBSCAN no better than tuned DBSCAN, and DBSCAN sensitive to eps (about 2 years old, low authority) — [Medium: Clustering Faces with Python](https://medium.com/pythons-gurus/clustering-faces-with-python-aef799514cd8)
- Another app's design notes favour HDBSCAN plus incremental centroid assignment for new photos (an issue discussion, not a benchmark) — [chaff issue #45](https://github.com/takasurazeem/chaff/issues/45)

### Inferences
- **For the guest-selfie use case, clustering is optional.** The core operation is 1:N search of the selfie embedding against all event face embeddings using cosine similarity with a calibrated threshold. Clustering helps with "propagate a match to the whole cluster" and organizer-side albums.
- **Suggested approach:** L2-normalise embeddings. Run HDBSCAN (min_cluster_size 2-3) or DBSCAN with a cosine eps tuned on a labelled wedding set. For ArcFace R100-class models, same-person cosine similarity is commonly cited around 0.3-0.5 (this range is unverified here, so measure it). Assign new uploads incrementally to the nearest centroid. Use only quality-filtered faces for centroids.

### Gaps
- No reliable published threshold values for Immich defaults or ArcFace cosine cut-offs were captured this session.
- No source found on Chinese Whispers or FINCH usage in commercial photo-delivery products.

---

## 5. Browser liveness: open-source blink checks vs commercial SDKs, and ISO/IEC 30107-3 context

### Takeaway
A DIY blink check (MediaPipe Face Landmarker `eyeBlinkLeft/Right` blendshapes, or EAR from the 478 landmarks) is cheap and runs in-browser, but it only stops static printed or on-screen photos. A replayed video of the real person contains natural blinks, and a virtual-camera or injection attack bypasses the camera entirely. ISO/IEC 30107-3 / iBeta testing covers presentation attacks only, not injection. If liveness has real security value (for example, stopping strangers from harvesting other guests' photos with a scraped selfie), use a certified vendor. AWS Face Liveness costs $0.015 per check for the first 500k (us-east-1). Azure is about $15 per 1,000 and needs Limited Access approval. FaceTec and iProov are quote-only. For a low-stakes wedding guest gallery, an active challenge (randomized blink, turn, smile sequence) plus server-side checks is a defensible friction layer, not a security guarantee.

### Cited Findings

**DIY / open source**
- MediaPipe Face Landmarker: 478 3D landmarks, 52 blendshape scores in [0,1] (e.g., `eyeBlinkRight`), with web support via `npm install @mediapipe/tasks-vision` in VIDEO/livestream mode. The bundle contains the BlazeFace short-range detector, the landmark model and the blendshape model. `*Left/*Right` refer to the subject, so mirroring the input swaps them. The docs make no anti-spoofing or liveness claims and state no latency figures — [MediaPipe Face Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker)
- vladmandic/human: MIT package that loads liveness and antispoof models in the browser (not enabled by default). The models fall under "license inherited from the original model source", and the upstream licences of those weights were not confirmed. vladmandic/face-api is an MIT fork of face-api.js 0.22.2 (March 2020) with no liveness model, and its maintainer says Human supersedes it — [human Models wiki](https://github.com/vladmandic/human/wiki/Models); [vladmandic/face-api](https://github.com/vladmandic/face-api)
- InsightFace 2.0 (2026-09) adds an "optional RGB liveness addon". Licence terms are unknown, and given InsightFace policy the models are likely non-commercial without a licence (inference) — [InsightFace README](https://github.com/deepinsight/insightface)

**Attack robustness and standards**
- Active challenges (blink, turn, smile) are a small, public set that is nearly identical across vendors, so they are easy to anticipate — [Authenticate.com](https://authenticate.com/resources/blog/liveness-detection/). Modern deepfakes can mimic these actions well enough to fool weaker systems (vendor claim) — [Yoti](https://www.yoti.com/blog/yoti-first-in-the-world-to-meet-ibetas-highest-liveness-standard-for-presentation-attack-detection/)
- A replayed video of the real user naturally contains blinks and head motion — [Regula](https://regulaforensics.com/blog/presentation-attack-detection/)
- ISO/IEC 30107-3 covers physical presentation attacks at the sensor (prints, screen replays, masks), not injected streams or virtual cameras, which fall under CEN/TS 18099 — [Authenticate.com](https://authenticate.com/resources/blog/liveness-detection/); [Verihubs](https://verihubs.com/en/blog/presentation-attack-detection)
- iBeta added Level 3 in 2025 for more sophisticated attacks — [BiometricUpdate 2025-06](https://www.biometricupdate.com/202506/ibetas-biometric-presentation-attack-detection-testing-levels-up). Level 3 testers build response-mimicking spoofs, for example a mask with mechanically blinking eyelids — [Unidata](https://unidata.pro/blog/ibeta-level-3-new-standards/)
- iBeta conformance letters have been criticised for not warning that they cover presentation attacks only, not camera bypass — [Liveness.com (FaceTec-affiliated)](https://www.liveness.com/)
- Vendor self-claims: Yoti passive single-selfie passed Level 3 — [Yoti](https://www.yoti.com/blog/yoti-first-in-the-world-to-meet-ibetas-highest-liveness-standard-for-presentation-attack-detection/). Innovatrics reports 0% attack acceptance at Levels 1 and 2 — [Innovatrics](https://www.innovatrics.com/awards/level-1-ibeta-presentation-attack-detection-conformance/)

**Commercial SDK pricing and licensing**
- AWS Rekognition Face Liveness (us-east-1): $0.015/check for the first 500k, $0.0125 for the next 2.5M, $0.010 above 3M. No free tier is listed for liveness. DetectFaces/SearchFaces cost $0.001/image for the first 1M. Face vector storage is $0.00001/vector/month. The tiers were taken from the page's worked examples, so re-check — [AWS Rekognition pricing](https://aws.amazon.com/rekognition/pricing/)
- Azure Face Liveness: about $15 per 1,000 transactions, and Liveness with Verification about $15.50 per 1,000 (2024 announcement, seen only via a mirror; the official page showed placeholders). Liveness and identification/verification are under Limited Access, which requires approval for production (community Q&A, verify) — [MS Tech Community announcement](https://techcommunity.microsoft.com/blog/azure-ai-foundry-blog/announcing-face-api-liveness-pricing/4066296); [mirror with prices](https://app-pack.telkomuniversity.ac.id/?p=377806); [Microsoft Q&A](https://learn.microsoft.com/en-ie/answers/questions/5875173/face-recognization-with-geocoding)
- FaceTec bills monthly for 3D Liveness usage with a "minimum monthly commitment". It charges only for 3D Liveness checks. Per-check price is not public — [FaceTec pricing](https://www.facetec.com/pricing); [FaceTec dev docs](https://dev.facetec.com/configuration-options). A competitor (Didit) markets hosted liveness "from $0.10" as an alternative — [Didit](https://didit.me/switch/facetec-alternative/)
- iProov pricing is negotiated. A UK Digital Marketplace listing reportedly shows £0.12-£1.63 per check (secondary source) — [Fintechspecs](https://fintechspecs.com/blog/iproov-pricing-per-check-cost-alternatives/). FaceTec is reportedly suing iProov for patent infringement — [Fintechspecs](https://fintechspecs.com/blog/iproov-vs-facetec-liveness-detection-fintech/)
- FaceOnLive: on-premise SDK under a licence key, "no hosted API, no per-call fees", contact sales — [FaceOnLive](https://faceonlive.com/projects/face-liveness-detection-sdk/)
- KBY-AI: the pricing page lists SDK types without prices, and the snippet showed "Inactive". Status unclear — [KBY-AI pricing](https://kby-ai.com/pricing/)
- Pricing comparison article (vendor-authored) — [Realeyes](https://realeyes.ai/blog/liveness-age-api-pricing/)

### Inferences
- **Threat model for this product:** the attack is "upload someone else's photo, for example from Instagram, to get their wedding photos." A static-photo attack is defeated by a blink or head-turn check. A video-replay attack (a guest's Instagram reel held up to the camera) defeats a simple blink check. Randomized multi-step challenges plus screen-replay cues (moiré, specular reflection) help, but are not certified.
- **Cost at scale:** 1,000 guests per wedding × $0.015 = $15 per wedding on AWS, which is small relative to Indian wedding photography budgets but adds up across many events. Azure costs about the same, but the Limited Access approval process adds friction. AWS Face Liveness works only with the Amplify UI FaceLivenessDetector web component and AWS backend (not verified this session).
- **Tiered recommendation:** default to in-browser MediaPipe blink plus randomized head-pose challenge (free; Apache-2.0 library, licence not verified here) for low-friction galleries. Offer AWS/Azure certified liveness as a "secure gallery" option for high-profile events. Combine either with organizer controls such as an event PIN or QR invite. Liveness alone does not prove the selfie belongs to an invited guest.

### Gaps
- No quantitative data found on the bypass rate of blink-only checks against replay attacks.
- MediaPipe Face Landmarker model licence and browser latency were not stated on the docs page.
- Upstream licences for the human library's antispoof/liveness weights are unknown.
- iBeta certification status of AWS and Azure liveness was not verified this session.
- FaceTec, iProov, FaceOnLive and KBY-AI per-check or licence prices are not public. Figures shown are secondary sources only.
