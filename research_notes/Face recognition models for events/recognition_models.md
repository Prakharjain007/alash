# Face recognition embedding models for a commercial event-photo matching SaaS (2025-2026)

Research date: 2026-11-09. About 16 tool calls were used, so some sub-questions remain open. They are listed under Gaps. Vendor and leaderboard claims are labelled as claims.

## 1. InsightFace (buffalo_l / buffalo_s / buffalo_m / antelopev2 / Glint360K R100 / Partial FC): licence and the commercial programme

### Takeaway
The InsightFace code is MIT. Every pretrained InsightFace model is "non-commercial research purposes only", including the buffalo packs, antelopev2 and the Glint360K/WebFace600K ArcFace/PFC ONNX models, and this covers models downloaded automatically by the Python package. Commercial use needs a paid licence from InsightFace. As of 2026 the site sells licences for buffalo_l, buffalo_m, buffalo_s and antelopev2 plus proprietary models. Pricing is "Custom", and no figure is published anywhere I could find.

### Cited Findings
- README licence wording, code: "released under the MIT License. There is no limitation for both academic and commercial usage." — [deepinsight/insightface README](https://github.com/deepinsight/insightface)
- README licence wording, data and models: the training data "(and the models trained with these data)" are for non-commercial research purposes only. This applies to "Both manual-downloading models from our github repo and auto-downloading models with our python-library". — [deepinsight/insightface README](https://github.com/deepinsight/insightface)
- README update dated 2025-11-24: "For open-sourced face recognition models (e.g., buffalo_l package), please contact recognition-oss-pack@insightface.ai for licensing." The inswapper models and the InspireFace SDK go to contact@insightface.ai. — [deepinsight/insightface README](https://github.com/deepinsight/insightface)
- The model zoo page says: "ALL models are available for non-commercial research purposes only." — [insightface model_zoo](https://github.com/deepinsight/insightface/tree/master/model_zoo)
- The insightface.ai site sells commercial licences for the open-source packs buffalo_l, antelopev2, buffalo_s and buffalo_m, plus "proprietary high-accuracy models". It also licenses the InspireFace C/C++ SDK (Enterprise & API tier), the InSwapper and deepfake-detection models, and Cheetah person models. Model Licensing lists "Production deployment rights". Both paid tiers are priced "Custom". Buyers use "Request a license" or "Submit Enterprise Inquiry", which ask for a company email, and an "Evaluate Private Models" option is offered. The site does not say whether licences are perpetual, per-deployment or per-seat. — [insightface.ai](https://www.insightface.ai/)
- Real-world example: ResourceSpace's Faces plugin says its maker bought an InsightFace licence that covers its own customers, and that others using buffalo_l commercially must buy their own licence. — [ResourceSpace KB](https://www.resourcespace.com/knowledge-base/plugins/faces) (from a search snippet; not fetched)
- Model pack contents and accuracy. The columns are MR-ALL, African, Caucasian, South Asian, East Asian, LFW, CFP-FP, AgeDB-30 and IJB-C (TAR@FAR=1e-4). MR-ALL and the ethnic columns come from InsightFace's MFR "mask/race" test. — [model_zoo](https://github.com/deepinsight/insightface/tree/master/model_zoo)
  - buffalo_l: ResNet50 trained on WebFace600K, 326 MB pack. 91.25 / 90.29 / 94.70 / **South Asian 93.16** / 74.96 / 99.83 / 99.33 / 98.23 / **97.25**
  - buffalo_m: same recognition model as buffalo_l, 313 MB pack.
  - buffalo_s: MobileFaceNet trained on WebFace600K, 159 MB pack. 71.87 / 69.45 / 80.45 / **South Asian 73.39** / 51.03 / 99.70 / 98.00 / 96.58 / **95.02**
  - antelopev2: ResNet100 trained on Glint360K, 407 MB pack. No accuracy is listed.
  - ArcFace R50 WebFace600K: 90.566 MR-ALL, South Asian 92.358, IJB-C 97.120. R50 Glint360K: 86.789 MR-ALL, South Asian 90.088, IJB-C 97.130. R50 Glint360K_pfc: IJB-C 97.020. R100 Glint360K: 90.659 MR-ALL, South Asian 93.434.
- The yakhyo/uniface library, an MIT-licensed wrapper, notes that its bundled pretrained models carry their own licences (some GPL-3.0, some CC BY 4.0). The wrapper's licence does not make the weights commercial-safe. — [uniface licence page](https://yakhyo.github.io/uniface/license-attribution/)

### Inferences
- Shipping buffalo_l or antelopev2 in a paid SaaS without an InsightFace licence breaks the stated terms. The Python package's auto-download does not change that. The realistic choices are to buy the InsightFace licence or to use a model whose weights and training data allow commercial use.
- On InsightFace's own race-split test, South Asian accuracy (93.16 for buffalo_l) is close to Caucasian (94.70) and well above East Asian (74.96). Indian faces are therefore not the weak point for WebFace-trained ResNets on this metric. Event-photo conditions (pose, makeup, lighting, occlusion by jewellery or veils) were not tested.
- buffalo_s loses about 20 points of MR-ALL and over 2 points of IJB-C against buffalo_l. For matching selfies to crowds at scale, R50-class models are worth their cost.

### Gaps
- No InsightFace price was found, whether published or reported. The terms (perpetual or annual, per-server or per-customer, and whether model updates are included) are unknown and need a sales quote.
- I did not confirm whether "proprietary high-accuracy models" have NIST FRTE submissions.

## 2. Licences of other open models: code, weights and training data

### Takeaway
Almost every state-of-the-art academic face recognition model (AdaFace, TopoFR, TransFace, LVFace, EdgeFace, ArcFace/PFC) has permissive code but weights that are non-commercial, either stated outright or inherited from MS1M, Glint360K or WebFace training data. The only commercially permissive pretrained weights confirmed here are dlib's ResNet (public domain, but old and weak). OpenCV SFace's Apache-2.0 label is disputed for the weights. facenet-pytorch's VGGFace2 weights are described as "permissive" only by a secondary source.

### Cited Findings
- **AdaFace (CVPR 2022)**: the code is MIT. The README states no separate licence for the weights, which are hosted on Google Drive. Training sets are CASIA-WebFace, VGGFace2, WebFace4M/12M and MS1MV2/V3. Reported numbers (LFW / CFP-FP / AgeDB / IJB-B 1e-4 / IJB-C 1e-4):
  - R100 WebFace12M: 99.82 / 99.26 / 98.00 / 96.41 / **97.66**
  - R100 WebFace4M: 99.80 / 99.17 / 97.90 / 96.03 / 97.39
  - R50 WebFace4M: 99.78 / 98.97 / 97.78 / 95.44 / 96.98
  - R100 MS1MV2: 99.82 / 98.49 / 98.05 / 95.67 / 96.89
  - R18 VGGFace2: 99.47 / 97.13 / 94.07 / 90.67 / 92.95
  — [mk-minchul/AdaFace](https://github.com/mk-minchul/AdaFace)
- **TopoFR (NeurIPS 2024)**: the official repo is DanJun6737/TopoFR. The Glint360K R100 model scores IJB-C 97.60 at 1e-4 and 96.57 at 1e-5. No licence statement was found. — [TopoFR GitHub](https://github.com/DanJun6737/TopoFR), [arXiv 2410.10587](https://arxiv.org/pdf/2410.10587)
- **TransFace / TransFace++ (ICCV 2023)**: code and models are at DanJun6737/TransFace, trained on Glint360K. No licence was found in the results. — [TransFace++ arXiv](https://arxiv.org/pdf/2308.10133)
- **Glint360K**: "the Glint360K dataset, and the models trained with it, are available for non-commercial research purposes only". This covers antelopev2, TopoFR, TransFace and LVFace Glint360K weights. — [Academic Torrents Glint360K](https://academictorrents.com/details/e5f46ee502b9e76da8cc3a0e4f7c17e4000c7b1e) (from a search snippet)
- **LVFace (ByteDance, ICCV 2025 Highlight)**: ViT-based in T, S, B and L sizes, with ONNX and PyTorch weights plus `inference_onnx.py`. The code is MIT, but the README says: "The models downloaded from our repo follow the above license policy (which is for non-commercial research purposes only)." Training is on Glint360K, with WebFace42M "coming soon". IJB-C 1e-4 / IJB-B 1e-4 scores:
  - T: 96.67 / 95.41
  - S: 97.31 / 96.14
  - B: **97.70 / 96.51**
  - L: 97.66 / 96.51
  — [bytedance/LVFace](https://github.com/bytedance/LVFace)
- **EdgeFace (Idiap, TBIOM 2024; winner of the IJCB 2023 efficient FR compact track)**: the weights are CC BY-NC-SA 4.0, which is non-commercial, according to packaging and mirror repos. The yakhyo/edgeface-onnx repo is MIT, but that covers its code only. — [matiasdelellis/facerecognition-edgeface-model](https://github.com/matiasdelellis/facerecognition-edgeface-model), [HF anjith2006/edgeface](https://huggingface.co/anjith2006/edgeface), [yakhyo/edgeface-onnx](https://github.com/yakhyo/edgeface-onnx)
- **OpenCV SFace (2021dec ONNX)**: OpenCV Zoo models are labelled Apache-2.0, but issue #313 asks for clarification on "Commercial-use and training-data" for the SFace weights. The original SFace repo cites CASIA-WebFace, VGGFace2 and MS1MV2 as training data. No official answer was found. — [opencv_zoo issue #313](https://github.com/opencv/opencv_zoo/issues/313), [opencv issue #21192](https://github.com/opencv/opencv/issues/21192)
- **facenet-pytorch**: the repo is MIT. The 20180402-114759 weights were trained on VGGFace2, are 107 MB, and score LFW 0.9965. A HF mirror says the authors shared "code and training weights with a permissive license". That is a secondary source. — [PyPI facenet-pytorch](https://pypi.org/project/facenet-pytorch/2.3.0/), [HF py-feat/facenet](https://huggingface.co/py-feat/facenet/blob/main/README.md?code=true)
- **DeepFace (Facenet512, ArcFace, GhostFaceNet, SFace and others)**: DeepFace inherits the licences of the models it wraps, so each model's licence must be checked before production use. — [DeepFace docs search](https://docsearch.algolia.com/mcp/docs/repo/serengil/deepface) (snippet)
- **dlib dlib_face_recognition_resnet_model_v1**: "anyone can do whatever they want with these model files as I've released them into the public domain". The repo is CC0-1.0. It was trained from scratch on about 3M faces of 7,485 identities from FaceScrub, the VGG dataset and internet scraping, and reaches LFW 99.38% (std 0.27). Caveat: dlib's 68-point landmark models are trained on 300-W and "can't be used in a commercial product". The face recognition alignment uses the 5-point model instead. — [davisking/dlib-models](https://github.com/davisking/dlib-models)
- A 2025-26 practitioner article argues that "'Open Source' doesn't mean commercially safe" for on-device face recognition. — [X article by Josh Dance](https://x.com/JoshDance/article/2092637945585185172) (title only)

### Inferences
- Both the weights' licence and the training dataset have to be checked. Even when a repo labels the weights MIT or Apache, MS1M, Glint360K or WebFace training carries legal risk.
- dlib is the cleanest licence, but it is a 2017-era model at roughly 99.38% LFW. On hard event photos it would be far below buffalo_l, AdaFace or LVFace (no IJB-C number was found for dlib).
- For the SaaS, the best open-weight accuracy is LVFace-B or AdaFace R100 WebFace12M at about 97.7 IJB-C. Both need either a licence that does not exist publicly (LVFace and AdaFace offer no commercial channel) or a risk acceptance the business should not take.

### Gaps
- I did not verify licences for ElasticFace, UniFace (the CVPR'23 loss), SwinFace, GhostFaceNets, KP-RPE, LAFS or CLIP/foundation-model face recognition methods. From prior knowledge, most are academic repos trained on MS1M or WebFace, which is unverified here.
- No ONNX latency or FLOPs figures were collected for each model. From prior knowledge, which is unverified: R50 about 6.3 GFLOPs and 43M params, R100 about 24 GFLOPs and 65M params, MobileFaceNet about 1M params, 512-d embeddings for all ArcFace-family models, 128-d for dlib, and 128-d (SFace) or 512-d (Facenet512). I found no sourced per-face CPU or GPU latency figures.
- The facenet-pytorch weights' licence and the VGGFace2 dataset licence still need checking at the original David Sandberg repo and the Oxford VGG page.

## 3. Training dataset licences and synthetic-data alternatives

### Takeaway
The large real datasets are non-commercial or legally tainted. Glint360K is explicitly non-commercial, and so are the models trained on it. MS-Celeb-1M was withdrawn. WebFace260M uses a licence-agreement PDF that I could not retrieve. Synthetic datasets mostly carry research-only licences too (DigiFace-1M is non-commercial). Synthetic-only models also trail real-data models by roughly 4 to 55 points on IJB-C TAR@FAR=1e-4.

### Cited Findings
- Glint360K data and trained models: "non-commercial research purposes only". — [Academic Torrents](https://academictorrents.com/details/e5f46ee502b9e76da8cc3a0e4f7c17e4000c7b1e)
- InsightFace says its training data "(and the models trained with these data)" are non-commercial. — [insightface README](https://github.com/deepinsight/insightface)
- WebFace260M/42M access uses a separate licence agreement PDF at face-benchmark.org, which I did not retrieve. A third-party catalog lists the licence only as "Other". — [WebFace260M arXiv](https://arxiv.org/pdf/2204.10149.pdf), [HyperAI](https://hyper.ai/en/datasets/19480)
- DigiFace-1M (Microsoft): "can be used for non-commercial research" under the repo's LICENSE. — [microsoft/DigiFace1M](https://github.com/microsoft/DigiFace1M)
- Accuracy of synthetic training data, from a 2025 comparative study (arXiv 2512.05928), in IJB-C TPR@FPR=1e-4:
  - Real WebFace4M: about 96.7
  - Real CASIA-WebFace: about 86.7
  - Synthetic Arc2Face: about 92.7
  - Synthetic DCFace: about 83.6
  - Synthetic DisCo: about 62.0
  - Synthetic Vec2Face: about 56.2
  - Synthetic DigiFace: about 41.2
  — [arXiv 2512.05928](https://arxiv.org/pdf/2512.05928)
- Vec2Face (ICLR 2025) claims to beat real data of the same scale (CASIA) on some benchmarks. This conflicts with the comparative study's IJB-C numbers above, probably because of differing training and evaluation protocols. — [Vec2Face arXiv](https://arxiv.org/pdf/2409.02979); conflicting with [arXiv 2512.05928](https://arxiv.org/pdf/2512.05928)
- Digi2Real (Idiap), which adds realism to DigiFace renders, reports IJB-B 70.14% and IJB-C 75.80%. — [Idiap Digi2Real](https://www.idiap.ch/paper/digi2real)
- The SDFR competition (FG 2024) found a large real-versus-synthetic gap on IJB-B and IJB-C. — [SDFR arXiv 2404.04580](https://arxiv.org/pdf/2404.04580)
- Vec2Face+ reports 93.89% average across five small verification benchmarks (LFW-style). — [arXiv 2507.17192](https://arxiv.org/pdf/2507.17192v1)
- A 2026 paper argues synthetic datasets can achieve reliable performance without the privacy cost. — [arXiv 2510.17372](https://arxiv.org/pdf/2510.17372)

### Inferences
- "Train on synthetic data to get a commercial licence" does not work out of the box. Most generators (DCFace, Arc2Face, Vec2Face, IDiff-Face) were themselves trained on real data such as WebFace or FFHQ, or are released for research only. Arc2Face, the best performer at about 92.7, is built on an ID encoder that is itself an ArcFace trained on real data.
- A synthetic-only model at about 83 to 93 IJB-C would mean noticeably more missed and false matches than buffalo_l at 97.25, especially on hard event photos.

### Gaps
- The WebFace260M licence text was not retrieved. Exact licences for VGGFace2, CASIA-WebFace, DCFace, IDiff-Face, Arc2Face and Vec2Face were not verified in this pass.
- The legal status and details of the MS-Celeb-1M withdrawal (2019) were not re-sourced here.

## 4. Benchmark accuracy summary (LFW / CFP-FP / AgeDB / IJB-B / IJB-C) and NIST FRTE

### Takeaway
On IJB-C TAR@FAR=1e-4, open models cluster between 97.0 and 97.7: LVFace-B 97.70, AdaFace R100 WebFace12M 97.66, TopoFR R100 Glint360K 97.60, buffalo_l 97.25 and buffalo_s 95.02. None of the open academic models appears in NIST FRTE. The NIST top places are held by commercial vendors (Idemia, Paravision, ROC, QazSmartVision, Cloudwalk, Megvii, NEC, Innovatrics), which matters if a licensed SDK is chosen instead.

### Cited Findings
- IJB-C 1e-4 figures:
  - LVFace-B: 97.70 — [LVFace](https://github.com/bytedance/LVFace)
  - AdaFace R100 WebFace12M: 97.66 — [AdaFace](https://github.com/mk-minchul/AdaFace)
  - TopoFR R100 Glint360K: 97.60 — [TopoFR](https://github.com/DanJun6737/TopoFR)
  - buffalo_l: 97.25 — [InsightFace model_zoo](https://github.com/deepinsight/insightface/tree/master/model_zoo)
  - R50 Glint360K: 97.13 — [InsightFace model_zoo](https://github.com/deepinsight/insightface/tree/master/model_zoo)
  - buffalo_s: 95.02 — [InsightFace model_zoo](https://github.com/deepinsight/insightface/tree/master/model_zoo)
  - AdaFace R18 VGGFace2: 92.95 — [AdaFace](https://github.com/mk-minchul/AdaFace)
- LFW is saturated: buffalo_l 99.83, AdaFace R100 99.82, facenet-pytorch VGGFace2 99.65, dlib 99.38. — sources above
- NIST FRTE vendor claims:
  - Idemia (Aug 2026 release) claims #1 in most 1:N scenarios, including mugshot with a 12M gallery. — [Security World Market](https://www.securityworldmarket.com/int/News/Business-News/idemia-reinforces-position-with-top-nist-test-results)
  - ROC (Sept 2025) claims #3 globally in 1:1. — [roc.ai](https://roc.ai/2025/09/10/roc-is-1-american-vendor-in-nist-frte-ranking-among-the-worlds-most-accurate-face-recognition-algorithms/)
  - Paravision Gen 7 was in the top 5 for Mugshot N=1.6M and Visa-Border (2025). — [BiometricUpdate](https://www.biometricupdate.com/202501/paravisions-next-generation-algorithm-cracks-top-5-on-nist-frte-1n-benchmark)
  - In the Dec 2024 and July 2025 coverage, QazSmartVision.AI led, followed by Cloudwalk, Megvii and NEC. — [BiometricUpdate Aug 2025](https://www.biometricupdate.com/202508/nist-face-iris-biometric-tests-on-hold-for-system-upgrade-july-frte-results-out)
  - Innovatrics claims a global top 10 in FRTE 1:N. — [Innovatrics](https://innovatrics.com/awards/innovatrics-facial-recognition-algorithm-among-global-top-10)
- NIST FRTE, FATE and IREX were paused until 8 Sept 2025 for an infrastructure upgrade. — [BiometricUpdate](https://www.biometricupdate.com/202508/nist-face-iris-biometric-tests-on-hold-for-system-upgrade-july-frte-results-out)

### Inferences
- The accuracy gap among the top open models (about 0.5 points of IJB-C) is small next to the licence differences, so licence status should drive the choice.

### Gaps
- I did not read NIST's own leaderboard. Rankings above are vendor and press claims.
- CFP-FP and AgeDB were not collected for LVFace or TopoFR.

## 5. Inference cost and deployability

### Takeaway
I gathered only partial sourced data. ONNX weights exist for all InsightFace packs and for LVFace and EdgeFace (via third-party repos). Pack sizes (326 MB for buffalo_l including the detector, 159 MB for buffalo_s, 407 MB for antelopev2) indicate model weight. Per-face latency was not found in primary sources.

### Cited Findings
- Pack sizes: buffalo_l 326 MB, buffalo_m 313 MB, buffalo_s 159 MB, antelopev2 407 MB. — [model_zoo](https://github.com/deepinsight/insightface/tree/master/model_zoo)
- LVFace ships ONNX plus `inference_onnx.py` and `torch2onnx_v1.py`. No params or FLOPs are listed. — [LVFace](https://github.com/bytedance/LVFace)
- EdgeFace has an ONNX port. — [yakhyo/edgeface-onnx](https://github.com/yakhyo/edgeface-onnx)
- facenet-pytorch weights are 107 MB. — [PyPI](https://pypi.org/project/facenet-pytorch/2.3.0/)
- LocalAI documents face recognition backends (InsightFace and OpenCV), useful as a reference for self-hosting. — [LocalAI docs](https://localai.io/docs/features/face-recognition/index.html)

### Inferences
- An event SaaS indexes thousands of faces per wedding offline in batch, so an R50-class model on a GPU is affordable. CPU-only inference would favour MobileFaceNet or EdgeFace-class models, with an accuracy cost.

### Gaps
- No sourced CPU or GPU ms-per-face, params or FLOPs, or embedding dimension per model. These should be measured in-house or sourced in a follow-up.

## 6. Performance on South Asian / Indian faces and demographic bias

### Takeaway
On RFW, older models score Indian faces second-best of four groups, behind Caucasian and ahead of Asian and African. In the original paper, ArcFace scored about 88.0% on Indian versus 92.15% on Caucasian. Modern WebFace-trained models narrow the gap: on InsightFace's race test, buffalo_l scores South Asian 93.16 versus Caucasian 94.70.

### Cited Findings
- RFW (Wang et al., ICCV 2019), ArcFace baseline (ResNet-34, CASIA-WebFace): Caucasian 92.15, Indian 88.00, Asian 83.98, African 84.93, LFW 99.40. All algorithms scored best on Caucasian, then Indian, with Asian and African worst. The paper also notes that the footnoted InsightFace model was trained on MS-Celeb-1M, which contains all of RFW. — [RFW arXiv 1812.00194](https://arxiv.org/html/1812.00194v1) (numbers taken from search excerpts; verify against the PDF)
- Gong et al. (GAC), ArcFace-50: White 96.18, Black 93.98, East Asian 93.72, South Asian 94.67. — [arXiv 2006.07576](https://arxiv.org/pdf/2006.07576)
- MixFairFace argues that RFW's standard pairs underestimate bias. — [arXiv 2211.15181](https://arxiv.org/pdf/2211.15181)
- InsightFace MFR race test: buffalo_l South Asian 93.16 versus Caucasian 94.70, African 90.29 and East Asian 74.96. buffalo_s South Asian 73.39. R100 Glint360K South Asian 93.43. — [model_zoo](https://github.com/deepinsight/insightface/tree/master/model_zoo)
- Further fairness work: "Towards Fair Face Verification" (2023), VariFace (fair synthetic data, 2024) and Adaptive Calibration (2026). — [arXiv 2307.10011](https://arxiv.org/pdf/2307.10011), [arXiv 2412.06235](https://arxiv.org/pdf/2412.06235), [arXiv 2606.04469](https://arxiv.org/pdf/2606.04469)

### Inferences
- Indian faces are not the hardest group for modern models. The bigger risks for Indian weddings are likely domain shift (heavy bridal makeup, sehra or veil occlusion, low light, extreme pose, and similar-looking relatives), and these deserve an in-house test set.

### Gaps
- I found no published benchmark of open face recognition models on Indian wedding or event imagery. NIST FRTE demographic (FATE/1:1 demographics) results for South Asian were not retrieved.

## 7. Commercially licensed self-hostable SDK vendors and indicative pricing

### Takeaway
On-premise SDK pricing is almost entirely quote-based. The only public figures found are reseller prices for Neurotechnology VeriLook developer SDKs (about $339 to $928, and runtime licences are probably extra) and cloud-API prices for Luxand.cloud. Paravision, Innovatrics, Cognitec, 3DiVi, KBY-AI, FaceOnLive and Luxand FaceSDK on-premise did not publish usable prices.

### Cited Findings
- **Neurotechnology VeriLook** (reseller Fulcrum Biometrics): Standard SDK $366, Extended SDK $928. Biometric Supply lists "starting at 339.00", and Slashdot lists €339 and €859 for Extended. — [Fulcrum Standard](https://store.fulcrumbiometrics.com/products/verilook-standard-sdk), [Fulcrum Extended](https://store.fulcrumbiometrics.com/products/verilook-extended-sdk), [Biometric Supply](https://biometricsupply.com/product/verilook-sdk), [Neurotechnology](https://lab.neurotechnology.com/vl_sdk.html)
- **Paravision**: "contact Paravision for pricing", with a usage-based model. Capterra separately shows a $250/month starting price, which conflicts with that. — [Capterra](https://www.capterra.com/p/10019801/Paravision/), [Software Advice](https://www.softwareadvice.com/product/518209-Paravision)
- **Luxand FaceSDK** (on-premise): quote-based with a free trial. One third-party listing says from $149/month, which is unverified. **Luxand.cloud** (hosted API): Start $9/month up to Business $249/month and Enterprise $1,949/month. — [Luxand.cloud pricing](https://luxand.cloud/pricing), [Software Advice](https://www.softwareadvice.com/visual-search/luxand-facesdk-profile/)
- **KBY-AI**: no public price. Reported as a perpetual one-time licence tied to an app ID (mobile) or machine ID (server). A Slashdot figure of "$24.90" is unreliable because the page mixes up vendors. — [Banuba guide](https://www.banuba.com/blog/best-face-recognition-sdks-the-ultimate-developers-guide), [Slashdot](https://slashdot.org/software/comparison/Face-SDK-vs-KBY-AI/)
- **3DiVi Face SDK**: licence-based (not per-API-call), with a 14-day evaluation licence and a pricing calculator. No figures were retrieved. — [3DiVi](https://3divi.ai/products/software/face-sdk)
- **InsightFace commercial licence / InspireFace SDK**: "Custom" pricing. — [insightface.ai](https://www.insightface.ai/)
- **FaceOnLive, Innovatrics, Cognitec**: no pricing found.

### Inferences
- VeriLook's developer-SDK prices are low, but production server deployments usually also need per-server or runtime licences, so total cost depends on the quote.
- The realistic shortlist for a commercially clean, high-accuracy, self-hosted engine is:
  - an InsightFace buffalo_l/antelopev2 licence (same open model, legal cover), or
  - a NIST-ranked vendor SDK (Paravision, Innovatrics, Neurotechnology, 3DiVi), or
  - a cheaper SDK vendor (KBY-AI, FaceOnLive, Luxand) whose own accuracy and training data provenance should be checked.

### Gaps
- Exact on-premise prices for all vendors except the VeriLook reseller list. Whether InsightFace, KBY-AI or FaceOnLive licences allow multi-tenant SaaS use (as opposed to a single deployment) was not established. These need direct quotes.
