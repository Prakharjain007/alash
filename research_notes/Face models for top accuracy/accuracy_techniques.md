# Face search accuracy for event photos: metrics and pipeline techniques

Scope: what "99.9% accuracy" means, and which techniques beyond the base detector and recogniser raise real-world precision and recall in event face search. Context pipeline: YuNet (tiled and mirrored) + AuraFace glintr100 with mirror-averaged embeddings. In-house simulation: recall at 99.9% precision went from 19.5% to 77.2% with mirror embeddings; 93.4% recall at 99% precision; query expansion and clustering added about 2 points. No real photos were viewed for this research.

Research budget note: about 18 tool calls. Several numbers come from search-result summaries rather than the primary PDF tables; these are flagged.

## 1. What the metrics mean, and what "99.9%" really needs at event scale

### Takeaway
"99.9% accuracy" in marketing almost always means LFW-style 1:1 pair verification on balanced, mostly frontal celebrity pairs. LFW is saturated: 99.8% means only about 12 of 6,000 pairs are wrong. Event search is a 1:N retrieval problem over tens of thousands of faces. Holding 99.9% precision there needs a per-comparison false match rate in the 1e-6 range on in-the-wild faces, which is a much harder operating point.

### Cited Findings
- LFW is near ceiling. Recent matchers exceed 99.80% on LFW, which means only 12 image pairs are misclassified. Folds that are not identity-disjoint bias LFW accuracy upward — [Goldilocks test set paper, arXiv 2405.15965](https://arxiv.org/html/2405.15965v1)
- Papers say that because LFW is above 99.8%, harder test sets are needed. IJB-C TAR@FAR=1e-4 (and IJB-S) is the more discriminative modern comparison — [KappaFace, arXiv 2201.07394](https://arxiv.org/pdf/2201.07394); [ArcFace, arXiv 1801.07698](https://arxiv.org/pdf/1801.07698) (reports 1:1 TAR@FAR=1e-4 on IJB-B/IJB-C)
- IJB-C numbers are comparable only under matched protocols. For example, one table lists ArcFace (m=0.4) at 83.76 TAR@FAR=1e-4 under a different training setup from the original paper — [SFace, arXiv 2205.12010](https://arxiv.org/pdf/2205.12010)
- NIST 1:N definitions: FPIR is the share of non-mated searches that return one or more candidates above threshold. FNIR is the share of mated searches whose true mate does not come back above threshold — [NIST FRVT 1:N API](https://www.nist.gov/system/files/documents/2019/12/03/FRVT_ongoing_1N_api_v1.0.pdf); [NIST FRTE 1:N page](https://pages.nist.gov/frvt/html/frvt1N.html)
- NIST FRTE 1:N reports FNIR at a threshold fixed so that FPIR is 0.003. Some editions use stricter targets; the paperless-travel evaluation uses FPIR=0.0003. A single accuracy figure means something only alongside its FPIR and gallery size. Larger galleries raise the false-positive chance at a fixed threshold — [NIST FRTE 1:N](https://pages.nist.gov/frvt/html/frvt1N.html); [NIST paperless travel](https://pages.nist.gov/frvt/html/frvt_paperless_travel.html); [BiometricUpdate on Sept 2026 FRTE results](https://www.biometricupdate.com/202609/new-nist-frte-1n-results-illustrate-facial-recognition-accuracys-multidimensionality)
- The magnitude of IJB-C gains is largest at the strictest operating points. MagFace reportedly improves TAR@FAR=1e-6 by 3.61 points over ArcFace (secondary review figure, not checked against the paper) — [MagFace summary](https://liner.com/review/magface-universal-representation-for-face-recognition-and-quality-assessment); [MagFace paper](https://openaccess.thecvf.com/content/CVPR2021/papers/Meng_MagFace_A_Universal_Representation_for_Face_Recognition_and_Quality_Assessment_CVPR_2021_paper.pdf)

### Inferences
- **Metric ladder** (easiest to hardest for event search):
  1. LFW pair accuracy. Balanced genuine/impostor pairs, a single threshold, frontal faces. 99.9% here says nothing about search.
  2. TAR@FAR (1:1). Recall of genuine pairs while impostor pairs pass at rate FAR. The relevant FAR for events is 1e-5 to 1e-6, not 1e-3.
  3. 1:N rank-1 / FNIR@FPIR. Closed-set rank-1 assumes the person is in the gallery and ignores thresholds. Open-set FNIR@FPIR is closer to the real situation.
  4. Event retrieval precision/recall. "Return every photo containing this guest and nothing else." This is a multi-instance retrieval over all faces in the event. Precision is per returned photo; recall is per photo the guest truly appears in. This is the metric that matters for the product.
- **Back-of-envelope at event scale** (assumptions, not sourced): 5,000 photos × about 4 detected faces = 20,000 faces, about 300 identities. A typical guest truly appears in about 60 photos.
  - At 99.9% precision with 60 true hits, the expected false hits per query must be ≤ 0.06.
  - With 20,000 impostor faces per query, the per-comparison FMR must be ≤ 0.06 / 20,000 ≈ 3e-6.
  - So "99.9% precision" in an event puts you near the IJB-C TAR@FAR=1e-6 regime, on worse imagery (back rows, motion blur, stage lighting, makeup).
  - At 99% precision the bound loosens 10×, to FMR ≈ 3e-5. This matches the in-house gap: 77.2% recall at 99.9% precision vs 93.4% at 99%.
- **Impostors are not uniform.** Indian weddings concentrate close relatives (siblings, parents, cousins) in the same gallery. Family-resemblance impostors score far above random impostors. This makes the true FMR at a given threshold worse than any public benchmark suggests, so per-event threshold calibration matters.
- **"99.9%" claims are a marketing claim, not a product guarantee.** A truthful product claim is something like "about X% of your photos found, with fewer than 1 wrong photo in 1,000 shown in Your photos". Expose the uncertain band as "Maybe you" rather than silently dropping it.

### Gaps
- The exact current NIST FRTE 1:N FNIR figures for leading algorithms were not read from the report itself.
- No public benchmark measures event-style precision/recall of "all photos of a person". Published Google Photos and Facebook numbers were not found within budget.
- The 1e-6 TAR value for strong open models on IJB-C was not verified from a primary table.

## 2. Face image quality assessment (FIQA): gating and weighting

### Takeaway
FIQA is the most direct lever for precision: drop or down-weight faces whose embeddings are unreliable, and route them to "Maybe you" instead of "Your photos". For a commercial product, the cleanly licensed options are OFIQ (MIT, ISO/IEC 29794-5 reference implementation), eDifFIQA (MIT per one catalogue), and model-intrinsic signals such as the embedding norm. CR-FIQA is non-commercial.

### Cited Findings
- OFIQ is the open-source reference implementation of ISO/IEC 29794-5. eu-LISA made it the reference quality tool for the EU sBMS. It was developed with support from the German BSI. Author slides state an MIT licence that allows commercial use; the LICENSE file itself was not seen. OFIQ 2.0 is ongoing in 2026 — [Busch OFIQ slides](https://christoph-busch.de/files/StratmannBusch-ICAO-OFIQ-240917.pdf); [BSI OFIQ 1.0](https://www.bsi.bund.de/dok/OFIQ1-e); [OFIQ project page](https://christoph-busch.de/projects-ofiq.html); [IDTechWire on eu-LISA](https://idtechwire.com/eu-lisa-establishes-ofiq-as-the-reference-face-image-quality-tool-for-iso-iec-29794-5-and-sbms/); repo: github.com/BSI-OFIQ/OFIQ-Project
- CR-FIQA (CVPR 2023) is licensed CC BY-NC 4.0 (non-commercial) — [CR-FIQA GitHub](https://github.com/fdbtrs/cr-fiqa); [CVPR 2023 paper](https://openaccess.thecvf.com/content/CVPR2023/papers/Boutros_CR-FIQA_Face_Image_Quality_Assessment_by_Learning_Sample_Relative_Classifiability_CVPR_2023_paper.pdf)
- eDifFIQA weights (T/S/M/L) are listed as MIT from LSIbabnikz/eDifFIQA. An OpenCV Zoo port exists as a Hugging Face space — [UniFace weights catalogue](https://huggingface.co/yakhyo/uniface-weights); [OpenCV eDifFIQA space](https://huggingface.co/spaces/opencv/face_image_quality_ediffiqa/blob/c741d15f27de8485dea613480ba80d6566f46a19/ediffiqa.py)
- SER-FIQ (CVPR 2020) is unsupervised and works on any recognition model by measuring embedding robustness under dropout. The repo code is described as a demonstration, and its licence was not confirmed — [SER-FIQ paper](https://openaccess.thecvf.com/content_CVPR_2020/papers/Terhorst_SER-FIQ_Unsupervised_Estimation_of_Face_Image_Quality_Based_on_Stochastic_CVPR_2020_paper.pdf); [repo](https://www.Github.com/pterhoer/FaceImageQuality)
- MagFace trains the pre-normalisation feature magnitude to track quality, so a larger norm means a more recognisable face. The authors report gains in recognition, quality assessment and clustering. The repo computes quality as np.linalg.norm of the feature — [MagFace CVPR 2021](https://openaccess.thecvf.com/content/CVPR2021/html/Meng_MagFace_A_Universal_Representation_for_Face_Recognition_and_Quality_Assessment_CVPR_2021_paper.html); [MagFace GitHub](https://www.github.com/IrvingMeng/MagFace)
- Quality-weighted aggregation beats plain averaging on IJB-S. C-FAN reports that quality-weighted features are more discriminative than mean features. Landmark-based fusion in KP-RPE raised IJB-S rank-1 from 71.32 to 71.93 (+0.6) — [C-FAN, arXiv 1902.07327](https://arxiv.org/pdf/1902.07327); [KP-RPE, arXiv 2403.14852](https://arxiv.org/pdf/2403.14852)
- SDD-FIQA: the licence and results were not retrieved within budget (see Gaps).

### Inferences
- **Practical recipe:**
  1. Compute one cheap quality score per gallery face: the unnormalised AuraFace embedding norm (free) plus detector confidence and face size.
  2. Optionally add eDifFIQA-T or a few OFIQ components (blur/sharpness, pose, illumination).
  3. Use a quality-dependent threshold: high-quality faces can enter "Your photos" at a normal threshold, while low-quality faces need a stricter threshold or go only to "Maybe you".
  4. This usually helps precision more than any re-ranking does.
- The unnormalised norm is a quality proxy only if AuraFace's norm correlates with quality, as MagFace was trained to do. ArcFace-family models show a weaker version of this. Validate it on the in-house simulation before relying on it.
- Selfie side: run FIQA on both selfies and ask for a retake when quality is low (blur, pose, occlusion). This is cheap and improves every downstream match.

### Gaps
- SDD-FIQA licence and benchmark numbers were not retrieved.
- The OFIQ LICENSE file and SER-FIQ licence were not directly confirmed.
- No measured FIQA gain on event-style retrieval was found; published results are error-vs-reject curves on IJB/LFW-type data.

## 3. Templates, query expansion, re-ranking, clustering, propagation, context cues, thresholds

### Takeaway
Multi-selfie templates and per-event clustering are standard and useful, but on a strong embedding their gains are modest, which matches the in-house ~2 points. The largest remaining wins are likely to come from:
- context cues within one function: clothing/body plus time
- conservative two-pass clustering (high-precision link, then recall-oriented merge)
- per-event threshold calibration and score normalisation against that event's impostor distribution
- human "This is me" feedback propagated through the cluster graph

### Cited Findings
- **Apple Photos.** Apple detects faces and upper bodies and embeds each separately. Upper bodies help when faces are turned away or hidden, since clothing is a strong cue within a short time window. Clustering runs in two passes:
  - Pass 1 is greedy, with tight thresholds and face+body distance, and compares bodies only within one "moment" (time/location). It gives high precision and many small clusters.
  - Pass 2 is hierarchical agglomerative on faces only, merging across moments, which "increas[es] recall significantly".
  - New faces are assigned by sparse coding over several exemplars per cluster, not one centroid. Outlier and false-positive crops are filtered.
  - Their clustering took about 3.5 s vs about 205.8 s for average-linkage.
  - [Apple ML Research: Recognizing People in Photos](https://machinelearning.apple.com/research/recognizing-people-photos)
- **Learn-to-Cluster (GCN on an affinity graph, CVPR 2019).** Reports pairwise F-score 85.66, vs 68.39 for the best unsupervised method and 75.01 for CDP. The repo shows F-score falling as scale grows (GCN-D 82.10 at scale 1 to 72.77 at scale 9). The repo also includes CVPR 2020 GCN-V+E (87.93 at scale 1). These are million-scale benchmarks; event galleries are tiny by comparison — [CVPR 2019 paper](https://openaccess.thecvf.com/content_CVPR_2019/papers/Yang_Learning_to_Cluster_Faces_on_an_Affinity_Graph_CVPR_2019_paper.pdf); [learn-to-cluster repo](https://github.com/yl-1993/learn-to-cluster)
- **k-reciprocal re-ranking (Zhong et al., CVPR 2017, person re-ID).** On Market-1501 with an IDE ResNet-50 baseline, mAP rose from 46.00 to 59.87 and rank-1 from 72.54 to 74.85. It beat AQE query expansion (50.14 mAP). These are secondary-summary figures. The large gain is on a weak baseline, and gains shrink on strong embeddings — [CVPR 2017 paper](https://openaccess.thecvf.com/content_cvpr_2017/papers/Zhong_Re-Ranking_Person_Re-Identification_CVPR_2017_paper.pdf); [summary](https://liner.com/review/reranking-person-reidentification-with-kreciprocal-encoding)
- **Template aggregation.** NAN learns quality-aware attention weights for set templates. C-FAN aggregates per feature component. REAN makes each weight depend on the rest of the template. Metadata (yaw/pitch) weighting is an alternative to feature-based quality — [C-FAN](https://arxiv.org/pdf/1902.07327); [REAN, arXiv 1904.12019](https://arxiv.org/pdf/1904.12019); [Sankaran et al. ICB 2018](https://www.acsu.buffalo.edu/~tulyakov/papers/sankaran_icb201818_MFAN.pdf)

### Inferences
- **Two selfies.** Keep both embeddings and take the max score, or average them. Max helps recall and average helps precision. A reasonable rule is that a face enters "Your photos" when the average clears the strict threshold, and "Maybe you" when the max clears a looser one. After the first pass, add the top 3–5 high-quality confirmed event faces to the query template (query expansion). This also bridges the selfie-to-event domain gap: selfie camera, no makeup vs bridal makeup and stage lighting.
- **Context cues are the biggest untapped lever for weddings.** Within one function, guests wear the same outfit. A body/clothing embedding linked to a confident face match can:
  - pull in back-row, profile and occluded shots, which improves recall
  - veto face matches whose clothing clashes within the same function, which improves precision
  Scope body matching to one function, or one time window, as Apple does with "moments".
  - **Licence caution:** many re-ID models and datasets (Market-1501 and similar) are research-only. Commercial use would need a clean model or a cheap colour-histogram/CLIP-style clothing descriptor under a permissive licence.
- **Co-occurrence and the "This is me" graph.** Treat the event's faces as a graph: edges at high similarity, plus same-function body links. Seed it with the guest's confirmed faces and propagate labels only along high-confidence edges (transductive / label propagation). Each "This is me" or "Not me" click adds positive or negative seeds. Negative feedback is valuable: it lets you raise the threshold locally around look-alike relatives.
- **Clustering choice at event scale.** Galleries of 10^4 faces don't need GCN clustering; the GCN repos' licences were not checked either. Choose instead:
  - Chinese Whispers, which is simple and used in dlib
  - HAC with average linkage and a conservative cut
  - HDBSCAN, which handles noise points and is BSD-licensed in scikit-learn
  A two-pass scheme (tight link, then looser merge, as Apple does) is the proven pattern. Since the in-house test showed only ~2 points from clustering, use clusters mainly as the propagation structure for feedback and for the "Maybe you" tier, not as the primary matcher.
- **Per-event adaptive thresholds and score normalisation.**
  - For each query, compute the distribution of similarities to all event faces. Most are impostors, so estimate the impostor tail (mean/std or extreme-value fit) and set the threshold at a target expected false-hit count. For example, keep the expected false hits in "Your photos" below 0.05 per query.
  - This is the event-level analogue of NIST's FPIR-based threshold calibration, and it adapts automatically to galleries with many relatives or poor lighting.
  - Z-norm/T-norm-style normalisation against a cohort of other guests' selfies in the same event also suppresses "hub" faces that match everyone.

### Gaps
- No published measured gain for clothing/body cues in wedding or event face search was found beyond Apple's qualitative statement.
- FaceMap, Chinese Whispers and HDBSCAN face-clustering benchmarks were not retrieved within budget.
- Licences of the learn-to-cluster GCN code were not checked.

## 4. Low-resolution faces (back rows, group shots)

### Takeaway
Tiny faces are the main recall ceiling in large group photos. TinyFace (about 20×16 px average) remains hard: the best 2026 results are about 76% rank-1. Use tiled detection on the original image (already done), quality-gate the tiny faces into "Maybe you", and treat super-resolution with caution.

### Cited Findings
- TinyFace contains 5,139 labelled identities and 169,403 native low-resolution faces, average 20×16 px, with heights of 6–32 px. It was designed for 1:N testing — [TinyFace paper, arXiv 1811.08965](https://arxiv.org/abs/1811.08965)
- A 2026 method (NAM on AdaFace) reaches 75.99% / 79.13% rank-1/rank-5 on TinyFace. ARoFace and DArFace (Swin-B / ResNet-100) do not exceed 75.7% rank-1 — [arXiv 2609.01014](https://arxiv.org/pdf/2609.01014)
- Resolution augmentation during training is an effective low-resolution baseline — [arXiv 2302.05621](https://arxiv.org/pdf/2302.05621)

### Inferences
- Even state-of-the-art models miss about a quarter of tiny faces at rank-1, a closed-set and easier metric. So tiny faces should not enter "Your photos" from the face alone; combine them with body/clothing and co-occurrence cues, or show them in "Maybe you".
- Generative face super-resolution can hallucinate identity features and is risky for precision. Prefer resolution-aware training or fine-tuning (low-resolution augmentation in the AuraFace fine-tune) over super-resolution before embedding. This is an inference: no source measuring super-resolution's harm was retrieved.
- AdaFace code is MIT ([UniFace catalogue](https://huggingface.co/yakhyo/uniface-weights)), but its pretrained weights use MS1M/WebFace data, whose terms may restrict commercial use. Check before using it as a low-resolution teacher.

### Gaps
- No primary source quantifying super-resolution-before-embedding gains or losses on TinyFace was retrieved.

## 5. Human-in-the-loop and relevance feedback

### Takeaway
"This is me" / "Not me" confirmation turns the hardest part of the problem (a 1e-6 FMR operating point) into an interactive one. Confirmed faces expand the query template and seed graph propagation, and rejections add hard negatives. This is a standard relevance-feedback pattern (Rocchio-style query update, as with AQE), not something specific to faces.

### Cited Findings
- Apple assigns new observations against several exemplars per identity and filters false positives so they don't contaminate the gallery. This shows how confirmed exemplars improve later matching — [Apple ML Research](https://machinelearning.apple.com/research/recognizing-people-photos)
- Average query expansion (AQE) is a measurable but smaller gain than k-reciprocal re-ranking in re-ID (50.14 vs 59.87 mAP from a 46.00 baseline) — [Zhong et al. CVPR 2017 summary](https://liner.com/review/reranking-person-reidentification-with-kreciprocal-encoding)

### Inferences
- **UI flow:** "Your photos" (strict, about 99.9% precision) → "Maybe you" (looser band, sorted by score) with a one-tap "This is me / Not me" on each face crop.
  - After 3–5 confirmations, rebuild the query as a quality-weighted mean of the selfies plus the confirmed event faces, then re-search. Each "Not me" adds a negative prototype, and a face is demoted when it is closer to a negative than to the positive template.
  - **DPDP:** confirmed face references can live only for the session or event and must be deleted with the event. Selfies are still deleted right after matching. Showing guests face crops of other people in "Maybe you" is a privacy consideration: show whole photos, or only crops of the candidate face, never other guests' identities.

### Gaps
- No published measured recall gain from user confirmation in event photo apps was found.

## 6. Selfie liveness / anti-spoofing with commercial licences

### Takeaway
MiniFASNet (Minivision Silent-Face-Anti-Spoofing) is Apache-2.0 per its repo sidebar and a third-party weights catalogue. Only the lighter model, TPR 97.8% at FPR 1e-5, is open-sourced; the 99.7% model is not. The threat model for event photo search is low (someone using a printed photo of another guest to get their pictures), so blink liveness plus MiniFASNet is proportionate.

### Cited Findings
- The Silent-Face-Anti-Spoofing repo shows an Apache-2.0 licence, with no statement restricting commercial use of the models. Open APK model: 80×80 input, 84M FLOPs, about 20 ms, TPR 97.8% at FPR 1e-5. The higher-accuracy model (TPR 99.7%) is not open source. Results vary with camera and scenario. The training dataset is not described — [minivision-ai/Silent-Face-Anti-Spoofing](https://github.com/minivision-ai/Silent-Face-Anti-Spoofing)
- A third-party ONNX catalogue lists minifasnet_v1se / v2 as Apache-2.0. Its "do not use these six in a commercial product" warning covers InsightFace ArcFace/SCRFD/age-gender/2d106, not MiniFASNet. It also warns that WIDER FACE (used to train RetinaFace, SCRFD, CenterFace, YOLO-face) is research-only data, and that MS1M-trained weights inherit non-commercial terms — [yakhyo/uniface-weights](https://huggingface.co/yakhyo/uniface-weights)
- An ONNX derivative of MiniFAS exists — [suriAI/face-antispoof-onnx](https://github.com/suriAI/face-antispoof-onnx)

### Inferences
- The training-data provenance of MiniFASNet is undisclosed. The code and weights licence is Apache-2.0, but there is a residual dataset-rights risk. This is the same class of issue as YuNet's WIDER FACE training data; note it in the licence register.
- Keep liveness behind an interface. The existing MediaPipe blink check (Apache-2.0) plus MiniFASNet gives two independent signals.

### Gaps
- The LICENSE file text and weights-specific terms were not read directly.
- No other commercially licensed open passive PAD models were surveyed within budget.

## 7. Demographics, bridal makeup, turbans, veils, sehra

### Takeaway
No public benchmark specifically measures South Asian wedding conditions (bridal makeup, sehra, ghoonghat/veil, turbans). The general literature shows heavy makeup and occlusion cause large accuracy drops when they are absent from training. NIST shows demographic differentials vary widely by algorithm, so the in-house wedding benchmark is the only trustworthy measurement.

### Cited Findings
- NIST NISTIR 8280 (2019) covers 24 countries in 7 regions. Its "South Asia" group includes India, Iran, Iraq and Pakistan. False-match annexes include same-country impostor analysis.
  - NIST found differentials vary by algorithm, and the most equitable 1:N algorithms are also among the most accurate.
  - For 1:1, Asian-developed algorithms did not show the large Asian-vs-Caucasian false-positive gap.
  - [NISTIR 8280](https://nvlpubs.nist.gov/nistpubs/ir/2019/NIST.IR.8280.pdf); [Annex 2](https://pages.nist.gov/frvt/reports/demographics/annexes/annex_02.pdf); [Annex 5](https://pages.nist.gov/frvt/reports/demographics/annexes/annex_05.pdf); [NIST press release](https://www.nist.gov/node/1603646)
- Recognition accuracy "can significantly degrade" on makeup and disguise — [PolyU disguise and makeup study](https://research.polyu.edu.hk/en/publications/recognizing-human-faces-under-disguise-and-makeup/)
- A CVPR 2020 workshop study reports a dramatic drop when test images contain unseen makeup types or occlusions — [MLconf session summary](https://mlconf.com/sessions/challenges-in-real-life-face-recognition-with-heavy-makeup-and-occlusions-on-the-new-benchmark-data-set-example/)
- A Paravision NIST IFPC 2020 deck describes a South Asia-collected test where women wear head coverings (scarves, shawls); no per-condition breakdown — [Paravision IFPC 2020](https://pages.nist.gov/ifpc/2020/presentations/3a_NIST_IFPC_2020_Paravision.pdf)
- Apple reports that a margin-mining loss and diverse data raised worst-subgroup accuracy from 0.23 to 0.86 across its training setups. It also used synthetic mask augmentation for occlusion — [Apple ML Research](https://machinelearning.apple.com/research/recognizing-people-photos)
- A claimed 99.95% accuracy with niqab is a single-paper claim, not a benchmark, and is of the "99.9%" marketing type discussed in section 1 — [TechXplore](https://techxplore.com/news/2022-08-face-recognition-software-veil.html)

### Inferences
- **Highest-risk identities:** the bride (heavy makeup, nath/nose ring, maang tikka, dupatta over the head) and the groom (sehra covering the face, safa/turban). Yet these two are the ones everyone wants. Practical mitigations:
  1. Let the studio tag the couple once, which gives seed exemplars per function.
  2. Propagate within a function by outfit, which is distinctive for the couple.
  3. Fine-tune with occlusion and makeup augmentation, such as synthetic sehra/veil masks, following Apple's mask-augmentation approach.
- **Guest selfie domain gap:** the selfie is taken without makeup, while event photos show makeup and jewellery. Query expansion from confirmed event faces (section 5) is the main fix.
- **Monitoring:** report recall/precision by occlusion type and by gender in the in-house benchmark (aggregate counts only), not a single number.

### Gaps
- No dataset or benchmark of South Asian wedding attire/occlusion was found.
- The NIST per-country false match values for India were not extracted from the annexes.
- No sehra- or turban-specific recognition study was found.
