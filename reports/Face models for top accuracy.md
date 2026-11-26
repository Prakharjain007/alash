# Win precision with context, not new models

No commercially clean model beats our current stack by much, so the gains we still need will come from how we use the models, not from switching them. Among recognisers whose weights we may legally sell, **AuraFace-v1 is the only one in the top size class (ResNet-100)**. Everything that scores higher, from InsightFace buffalo_l to AdaFace, TopoFR and LVFace, is trained on research-only data. Detection looks the same: our tiled YuNet "FaceFinder" (81.3% WIDER AP on our test) already sits near SCRFD-10G territory, and every strong rival is either non-commercial, copyleft, or trained on the same non-commercial WIDER FACE data as YuNet. Cloud APIs do not fit a ₹10,000-per-year plan. AWS Rekognition would cost about **₹1,390 for a single 15,000-photo wedding**, Azure's identification feature is closed to small customers, and Google offers no face matching at all. "99.9% accuracy" in competitor marketing is almost certainly a pair-matching score on an easy celebrity test (LFW). On that test we measure 99.50%, and even the licensed InsightFace model tops out near 99.83%. The number that matters for a guest is different: how many of their photos we find while showing almost no strangers' photos. We already measure **77.2% of a guest's photos found at 99.9% precision** in simulation. The realistic goal is to hold 99.9% precision in "Your photos" and push recall up with quality gating, per-event thresholds, "This is me" feedback and same-outfit cues within a function.

## "99.9% accuracy" is an easy-test number, not a search number

