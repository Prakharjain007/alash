# Face recognition (embedding) models for selfie-to-event matching, 2026: accuracy and licence

Context: Studio Slate uses AuraFace-v1 glintr100 (Apache-2.0) with mirror-averaged embeddings. Our own eval: LFW 99.50, CFP-FP 94.66, AgeDB-30 95.13. Our fine-tune raised TAR@1e-3 on the in-house wedding set from 0.508 to 0.566. InsightFace weights, LVFace and EdgeFace are not cleared for our commercial use.

## Q1. Which open models are most accurate (benchmark comparison table)?

### Takeaway
The accuracy ceiling for open models is about 97.9–98.0% TAR@FAR=1e-4 on IJB-C (TopoFR R200, UniFace R200, UniTSFace ViT-L and PartialFC R200, all trained on WebFace42M). Every one of those is trained on research-only web-scraped data (MS1M, Glint360K or WebFace). On a like-for-like backbone and dataset, the loss function moves IJB-C by under 1 point. The training data and its scale matter more (MS1MV2 gives about 96–97%, WebFace42M about 98%).

### Cited Findings

**Comparison table (sourced numbers only; "–" means not found in the sources used).** IJB-C is TAR@FAR=1e-4. TinyFace is rank-1. The verification column is the survey's CFP-FP verification accuracy.

| Model (backbone, train data) | LFW | CFP-FP | AgeDB-30 | CALFW | CPLFW | IJB-C 1e-4 | TinyFace R1 | Weights licence / data risk |
|---|---|---|---|---|---|---|---|---|
| **AuraFace-v1** (R100, "commercial dataset") – model card | 99.65 | 95.19 | 96.10 | 94.70 | 90.93 | – | – | Apache-2.0; dataset undisclosed |
| AuraFace-v1, our own eval (mirror-avg) | 99.50 | 94.66 | 95.13 | – | – | – | – | as above |
| ArcFace R101, MS1MV2 | – | 98.27 | – | – | – | 96.03 | – | InsightFace weights non-commercial; MS1M |
| ArcFace R100, Glint360K | – | 99.04 | – | – | – | – | – | non-commercial; Glint360K (MS1M-derived) |
| ArcFace R200, Glint360K | – | 99.14 | – | – | – | – | – | non-commercial |
| MagFace R101, MS1MV2 | – | 98.46 | – | – | – | 95.81 | – | data research-only |
| CurricularFace R101, MS1MV2 | – | 98.37 | – | – | – | 96.10 | – | data research-only |
| ElasticFace R101, MS1MV2 | – | – | – | – | – | 96.65 | – | data research-only |
| AdaFace R101, MS1MV2 | – | 98.49 | – | – | – | 97.09 | – | code MIT; weights follow dataset licence |
| AdaFace R101, WebFace4M | – | 99.17 | – | – | – | 97.39 | 72.02 | as above (WebFace) |
| AdaFace R101, WebFace12M | – | 99.24 | – | – | – | 97.66 | 72.29 | as above |
| TransFace-L (ViT-L), MS1MV2 | – | – | – | – | – | 96.59 | 67.52 (ViT-S) | data research-only |
| TransFace-L (ViT-L), Glint360K | – | 99.32 | – | – | – | – | – | data research-only |
| TopoFR R200, MS1MV2 / Glint360K / WebFace42M | – | – | – | – | – | 97.08 / 97.84 / 98.01 | – | data research-only |
| UniFace R200, WebFace42M | – | – | – | – | – | 97.91 (1e-5: 96.68) | – | data research-only |
| PartialFC R200, WebFace42M | – | – | – | – | – | 97.97 | – | data research-only |
| UniTSFace ViT-L, WebFace42M | – | – | – | – | – | 97.99 | – | data research-only |
| KP-RPE ViT-B (AdaFace), WebFace4M | – | 99.01 | – | – | – | 97.13 | 75.80 | data research-only |
| ARoFace R101 (AdaFace), WebFace12M | – | – | – | – | – | 97.60 | 74.00 | data research-only |
| SFace (OpenCV Zoo, MobileFaceNet) | 99.40* | – | – | – | – | – | – | Apache-2.0 (training data not stated) |
| InsightFace buffalo_l (w600k_r50) / antelopev2 (glintr100) on 1,800 LFW pairs | 99.83 / 99.83 | – | – | – | – | – | – | non-commercial |
| YuNet + AuraFace R100 on the same 1,800 LFW pairs | 99.56 | – | – | – | – | – | – | Apache-2.0 + MIT |