Marketing figures like Kwikpic's 99.9% ([Acciopix](https://acciopix.com/blog/best-ai-photo-sharing-apps-2026)) and FotoOwl's 99.8% ([findme.photo](https://findme.photo/blog/fotoowl-review-pixieset-alternative)) come with no method and no audit. They read like LFW scores. LFW asks whether two mostly frontal celebrity photos show the same person, with half the pairs matching. That test is saturated: **99.8% on LFW means only 12 of 6,000 pairs are wrong** ([arXiv 2405.15965](https://arxiv.org/html/2405.15965v1)), which is why researchers moved to harder tests such as IJB-C ([KappaFace](https://arxiv.org/pdf/2201.07394)).

A wedding search is a much harder problem. One selfie is compared against every face in the event, and a typical event holds tens of thousands of faces. Our own simulated event had 423 guests and 9,631 faces. If a guest truly appears in about 60 photos, 99.9% precision allows only about 0.06 wrong photos per search. Against 20,000 strangers' faces, that means each single comparison may wrongly match **no more than about 3 times in a million**. That is the strictest corner of the research benchmarks, and our photos are worse than theirs (back rows, blur, stage light, bridal makeup). Relatives make it harder still, because siblings and cousins look far more alike than random strangers. These estimates are our own arithmetic, not a published figure.

| What "accuracy" can mean | What it measures | Where we stand | Useful for us? |
|---|---|---|---|
| LFW pair accuracy | Are these two clean photos the same person? | 99.50% (our eval); 99.56% third-party ([ZenTrainer](https://huggingface.co/nynxz/Zentrainer)) | No. Saturated and easy |
| TAR at a fixed false-match rate | Share of true pairs accepted while strangers pass at a set rate | TAR@1e-3 of 0.566 on our wedding set (after fine-tune) | Partly. The event needs about 1e-6, not 1e-3 |
| 1:N search (FNIR at FPIR) | Missed true matches at a set false-alarm rate, as NIST reports ([NIST FRTE 1:N](https://pages.nist.gov/frvt/html/frvt1N.html)) | Not measured | Closer to our case |
| Event recall at fixed precision | Share of a guest's photos found, with at most 1 in 1,000 wrong | 77.2% at 99.9% precision; 93.4% at 99% (simulated) | **Yes. This is the product number** |

So can we reach "99.9%"? It depends on which 99.9%. **99.9% precision in "Your photos" is achievable now**, because a strict threshold buys it at the cost of recall. **99.9% recall is not achievable** by anyone: even the best research models identify only about 76% of tiny (20×16 px) faces correctly on the TinyFace test ([arXiv 2609.01014](https://arxiv.org/pdf/2609.01014)), and back-row guests are exactly those faces. A 99.9% LFW score is out of reach for every clean model we found, and it would mean little anyway. An honest public claim reads like "about X% of your photos found automatically, with fewer than 1 wrong photo in 1,000", backed by our own wedding benchmark. FotoOwl itself admits no vendor publishes an audited figure ([FotoOwl](https://fotoowl.ai/blogs/face-recognition-software-ranked-by-accuracy-in)), so a published method would set us apart.

One more caution: our 77.2% and 93.4% come from a simulated event. Real weddings, with veils, sehras and dim mehndi lighting, will score lower until we measure them.

## AuraFace is the only top-class recogniser we may legally sell

The open-model ceiling is about **98% TAR at a 1-in-10,000 false-match rate on IJB-C** (TopoFR, UniFace, PartialFC and UniTSFace, all trained on WebFace42M) ([TopoFR paper](https://arxiv.org/html/2410.10587); [survey, arXiv 2505.24247](https://arxiv.org/abs/2505.24247)). Every one of those models is trained on web-scraped celebrity data with research-only terms. MS-Celeb-1M was withdrawn by Microsoft and forbids derivatives ([arXiv 2108.02922](https://ar5iv.labs.arxiv.org/html/2108.02922)). Glint360K is built from it ([arXiv 2204.10149](https://arxiv.org/pdf/2204.10149.pdf)), and WebFace has no commercial licence ([WebFace260M paper](https://ibug.doc.ic.ac.uk/media/uploads/documents/webface260m_a_benchmark_for_million-scale_deep_face_recognition.pdf)). An MIT label on the code does not clean the weights: AdaFace's hosted weights tell users to "follow the license of the training dataset" ([CVLFace](https://huggingface.co/minchul/cvlface_adaface_ir101_webface4m)).

| Recogniser | Hard-pose score (CFP-FP) | IJB-C 1e-4 | Weights licence | Verdict |
|---|---|---|---|---|
| **AuraFace-v1 R100** (ours) | 95.19 card ([AuraFace](https://huggingface.co/fal/AuraFace-v1/blame/main/README.md)); 94.66 our eval | not published | Apache-2.0; trained on an undisclosed "commercial dataset" | **Keep. Best clean option** |
| OpenCV SFace (MobileFaceNet) | not published; LFW about 99.4 ([opencv_zoo](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface)) | not published | Apache-2.0, data unstated; an open issue questions it ([#313](https://github.com/opencv/opencv_zoo/issues/313)) | Weaker fallback |
| dlib ResNet | LFW 99.38 only | not published | Public domain ([dlib-models](https://github.com/davisking/dlib-models)) | Too old |
| InsightFace buffalo_l / antelopev2 | ArcFace R100-class ≈ 98–99 | 97.25 for buffalo_l ([model_zoo](https://github.com/deepinsight/insightface/tree/master/model_zoo)) | Non-commercial; paid licence at "Custom" price ([InsightFace](https://www.insightface.ai/solutions/face-recognition-licensing)) | Only paid upgrade path |
| AdaFace, TopoFR, UniFace, TransFace, MagFace | 98.4–99.3 | 95.8–98.0 ([survey](https://arxiv.org/abs/2505.24247)) | Data research-only | Not usable |
| LVFace, EdgeFace, GhostFaceNets | high | LVFace 97.70 | Non-commercial ([EdgeFace](https://huggingface.co/anjith2006/edgeface); [GhostFaceNets](https://github.com/HamadYA/GhostFaceNets)) | Not usable |
| Synthetic-data models (Vec2Face, DCFace, etc.) | Vec2Face 88.97 vs 96.91 real ([survey](https://arxiv.org/abs/2505.24247)) | far lower at strict rates ([arXiv 2512.05928](https://arxiv.org/pdf/2512.05928)) | Generators mostly trained on WebFace, so contestable | Not yet good enough |

Where AuraFace trails is **side-on faces**. Its CFP-FP of about 95 is roughly 4 points below the Glint360K/WebFace models (99.0–99.2). Candid wedding shots are full of turned heads, so this gap matters more than its near-perfect LFW score. Two cheap facts point to where to look first. Our own eval sits below the model card on CFP-FP (94.66 vs 95.19) and AgeDB (95.13 vs 96.10). A third party running the same AuraFace weights through a different pipeline got only 96.9% on LFW ([LibreYOLO](https://huggingface.co/LibreYOLO/librefacerec-l)). Face alignment and cropping clearly move the numbers, so checking our YuNet landmarks against the standard 5-point ArcFace template is the cheapest accuracy fix available.

Fine-tuning is the second lever, and it keeps the licence clean as long as the data is ours and consented. Our gain (TAR@1e-3 from 0.508 to 0.566, 11% relative) is in line with published domain-adaptation results of about +9 points at the same operating point ([arXiv 2205.13937](https://arxiv.org/html/2205.13937v1)). No study shows how the gain grows with the number of identities, so more consented data is a bet, not a certainty. Large foundation models (DINOv2, CLIP) give no advantage at scale ([survey](https://arxiv.org/abs/2505.24247)).

Indian faces are not the main risk, but our conditions are. NIST groups India under "South Asia". It finds that demographic gaps vary by algorithm, and that the most accurate algorithms tend to be the fairest ([NISTIR 8280](https://nvlpubs.nist.gov/nistpubs/ir/2019/NIST.IR.8280.pdf)). On InsightFace's race-split test, buffalo_l scores South Asian 93.16 against Caucasian 94.70 ([model_zoo](https://github.com/deepinsight/insightface/tree/master/model_zoo)). The AuraFace card itself warns it "may not extensively cover all ethnicities" ([AuraFace](https://huggingface.co/fal/AuraFace-v1/blame/main/README.md)). Heavy makeup and unseen occlusions cause large drops ([PolyU](https://research.polyu.edu.hk/en/publications/recognizing-human-faces-under-disguise-and-makeup/)), and no public benchmark covers sehras, ghoonghats or bridal jewellery. Only our own wedding set can measure that.

The paid upgrade is InsightFace. Its higher profile accuracy would likely lift recall, but the price is unpublished. Get the quote, then test it on our benchmark behind the existing `FaceEmbedder` interface before deciding.

## Our tiled YuNet already matches the strongest clean detectors

Detection has the same licence trap one layer down. **Nearly every public face detector, YuNet included, is trained on WIDER FACE**, which Hugging Face lists as CC BY-NC-ND 4.0 ([HF wider_face](https://huggingface.co/datasets/wider_face/blob/main/wider_face.py)). YuNet's own labels were derived from InsightFace's SCRFD ([libfacedetection.train](https://github.com/ShiqiYu/libfacedetection.train)). YuNet's code and weights are MIT ([opencv_zoo](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet)), so the licence text allows commercial use. Whether weights inherit a dataset's terms is legally unsettled. Record this as a residual risk for counsel, the same class of risk as AuraFace's undisclosed data, not as a blocker.

| Detector | WIDER Hard AP (single scale, 640 px) | Licence | Verdict |
|---|---|---|---|
| **FaceFinder** (YuNet + native tiles + mirror + box fusion) | 81.3% overall, 67.7% tiny (our 1,000-image test) | MIT weights; WIDER data risk | **Keep** |
| YuNet plain | 72.3% (ours); 70.8–75.0 published ([opencv_zoo](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet)) | as above | Baseline |
| SCRFD-10G / 34G | 83.05 / 85.29 ([insightface](https://github.com/deepinsight/insightface)) | Non-commercial; covered by a paid InsightFace licence | Upgrade only with the licence |
| YOLO5Face v5l | 86.13 ([yolov5-face](https://github.com/deepcam-cn/yolov5-face)) | GPL-3.0 | Avoid |
| YOLOv8/11-face | 79–85 | AGPL-3.0 (Ultralytics) | Not cleared |
| RetinaFace-R50 (biubug6) | 84.43 at original scale ([repo](https://github.com/biubug6/Pytorch_Retinaface)) | MIT repo, InsightFace landmark labels | Same risk, slow on CPU |
| MediaPipe BlazeFace full-range | not published | Apache-2.0, Google's own data ([model card](https://storage.googleapis.com/mediapipe-assets/MediaPipe%20BlazeFace%20Model%20Card%20(Full%20Range).pdf)) | Fully clean but built for faces within about 5 m |

These numbers do not line up perfectly. WIDER scores swing by over 20 points with test settings: the same RetinaFace weights score 64.17 at 640 px and 89.60 with tuned test scales ([YOLO5Face](https://github.com/deepcam-cn/yolov5-face); [biubug6](https://github.com/biubug6/Pytorch_Retinaface)). Our plain-YuNet figure matching its published one suggests our harness is close to the "Hard" scale, so FaceFinder lands roughly at SCRFD-10G level. On 24 MP originals the limit is mostly **face size, not model strength**. YuNet works on faces of about 10–300 px ([opencv_zoo](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet)), which is why tiling helped us so much. Tiling would help a stronger detector just as much, so the real gap is smaller than the table suggests.

The next detection gain is proven elsewhere. SAHI found that slicing at test time adds 5–7 AP, and that **also training on slices lifts the total gain to 12.7–14.5 AP** ([SAHI, arXiv 2202.06934](https://arxiv.org/pdf/2202.06934)). That was on aerial images, not faces, but the mechanism is the same. A tile-aware fine-tune of YuNet on clean or consented data is the best gain-per-risk step. The fully clean long-term route is to train our own detector on a permissive architecture with commercially usable data. No such public face detector exists today. No measured gain from super-resolution before detection was found, so skip it.

## Cloud APIs and enterprise SDKs break the ₹10,000 budget

At ₹10,000 per studio per year, a studio shooting 15 weddings brings in roughly ₹670 per wedding for everything. Rekognition alone costs more than that.

| Option | Cost per wedding (our estimate) | Blocking issues |
|---|---|---|
| **Self-hosted (current)** | CPU minutes; no per-call fee | None; we own the tuning |
| AWS Rekognition, Mumbai | 5,000 photos ≈ ₹480; 15,000 ≈ ₹1,390; 30,000 ≈ ₹2,750, at $0.001 per image ([AWS pricing](https://aws.amazon.com/rekognition/pricing/)). Mumbai's price list is about 25% higher ([AWS ap-south-1 price list](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonRekognition/current/ap-south-1/index.csv)) | Minimum face of 40 px at 1080p, scaled up for bigger images ([AWS quotas](https://docs.aws.amazon.com/rekognition/latest/dg/limits.html)), so back rows are missed unless we tile and pay more. 5 TPS default in Mumbai ([AWS endpoints](https://docs.aws.amazon.com/general/latest/gr/rekognition.html)). Uses customer inputs for training unless we opt out ([FAQ](https://aws.amazon.com/rekognition/faqs/)). No published accuracy figure |
| Azure Face | about $120 for a 30,000-photo wedding at about $1 per 1,000 calls (unverified third-party rate) | Identification only for "customers managed by Microsoft" ([Microsoft Learn](https://learn.microsoft.com/en-us/legal/cognitive-services/computer-vision/limited-access-identity)) |
| Google Cloud Vision | n/a | Detects faces but cannot recognise people ([Google pricing](https://cloud.google.com/vision/pricing)) |
| Face++ | about $0.002 per call (old, unverified) ([dev.to](https://dev.to/sightradar/best-face-recognition-apis-in-2026-7-options-ranked-for-photo-search-and-face-matching-32h1)) | China-hosted; DPDP and reputation risk |
| Luxand | $39/month for 10,000 requests ([ai-engine.net](https://ai-engine.net/blog/best-face-recognition-apis)) | Cannot cover one large wedding |
| NEC, Idemia, Paravision, Cognitec SDKs | Quote only | Sized for governments; top NIST scores are on visa and mugshot photos ([Biometric Update](https://www.biometricupdate.com/202609/new-nist-frte-1n-results-illustrate-facial-recognition-accuracys-multidimensionality)) |
| HyperVerge (India) | Quote only | Strong NIST history, but built for KYC, not event search ([Biometric Update](https://www.biometricupdate.com/202603/hyperverge-wins-indiaai-face-authentication-challenge)) |

NIST's best vendors miss only 0.06–0.30% of true pairs on visa and border photos, but kiosk-style captures, which are closer to candid photos, run 0.53–3.7% ([Biometric Update](https://www.biometricupdate.com/202609/nist-frte-11-update-shows-shifting-leaders-persistent-demographic-disparities)). Even a top commercial engine would not give 99.9% recall on wedding candids. Serious event platforms appear to self-host: Pic-Time says its selfie search runs on an in-house model with no third-party providers ([Pic-Time](https://blog.pic-time.com/blog/selfie-search-for-client-galleries)). Self-hosting also keeps the faceprints of guests who never consented off third-party servers, which matters under DPDP. Rekognition is worth keeping only as an outside benchmark on a small labelled sample, with the AI-services opt-out set first.

## The remaining gains come from around the model

Because no clean model swap is available, the techniques around the model decide our accuracy. On a strong embedding, the classic search tricks give modest gains; our own query expansion and clustering added about 2 points. The bigger levers are those that use what a wedding uniquely offers: outfits, functions, and a guest willing to tap "This is me".

| Technique | Evidence | Licence | Expected effect for us |
|---|---|---|---|
| **Quality gating** (strict threshold for poor faces; poor faces go to "Maybe you") | Quality-weighted features beat plain averages ([C-FAN](https://arxiv.org/pdf/1902.07327)); MagFace's embedding size tracks quality ([MagFace](https://openaccess.thecvf.com/content/CVPR2021/html/Meng_MagFace_A_Universal_Representation_for_Face_Recognition_and_Quality_Assessment_CVPR_2021_paper.html)) | Embedding norm: free. OFIQ: MIT, the ISO reference tool ([BSI](https://www.bsi.bund.de/dok/OFIQ1-e)). eDifFIQA: MIT ([catalogue](https://huggingface.co/yakhyo/uniface-weights)). CR-FIQA: **non-commercial** ([GitHub](https://github.com/fdbtrs/cr-fiqa)) | Biggest precision lever. Lets "Your photos" loosen for sharp faces |
| **Per-event threshold calibration** | NIST sets thresholds by false-alarm rate, not a fixed score ([NIST FRTE 1:N](https://pages.nist.gov/frvt/html/frvt1N.html)) | Our own code | Adapts to events full of relatives or bad light |
| **Two selfies + query expansion** | AWS recommends aggregated "user vectors" ([AWS blog](https://aws.amazon.com/blogs/machine-learning/improve-accuracy-of-amazon-rekognition-face-search-with-user-vectors)); Apple matches against several examples per person ([Apple ML](https://machinelearning.apple.com/research/recognizing-people-photos)) | Our own code | Bridges the gap between a plain selfie and a made-up event face |
| **"This is me" / "Not me" feedback** | Standard relevance feedback; Apple filters confirmed examples to avoid contamination ([Apple ML](https://machinelearning.apple.com/research/recognizing-people-photos)) | Our own code | Each "Not me" raises the bar around a look-alike relative |
| **Same-outfit cues within one function** | Apple links face and upper-body embeddings within a "moment", then merges across moments, which "increas[es] recall significantly" ([Apple ML](https://machinelearning.apple.com/research/recognizing-people-photos)) | Re-ID datasets are mostly research-only; use a simple colour descriptor or a cleanly licensed model | Largest untapped recall gain, especially for profiles and back rows |
| Two-pass clustering (tight, then loose) | Apple's pattern; GCN clustering is overkill at 10,000 faces ([learn-to-cluster](https://github.com/yl-1993/learn-to-cluster)) | HDBSCAN (BSD), HAC | Structure for propagating feedback, not the main matcher |
| k-reciprocal re-ranking | +13.9 mAP on a weak person re-ID baseline ([Zhong et al.](https://openaccess.thecvf.com/content_cvpr_2017/papers/Zhong_Re-Ranking_Person_Re-Identification_CVPR_2017_paper.pdf)) | Our own code | Small on a strong embedding; low priority |
| Liveness: blink + MiniFASNet | MiniFASNet open model: 97.8% caught at a 1-in-100,000 false-reject rate ([Silent-Face](https://github.com/minivision-ai/Silent-Face-Anti-Spoofing)) | Apache-2.0; training data undisclosed | Proportionate for a low-stakes threat |

Each of these needs to be applied with care. **Quality gating** works only if AuraFace's raw embedding size actually tracks face quality, as MagFace was trained to do. Validate that in the simulation before relying on it. On the selfie side, a quality check that asks for a retake when the selfie is blurred or turned costs nothing and improves every match after it.

**Per-event calibration** works like this: for each search, look at the scores against everyone in the event. Most of them are strangers, so their spread tells us where a "surprisingly high" score starts. Set the "Your photos" cut where the expected number of wrong photos stays below about 0.05. Normalising each guest's scores against the other guests' selfies also stops "hub" faces that score high against everyone.

**The two-selfie rule** should be: a face enters "Your photos" when the average score of both selfies clears the strict line, and "Maybe you" when the better single score clears a looser line. Then add the 3–5 best confirmed event faces to the search and run it again.

**Outfit cues** must stay inside one function or time window, because guests change clothes between haldi and sangeet. A confident face match can then pull in that person's turned-away shots, and a clashing outfit can veto a false face match.

**The couple deserves special handling.** The bride (makeup, nath, dupatta) and groom (sehra, safa) are the hardest faces and the most wanted. Having the studio tag them once per function gives seed examples that outfit cues can spread.

TinyFace results (about 76% correct at best) mean **faces under about 24 px should never enter "Your photos" on face evidence alone**. Show them in "Maybe you", or combine them with outfit cues. Resolution-aware training beats generative super-resolution, which can invent facial detail ([arXiv 2302.05621](https://arxiv.org/pdf/2302.05621)).

## Recommended stack and ranked next steps

The recommended stack keeps our current pipeline and adds the layers above:

| Layer | Recommendation |
|---|---|
| Detection | FaceFinder (YuNet tiles + mirror + box fusion) on originals. Later, a tile-aware fine-tune on consented data |
| Recognition | AuraFace glintr100 with mirror-averaged embeddings, alignment checked, fine-tuned further on consented wedding data with low-resolution and makeup/occlusion augmentation |
| Quality | Embedding norm + detector confidence + face size; optionally eDifFIQA-T or OFIQ components; selfie retake prompt |
| Matching | Event-scoped search, per-event calibrated thresholds, two-selfie average/max rule, query expansion |
| Context | Same-function outfit descriptor linked to confident face matches; studio tags the couple |
| Feedback | "This is me" / "Not me" as positive and negative examples, deleted with the event |
| Liveness | MediaPipe blink + MiniFASNet, plus event PIN gating |
| Cloud | None by default; Rekognition only as an outside benchmark |
| Paid option | InsightFace buffalo_l licence, tested behind the interface only if the quote fits |

The next steps, ranked by gain for the effort:

| Rank | Step | Why now |
|---|---|---|
| 1 | Make event precision/recall the headline metric. Break results down by face size, occlusion and gender, as counts only | Everything else is judged by it; it also gives us an honest public claim |
| 2 | Check alignment against the ArcFace 5-point template | Our CFP-FP/AgeDB sit 0.5–1 point below the model card; a cheap fix |
| 3 | Quality-gated thresholds and a selfie retake prompt | Biggest precision lever; nearly free |
| 4 | Per-event threshold calibration and score normalisation | Handles relatives and poor light automatically |
| 5 | Query expansion from "This is me", with "Not me" as negatives | Fixes the selfie-to-makeup gap with the guest's help |
| 6 | Same-function outfit cues and studio tagging of the couple | Largest untapped recall gain for profiles and back rows |
| 7 | Larger AuraFace fine-tune with low-res and occlusion augmentation | Proven direction (+11% relative so far); keeps the licence clean |
| 8 | Ask InsightFace for a quote; A/B test buffalo_l if the price fits | Only real model upgrade; about 4 points better on side-on faces |
| 9 | Tile-aware detector fine-tune on consented data | SAHI shows training on slices roughly doubles the tiling gain |
| 10 | Add MiniFASNet beside blink liveness | Cheap second signal |
| 11 | Licence register: WIDER FACE (YuNet), AuraFace data, MiniFASNet data | Residual data risks counsel should sign off |

## Conclusion

The search for a better clean model ends where it started. AuraFace and a tiled YuNet are already at or near the top of what we may legally sell. Rivals claiming 99.9% are quoting an easy test that even licensed InsightFace models do not quite reach. That shifts the competition from "who has the best model" to "who uses wedding context best". Outfits within a function, the guest's own confirmations, per-event thresholds and quality-aware tiers are all things a generic API or a competitor's black box does not exploit. They cost us engineering time, not per-photo fees, which suits a ₹10,000 plan.

The honest product promise is a precision promise with a measured recall, not a single accuracy figure: almost nothing wrong in "Your photos", most of your photos found, and the rest one tap away in "Maybe you". Getting there depends less on research than on a labelled Indian wedding benchmark we trust. Until real weddings, not simulations, back our 77% and 93% figures, we should not publish any accuracy number.