\*The OpenCV Zoo reports 0.9940 (fp32), 0.9942 (block-int8) and 0.9932 (int8) from its eval tool. It does not name the benchmark, but the eval tool is understood to use LFW.

Sources for the table:
- Survey tables 3, 4 and 6 (CFP-FP, IJB-C 1e-4, TinyFace) — [Kim, Jain, Liu, "50 Years of Automated Face Recognition", arXiv 2505.24247v3](https://arxiv.org/abs/2505.24247)
- TopoFR R200 WebFace42M: 98.01. UniFace R200 WebFace42M: 97.91 at 1e-4 and 96.68 at 1e-5 — [TopoFR paper](https://arxiv.org/html/2410.10587)
- AuraFace card numbers; training data described only as "a commercial dataset"; card says it "may not extensively cover all ethnicities" — [fal/AuraFace-v1 README](https://huggingface.co/fal/AuraFace-v1/blame/main/README.md)
- Third-party LFW pairs test (SCRFD+buffalo_l 99.83%, SCRFD+antelopev2 99.83%, YuNet+AuraFace 99.56%). The page says AuraFace "scores sit closer together", meaning its thresholds are not interchangeable with InsightFace's — [ZenTrainer model card](https://huggingface.co/nynxz/Zentrainer)
- SFace accuracy and Apache-2.0 for every file in the directory — [opencv_zoo face_recognition_sface](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface)
- Gallery-size effect: on IJB-S, rank-1 falls from 62.0% to 48.4%, and TPIR@FPIR=0.01 from 46.1% to 38.0%, as distractors grow from 202 to 10,202 — [survey Table 7](https://arxiv.org/abs/2505.24247)
- Foundation models: zero-shot DINOv2 ViT-S averages 82.64% and CLIP ViT-S 69.96% over LFW, CALFW, CPLFW, CFP-FP and AgeDB. With CosFace training on WebFace4M at ViT-L, scratch training gives 96.03%, DINOv2+LoRA 95.59%, and CLIP+LoRA about the same. Foundation models help on small data (CASIA: CLIP-LoRA 95.65% vs scratch 90.94%) but give no gain at scale — [survey Table 8](https://arxiv.org/abs/2505.24247)
- LibreYOLO "librefacerec-l" is an unmodified mirror of AuraFace glintr100.onnx: 512-d, iResNet100, 112x112 ArcFace input, ONNX, Apache-2.0. Its own LFW-dev test gives 96.9% (its pipeline), which shows how much alignment and pipeline choices matter — [LibreYOLO model card](https://huggingface.co/LibreYOLO/librefacerec-l)

### Inferences
- Within the AuraFace family, the gap between our eval and the model card (CFP-FP 94.66 vs 95.19; AgeDB 95.13 vs 96.10) probably comes from the detector, alignment or eval protocol rather than the weights. Check whether YuNet alignment differs from the reference 5-point ArcFace template.
- AuraFace's CFP-FP of about 95 is roughly 4 points below Glint360K/WebFace R100 models (99.0–99.2). Profile robustness, not frontal accuracy, is where it trails most, and that matters for candid wedding shots.
- No IJB-B/IJB-C, MegaFace or TinyFace numbers were found for AuraFace. Our own wedding-set TAR@1e-3 is the only template-style metric we have.

### Gaps
- No IJB-B, IJB-C at 1e-5/1e-6, or MegaFace numbers were collected per model. The survey tables give only IJB-C 1e-4. LVFace, GhostFaceNet, FaceNet (facenet-pytorch), EdgeFace and MagFace on LFW/AgeDB/CALFW were not extracted, for lack of tool budget.
- No published CPU latency for AuraFace R100 or SFace was found. Measure it locally: the R100 is about 65M parameters and about 24 GFLOPs at 112x112 by architecture, but that figure is unsourced here.

## Q2. Which weights are truly commercially usable, and what does an InsightFace licence cost?

### Takeaway
Only two recognisers found carry permissive weight licences: AuraFace-v1 (Apache-2.0, trained on an undisclosed "commercial dataset") and OpenCV SFace (Apache-2.0, training data not stated, accuracy well below R100 class). Almost every SOTA model is trained on MS1M, Glint360K or WebFace, whose terms are research-only or unclear. InsightFace sells commercial licences for buffalo_l and antelopev2 at a custom, unpublished price.

### Cited Findings
- InsightFace: the code is MIT, but the pretrained models "are available for non-commercial research purposes only". The commercial model licence (buffalo_l, antelopev2, buffalo_s/m) is priced as "Custom", with contact through contact@insightface.ai — [InsightFace licensing page](https://www.insightface.ai/solutions/face-recognition-licensing); [models commercial licensing](https://www.insightface.ai/services/models-commercial-licensing); [InsightFace blog on commercial licensing](https://www.insightface.ai/blog/commercial-licensing-for-insightface-models-what-enterprise-teams-should-know)
- The AuraFace repo's LICENSE is stock Apache-2.0 and covers glintr100.onnx. The SCRFD detector shipped in the same repo is an InsightFace model under non-commercial terms. Do not use AuraFace's bundled detector — [ZenTrainer model card](https://huggingface.co/nynxz/Zentrainer); [fal/AuraFace-v1 files](https://huggingface.co/fal/AuraFace-v1/tree/main)
- AdaFace: the code is MIT. The CVLFace-hosted weights tell users to "follow the license of the training dataset" (WebFace4M/MS1MV2) — [AdaFace GitHub](https://github.com/mk-minchul/AdaFace); [CVLFace AdaFace IR101 WebFace4M](https://huggingface.co/minchul/cvlface_adaface_ir101_webface4m)
- EdgeFace weights: © Idiap, distributed under CC-BY-NC-SA-4.0 (non-commercial). An MIT ONNX port does not relicense them — [Idiap repo note](https://github.com/idiap/Synthetic-Data-Generation-for-Low-Resolution-Face-Recognition); [HF mirror](https://huggingface.co/anjith2006/edgeface)
- GhostFaceNets: the paper and weights are CC BY-NC-ND 4.0, though the code repo is MIT — [GhostFaceNets](https://github.com/HamadYA/GhostFaceNets); [paper](https://www.researchgate.net/publication/369930264_GhostFaceNets_Lightweight_Face_Recognition_Model_from_Cheap_Operations)
- The yakhyo "uniface" toolkit (MIT) bundles AdaFace and EdgeFace and warns that some pretrained weights are not permissively licensed. It is not the UniFace loss paper — [yakhyo/uniface](https://github.com/yakhyo/uniface)
- MS-Celeb-1M was limited to non-commercial research, was taken down by Microsoft in 2019, and its licence prohibits distributing derivatives. Twenty GitHub repos still host models pretrained on it — [NeurIPS 2021 dataset audit, arXiv 2108.02922](https://ar5iv.labs.arxiv.org/html/2108.02922)
- Glint360K was built using MS1MV2, so it is MS1M-derived — [arXiv 2204.10149](https://arxiv.org/pdf/2204.10149.pdf)
- WebFace260M/42M is a 2021 academic benchmark of web-scraped celebrity faces. No commercial licence was found — [WebFace260M paper](https://ibug.doc.ic.ac.uk/media/uploads/documents/webface260m_a_benchmark_for_million-scale_deep_face_recognition.pdf)

### Inferences
- Commercially clean options ranked by accuracy: (1) AuraFace-v1, alone in R100 class; (2) SFace, MobileFaceNet class and much weaker on hard pairs; (3) a paid InsightFace licence for buffalo_l/antelopev2 (higher CFP-FP); (4) self-training on synthetic or licensed data. Any model trained on MS1M, Glint or WebFace (ArcFace, AdaFace, TopoFR, UniFace, TransFace, MagFace, ElasticFace, CurricularFace, PartialFC, KP-RPE) carries dataset-licence risk even when its code and weight files say MIT.
- Fine-tuning AuraFace on our own consented wedding data keeps the Apache-2.0 chain clean, provided the fine-tuning data is ours and consented under DPDP.
- AuraFace's "commercial dataset" is unaudited. Its provenance risk is lower than MS1M's but not zero.

### Gaps
- InsightFace's actual price was not found. It needs a written quote.
- The facenet-pytorch weights (VGGFace2 or CASIA) and the MagFace and ElasticFace weight licences were not verified in this pass.
- The Glint360K and WebFace260M terms of use were not fetched directly.

## Q3. Synthetic-data-trained models (2024–2026): are they commercially clean and accurate enough?

### Takeaway
Synthetic-only training at CASIA scale now trails real data by about 2.8–3 points of average verification (Vec2Face 92.00 vs CASIA 94.79). On the hard benchmarks (CFP-FP, CPLFW) the gap is still large, and on IJB-C at low FAR it is far bigger. Most generators were themselves trained on WebFace4M/42M or CASIA, so their "clean" status is contestable. None reaches AuraFace's level.

### Cited Findings
- Average of LFW, CFP-FP, CPLFW, AgeDB and CALFW with IR50 and 0.5M images: SynFace 74.75, DigiFace 83.45 (generator from 511 3D scans), DCFace 89.56, Arc2Face 91.73 (generator uses WF42M), Vec2Face 92.00 (generator uses WebFace4M), real CASIA-WebFace 94.79. Vec2Face's CFP-FP is 88.97 vs 96.91 for real data. Adding Vec2Face data to CASIA raises accuracy by about 1.0% — [survey Table 2](https://arxiv.org/abs/2505.24247)
- In one comparative study, a Vec2Face-trained model scores 56.16 on IJB-C TPR@FPR=0.01 (another protocol gives a 92.72 average). Synthetic training still trails on IJB-B/C — [arXiv 2512.05928](https://arxiv.org/pdf/2512.05928)
- HyperFace's IJB-B/C strength is attributed to higher inter-class variability. Synthetic data alone still underperforms real data on IJB-B/C — [Idiap IJCB 2025](https://publications.idiap.ch/attachments/papers/2025/Korshunov_IJCB_2025.pdf)
- The best synthetic datasets, VariFace and VIGFace, reach 95.67% and 94.91% average accuracy — [Beyond Real Faces, arXiv 2510.17372 / npj 2026](https://arxiv.org/html/2510.17372)
- MorphFace and Vec2Face synthetic benchmarks reproduce real-benchmark rankings across 24 pretrained models. Synthetic data could therefore be used to evaluate without real faces — [arXiv 2607.14932 (Jul 2026)](https://arxiv.org/pdf/2607.14932)
- FRCSyn challenges: synthetic-only training trails real data slightly but reduces demographic bias — [survey](https://arxiv.org/abs/2505.24247)

### Inferences
- Synthetic data is not a replacement for AuraFace today. It is a candidate for augmenting our fine-tune, for example with Indian-skin-tone and makeup or pose variety. Check each generator's dataset and weights licence first.

### Gaps
- The licences of the Vec2Face, HyperFace, VariFace, VIGFace, CemiFace and DCFace datasets and weights were not found.

## Q4. How do the top commercial vendors score in NIST FRTE, and how far behind are open models?

### Takeaway
In the September 2026 FRTE 1:1 report, top vendors miss only 0.06–0.30% of genuine pairs on visa, border and mugshot photos. Kiosk-to-border, the nearest analogue to uncontrolled capture, is far harder (0.53–3.9%). The survey notes that a strong academic baseline (R200 on WebFace42M) trails the leading vendors. The best 1:N algorithm has an FNIR of 0.15% at FPIR 0.001 over a gallery of more than 10M.

### Cited Findings
- NIST FRTE 1:1, report of 1 Sep 2026, values in % as reported by the article:
  - Visa–Visa: Cloudwalk Moontime v6 and Recognito v0, 0.06
  - Visa–Border: QazSmartVision.AI v4 and TrueSight v0, 0.14; ROC, SenseTime and Paravision, 0.15
  - Border–Border: Cloudwalk v7, 0.16
  - Mugshot: Innovatrics, Paravision and others, 0.20
  - Kiosk–Border: Sparktex 0.53; SenseTime 3.72
  - Wild and child results are not covered by the article. [Biometric Update, 21 Sep 2026](https://www.biometricupdate.com/202609/nist-frte-11-update-shows-shifting-leaders-persistent-demographic-disparities)
- Verification accuracy among top vendors is converging — [Biometric Update, Aug 2026](https://www.biometricupdate.com/202608/nist-frte-11-shows-facial-verification-accuracy-converging)
- Wild-image example: Neurotechnology reports 3.00% FNMR at an FMR of 0.001% in one Wild scenario. This is an older vendor page — [Neurotechnology](https://www.neurotechnology.com/awards-frte-1-to-1-verification.html)
- The leading FRTE 1:N algorithm: FNIR 0.15% at FPIR 0.001 with more than 10M identities. Survey Fig. 14 plots an academic R200/WebFace42M baseline below the vendor trajectory, and the survey notes many leading academic models fall short — [survey](https://arxiv.org/abs/2505.24247)

### Inferences
- Our use case is 1:N within a single event: a few hundred to a few thousand guests, with candid, wild-like photos. That is much closer to FRTE "Wild" or "Kiosk" than to visa photos, so expect error rates an order of magnitude or more above the headline visa numbers whichever model we use.
- AuraFace is not in NIST. No open, commercially clean model has a public FRTE score.

### Gaps
- The exact FMR operating point behind the article's figures, and the current FRTE Wild and child leaderboards, were not retrieved. Check pages.nist.gov/frvt directly.

## Q5. Known demographic weaknesses (South Asian faces) and hard conditions

### Takeaway
NIST measures demographic differentials by region of birth, including South Asia. False-positive differentials across countries reach about 100x, with West African and East Asian (for non-Chinese algorithms) highest and Eastern European lowest. No public India-specific FMR figure was found, and AuraFace itself warns of uneven ethnic coverage. Calibrate thresholds on our own Indian wedding data.

### Cited Findings
- FRVT Part 3 (NISTIR 8280) groups subjects by region of birth (East Asia, South Asia, West Africa, East Europe), with India in South Asia. False positives differ by up to about 100x between countries; they are highest for West and East African and East Asian subjects and lowest for Eastern European. Chinese-developed algorithms reverse the East Asian effect — [ASIS summary](https://www.asisonline.org/security-management-magazine/articles/2020/05/facial-recognition-error-rates-vary-by-demographic/); [NIST demographics 1:N slides](https://pages.nist.gov/frvt/html/slides/demographics_1N.pdf)
- NIST Annex 14 has per-country false non-match rates for 24 countries, including India. The values were not extracted here — [Annex 14](https://pages.nist.gov/frvt/reports/demographics/annexes/annex_14.pdf)
- September 2026 FRTE 1:1: the median Bias Gini at FMR 0.0003 is 0.62 (lowest 0.25). West African subjects are the highest-disparity group for 97.3% of algorithms, females for 98.8%, and ages 65–99 for 98.2% — [Biometric Update](https://www.biometricupdate.com/202609/nist-frte-11-update-shows-shifting-leaders-persistent-demographic-disparities)
- The AuraFace card states the model "may not extensively cover all ethnicities" and that performance may vary by ethnicity — [AuraFace README](https://huggingface.co/fal/AuraFace-v1/blame/main/README.md)
- Low resolution: TinyFace rank-1 reaches only 64–76% even for SOTA (KP-RPE ViT-B 75.80). IJB-S surveillance rank-1 is 50–73% — [survey Tables 5–6](https://arxiv.org/abs/2505.24247)

### Inferences
- The higher false-match rates for females and the elderly matter for weddings (bridal makeup, many relatives). Use per-event adaptive thresholds or a top-k review UI rather than one global threshold.

### Gaps
- No published South-Asia-specific FMR or FNMR number was extracted. No quantified study on bridal makeup or heavy-jewellery occlusion was found.

## Q6. How much does in-domain fine-tuning help?

### Takeaway
Published labelled fine-tuning numbers are scarce. Domain-adaptation papers report gains of roughly 9 points TAR@FAR=1e-3 and 15 points in FNIR, from different baselines. Our own result (+0.058 TAR@1e-3, 0.508→0.566, an 11% relative gain) is in a plausible range.

### Cited Findings
- Clustering-based domain adaptation: about +9% TAR@FAR=0.001 and about 15% better FNIR@FPIR=0.01 over a VGG baseline on GBU. ArcFace itself cannot reach perfect GBU performance because of the domain gap — [arXiv 2205.13937](https://arxiv.org/html/2205.13937v1)
- Self-supervised adaptation on IJB-A improves ArcFace-guided baselines on IJB-A, B and C at almost all FPRs, especially low FPRs — [arXiv 2102.13319](https://arxiv.org/html/2102.13319)
- Foundation-model LoRA fine-tuning helps most when face data is small: CLIP ViT-S rises from 69.96% zero-shot to 95.65% after LoRA on CASIA — [survey Table 8](https://arxiv.org/abs/2505.24247)
- Adding synthetic Vec2Face data to real CASIA gives about +1.0% average verification — [survey](https://arxiv.org/abs/2505.24247)

### Inferences
- Further gains are more likely from (a) better alignment and detection (CFP-FP gap to the model card), (b) template or feature aggregation across multiple selfies or frames, and (c) larger in-domain consented fine-tuning sets than from switching to another clean model, since none was found that beats AuraFace.

### Gaps
- No learning-curve study (gain vs number of in-domain identities) for ArcFace-family fine-tuning was found.
