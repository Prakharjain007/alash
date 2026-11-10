# Managed and Self-Hosted Face Recognition APIs, plus India Compliance, for a Wedding/Event Photo-Search SaaS (2025-2026)

Reference workload ("one event"): index 3,000 photos with about 10 faces each (about 30,000 face vectors), then run 300 selfie searches.
Exchange rate assumption: **1 USD = INR 88**. This is an approximate 2025-2026 rate that I did not source. Re-check it before quoting INR figures.
Research date: November 2026. Prices come from live official pricing feeds where possible.

---

## 1. AWS Rekognition: pricing, Mumbai/Hyderabad availability, limits, per-event cost

### Takeaway
Rekognition is the cheapest and simplest managed option for this workload, and it runs in Mumbai (ap-south-1). Mumbai prices are 25% above US East. One event costs about **US$4.49 (about INR 395)** in Mumbai, plus about US$0.36 (about INR 32) per month to keep the 30,000 face vectors. Rekognition is **not** listed in Hyderabad (ap-south-2).

### Cited Findings
- **Which operations fall in which billing group.** Group 1 covers AssociateFaces, CompareFaces, DisassociateFaces, IndexFaces, SearchFacesByImage, SearchFaces, SearchUsersByImage and SearchUsers. Group 2 covers DetectFaces, DetectLabels, DetectModerationLabels, DetectText, RecognizeCelebrities and DetectProtectiveEquipment. Running several APIs on one image counts as several images. — [AWS Rekognition pricing](https://aws.amazon.com/rekognition/pricing/)
- **US East (N. Virginia) per-image prices, Group 1:**
  - first 1M images per month: $0.0010
  - 1M–5M: $0.0008
  - 5M–35M: $0.0006
  - above that: $0.0004
  - Group 2 bottoms out at $0.00025.
  - Face metadata storage is $0.00001 per face vector per month, and the same per user vector, prorated.
  - The table did not render on the page. These figures were inferred from the page's worked examples. — [AWS Rekognition pricing](https://aws.amazon.com/rekognition/pricing/)
- **Asia Pacific (Mumbai) prices from the AWS Price List API (ap-south-1, effective 2026-06-01):**
  - Group 1 (IndexFaces, SearchFacesByImage, CompareFaces) and Group 2 (DetectFaces): **$0.00125 per image** for 0–1M per month, $0.0010 for 1M–5M, $0.00075 for 5M–35M.
  - Above 35M: Group 1 is $0.0005 and Group 2 is $0.0003125.
  - **Face storage: $0.000012 per face per month** ($0.012 per 1,000 faces per month). — [AWS Price List, ap-south-1 Rekognition offer file](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonRekognition/current/ap-south-1/index.csv)
- **Face Liveness (StartFaceLivenessSession):**
  - Mumbai: $0.018 per check for the first 500K, $0.015 from 500K to 3M, $0.012 above 3M. — [AWS Price List ap-south-1](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonRekognition/current/ap-south-1/index.csv)
  - US East: $0.015, $0.0125 and $0.010 for the same tiers. — [AWS Rekognition pricing](https://aws.amazon.com/rekognition/pricing/)
- **Free tier.** 1,000 images per month each for Group 1 and Group 2, plus 1,000 stored face vectors per month, for 12 months. New customers from 15 July 2025 can get up to $200 in Free Tier credits. — [AWS Rekognition pricing](https://aws.amazon.com/rekognition/pricing/)
- **Regions.** The Rekognition Image endpoint list includes **Asia Pacific (Mumbai) ap-south-1**. Asia Pacific (Hyderabad) ap-south-2 is **not listed**. — [AWS Rekognition endpoints and quotas](https://docs.aws.amazon.com/general/latest/gr/rekognition.html)
- **Default throughput quotas in Mumbai:** 5 TPS for IndexFaces, SearchFaces, SearchFacesByImage and SearchUsersByImage; 25 TPS for DetectFaces and CompareFaces; 5 TPS for Face Liveness, with 15 concurrent sessions. US East and Oregon allow 50 TPS for IndexFaces. You can request increases. — [AWS Rekognition endpoints and quotas](https://docs.aws.amazon.com/general/latest/gr/rekognition.html)
- **IndexFaces limits.** It returns no more than 100 detected faces per image, even if MaxFaces is set higher. Model v1.0 indexed only the 15 largest faces; later models index the 100 largest. Lowest-quality faces are dropped first, then the smallest.
  - QualityFilter options are NONE, AUTO (the default), LOW, MEDIUM and HIGH.
  - Faces that are too small, blurry, dark or extremely posed come back as UnindexedFaces.
  - Rekognition stores feature vectors, not face images.
  - Input must be JPEG or PNG, sent as bytes or an S3 object.
  - Source: [IndexFaces API reference](https://docs.aws.amazon.com/rekognition/latest/APIReference/API_IndexFaces.html)

### Per-event cost (calculation)
IndexFaces is billed **per image, not per face**, so 10 faces in one photo is one Group 1 charge.

| Item | Mumbai (ap-south-1) | US East |
|---|---|---|
| IndexFaces, 3,000 images | 3,000 × $0.00125 = **$3.75** | $3.00 |
| SearchFacesByImage, 300 selfies | 300 × $0.00125 = **$0.375** | $0.30 |
| Storage, 30,000 faces for 1 month | 30,000 × $0.000012 = **$0.36 per month** | $0.30 per month |
| **Total, first month** | **≈ $4.49 ≈ INR 395** | ≈ $3.60 ≈ INR 317 |
| Optional: DetectFaces quality check on each selfie | +$0.375 | +$0.30 |
| Optional: Liveness on each selfie | +300 × $0.018 = $5.40 | +$4.50 |

- All of this falls in the first price tier. At about 220 events per month (about 1M images), you move into the next tier.
- Deleting the collection after an event (for example after 30–90 days) caps storage at a few rupees per month.

### Inferences
- **SearchFacesByImage searches only the largest face in the input image.** That is fine for selfies; that is my understanding of the API, not checked on the SearchFacesByImage page in this session.
- **Indexing speed.** At the default 5 TPS in Mumbai, 3,000 IndexFaces calls take at least about 10 minutes per account. Parallel events would need a quota increase.
- **Liveness probably isn't worth it here.** Its per-check cost is about 14× a search, and it is unnecessary unless guests could spoof a selfie to find someone else's photos.

### Gaps
- I did not find an AWS statement on whether face vectors and images stay inside ap-south-1. That is generally the case for regional services, but it was not verified here.
- I did not fetch AWS accuracy claims or NIST FRVT results for Rekognition.

---

## 2. Azure AI Face: Limited Access, pricing, India regions, per-event cost

### Takeaway
Azure Face is priced in Central India and has per-face storage. However, identification and verification (and in practice face search) are **Limited Access**: only customers "managed by Microsoft" (working directly with a Microsoft account team), for approved use cases. An early-stage SaaS is unlikely to qualify. Even if approved, per-face add calls make indexing roughly **7× more expensive than Rekognition**, about **US$34 per event**.

### Cited Findings
- **Who can get Limited Access.**
  - Face identification and verification require a registration form, and are available only on the Standard (S0) and Enterprise (E0) tiers, not Free (F0).
  - Face Detection needs no registration.
  - Access is at Microsoft's "sole discretion", follows a vetting process, and is "available only to customers managed by Microsoft, defined as those customers and partners who are working directly with Microsoft account teams".
  - Customers must pick an approved use case and may have to reverify periodically.
  - Use by or for US police has been prohibited since 11 June 2020.
  - The page was last updated 2025-10-15 or 2026-10-19 (metadata). — [Microsoft Learn: Limited Access features of Face](https://learn.microsoft.com/en-us/legal/cognitive-services/computer-vision/limited-access-identity)
- **Central India prices (Azure Retail Prices API, product "Azure Vision - Face"):**
  - Standard transactions: **$1.00 per 1,000** for 0–1M, $0.80 for 1M–5M, $0.60 for 5M–100M, $0.40 above 100M.
  - **Face Storage: $0.01 per 1,000 faces per month.**
  - Liveness: $15 per 1,000. Liveness with Verification: $15.50 per 1,000.
  - Commitment units P1, P2 and P3 cost about $135, $245 and $355 per day, with overage at $1.00, $0.80 and $0.65 per 1,000.
  - There is also a "Standard Faces" meter at $1.00 per 1M whose meaning is unclear.
  - Source: [Azure Retail Prices API, centralindia, Face](https://prices.azure.com/api/retail/prices?$filter=contains(productName,'Face')%20and%20armRegionName%20eq%20'centralindia')
- **The official pricing page did not render prices in search.** It shows tiers of 0–1M, 1–5M, 5–100M and 100M+ per 1,000 transactions, plus Face Storage per 1,000 faces per month. — [Azure Face API pricing page](https://azure.microsoft.com/en-us/pricing/details/cognitive-services/face-api/)

### Per-event cost (inference; the call pattern is my assumption)
This assumes Detect, then an AddFace call to a LargeFaceList for each face, then FindSimilar per selfie.

| Item | Calls | Cost |
|---|---|---|
| Detect on 3,000 photos | 3,000 | |
| AddFace, one call per face | ~30,000 | |
| Indexing subtotal | ~33,000 | **$33** |
| Selfies: Detect + FindSimilar | 300 + 300 = 600 | **$0.60** |
| Storage, 30,000 faces | | **$0.30 per month** |
| **Total** | | **≈ $33.9 ≈ INR 2,980** |

If Azure allowed batch persistence without a call per face, the cost would drop to about $4. I did not verify that.

### Inferences
- **Azure is effectively unavailable to a new Indian startup** without a Microsoft account-team relationship. Treat it as a fallback at best.
- **Region.** Central India has the Face meters. Other Indian regions (South India, West India, Jio India) were not checked.

### Gaps
- I did not verify that the FindSimilar and LargeFaceList operations fall under Limited Access. Identification and verification are explicitly limited; FindSimilar is very likely treated the same way.
- I did not research the 2022–2026 retirement history in this session (for example removal of emotion, gender and age attributes, or the 2024 SDK/API version changes). Not covered.
- No accuracy claims were fetched.

---

## 3. Google Cloud Vision: detection only

### Takeaway
Google Cloud Vision **cannot** recognise or identify faces. It only detects them and returns attributes, so it is useless for selfie-to-photo matching. Google has no first-party face recognition API.

### Cited Findings
- Google's docs say: "The Cloud Vision API doesn't support facial recognition or individual identification." By default the API returns 10 results (maxResults). — [Google Cloud Vision: Detect faces](https://docs.cloud.google.com/vision/docs/detecting-faces)

### Gaps
- I did not check whether Vertex AI or another Google product offers face embeddings. I am not aware of one.

---

## 4. Third-party managed APIs (Face++, Luxand.cloud, Kairos, SkyBiometry, Betaface, Clarifai, Imagga, Sightengine)

### Takeaway
None of these has a confirmed India region. Public pricing is opaque (Face++) or plan-based with small face-storage caps (Luxand). Kairos's per-call price would be ruinous at this volume if it is current. For a DPDP-conscious Indian SaaS, none beats Rekognition Mumbai on cost or data residency, based on what I could verify.

### Cited Findings
- **Face++ (Megvii):**
  - Pricing models are Free (to try all services), Pay-As-You-Go, Daily/Monthly QPS-based plans, and Licensing.
  - The pricing tables did not render, so I could not get per-call or FaceSet storage prices. — [Face++ pricing](https://www.faceplusplus.com/v2/pricing/)
  - Face Search (1:N) requires storing face metadata in a "FaceSet", which holds face attributes, not images. — [Face++ Face Search](https://www.faceplusplus.com/face-searching/)
  - Aggregator listings claim "from $100/day". That figure is unreliable. — [SourceForge listing](https://www.sourceforge.net/software/product/Face-Plus-Plus)
- **Luxand.cloud plans (monthly price / API requests / faces stored):**

  | Plan | Price | Requests | Faces stored |
  |---|---|---|---|
  | Start | $9 | 1,500 | 500 |
  | Lite | $19 | 5,000 | 1,500 |
  | Basic | $39 | 10,000 | 2,500 |
  | Pro | $99 | 200,000 | 6,000 |
  | Business | $249 | 500,000 | 18,000 |
  | Enterprise | $1,949 | 2,500,000 | 54,000 |

  Overage price and data location are not stated. — [Luxand.cloud pricing](https://luxand.cloud/pricing)
- **Kairos:**
  - Still marketed, with an on-premises option. Its own page shows "$0.50 per call" with 100 free transactions. — [Kairos (face.kairos.com)](https://face.kairos.com/fw)
  - Third-party listings conflict, for example $49 per month or $99 per month plans. — [GoodFirms](https://www.goodfirms.co/software/kairos)
  - I found no evidence of a shutdown or acquisition.
- **Tencent Cloud** (reference only): face search and compare is billed in tiers from $0.0008 down to $0.0004 per request. — [Tencent Cloud docs](https://www-sg.tencentcloud.com/document/product/1059/37347)

### Inferences
- **Luxand per event.** 30,000 faces per event exceeds every plan except Enterprise (54,000 faces, $1,949 per month). Even if each event's faces were deleted after use, one event would need the Enterprise tier. That is roughly **$1,949 per month (about INR 1.7 lakh)** for 1–2 concurrent events, far above Rekognition. This assumes Luxand counts each indexed face against storage, which its plan table implies.
- **Kairos per event.** At $0.50 per call, 3,300+ calls would cost at least $1,650 (about INR 1.45 lakh). That page's pricing may be stale, so treat it as indicative only.
- **Face++ per event:** unknown. Megvii is a China-based company that has been on the US Entity List since 2019 (my background knowledge, not verified this session). Cross-border transfer to China could be a DPDP and reputational risk once the government's restricted-country list is notified.

### Gaps
- **SkyBiometry, Betaface, Clarifai, Imagga, Sightengine:** not researched in this session because of the tool-call budget. Pricing, data location and operating status are unknown. My unverified background understanding:
  - Sightengine and Imagga focus on moderation and tagging rather than 1:N face search.
  - Clarifai offers face detection and embedding models.
  - Verify all of this before relying on it.
- No vendor in this section was confirmed to host in India.

---

## 5. Self-hosted options: CompreFace, Immich/PhotoPrism pipelines, DeepFace, InsightFace licensing

### Takeaway
Self-hosting removes per-call fees and keeps data in India, on your own Mumbai VM or GPU. The catch is **model licensing**: InsightFace's pretrained models (buffalo_l and others), which power Immich and CompreFace's best options, are **non-commercial research only** unless you license them from InsightFace. A commercial SaaS must either get an InsightFace commercial licence or use a permissively licensed model.

### Cited Findings
- **CompreFace (Exadel):**
  - Licence and stack: the code is Apache-2.0. It is built on the FaceNet and InsightFace libraries, runs via Docker Compose on x86 CPUs with AVX, and supports GPU. — [CompreFace GitHub](https://github.com/exadel-inc/CompreFace)
  - Release history: the latest release is 1.2.0 ("22 Aug", year not shown; it added CUDA 11.8 and the Pose plugin). Earlier releases: 1.1.0 (07 Oct), 1.0.0 (22 Apr). InsightFace model support arrived in 0.5.0. — [CompreFace releases](https://github.com/exadel-inc/CompreFace/releases)
  - No LFW or accuracy figures appear on either page.
- **InsightFace licensing:**
  - The code is MIT-licensed, with "no limitation for both academic and commercial usage".
  - Training data and the models trained on it are "available for non-commercial research purposes only". This includes models downloaded automatically through the Python package.
  - A 2025-11-24 update gives a contact for commercial licensing of the open-source recognition models such as buffalo_l: recognition-oss-pack@insightface.ai. The InspireFace SDK and advanced models are handled via contact@insightface.ai.
  - Source: [InsightFace GitHub](https://github.com/deepinsight/insightface)
- **Immich:**
  - Uses InsightFace models antelopev2, buffalo_l, buffalo_m and buffalo_s. Its Hugging Face model repos are tagged licence "other / insightface".
  - Immich says it got permission by email from InsightFace's Jia Guo (18 March 2023). That permission "does not extend to the redistribution or commercial use of their models by third parties".
  - Sources: [Immich antelopev2 on Hugging Face](https://huggingface.co/immich-app/antelopev2/blob/main/README.md); [Immich machine-learning README mirror](https://ark.sudovanilla.org/Infrastructure/immich/raw/branch/main/machine-learning/README.md)

### Per-event cost (inference)
- There are no per-call fees. The cost is compute plus storage.
- 30,000 face embeddings at 512 floats (2 KB each) come to about 60 MB per event, which is negligible in Postgres/pgvector or a similar store.
- Indexing 3,000 photos on one modern GPU likely takes only minutes. On CPU it likely takes tens of minutes. I did not benchmark either.
- Marginal cost per event is likely well under US$1 on an amortised Mumbai instance, but this depends heavily on utilisation. No sourced figure.
- **Add the InsightFace commercial licence fee if you use buffalo_l or antelopev2.** The amount is unknown and not public.

### Inferences
- CompreFace's InsightFace-based builds probably inherit the same non-commercial model restriction, even though CompreFace's own code is Apache-2.0. That needs checking per model, along with CompreFace's FaceNet-based default build.
- CompreFace's release cadence suggests low maintenance activity. I could not confirm the year of the last release or the last commit date from the fetched pages.

### Gaps
- **PhotoPrism:** I did not fetch which face model it uses or its licence. My unverified recollection is that it uses a FaceNet-style model under AGPL.
- **DeepFace (serengil):** not fetched. I understand it is an MIT-licensed wrapper for ArcFace, FaceNet, VGG-Face and other models, but the licence of each bundled weight file varies and must be checked.
- I have no sourced accuracy benchmarks (LFW, IJB, NIST FRVT) for any of these.

---

## 6. India: DPDP Act 2023 and DPDP Rules 2025 for processing guests' faces

### Takeaway
The DPDP Rules were notified on **13 November 2025**. Most substantive duties (notice and consent, fiduciary obligations, rights, cross-border rules, penalties) take effect **13 May 2027**. Cross-border transfer is allowed by default except to countries the government restricts, so Mumbai-region processing is not legally mandated but is the low-risk choice.

### Cited Findings
- **Notification and phasing:**
  - Notified 13 November 2025 by MeitY. The institutional provisions, such as the Data Protection Board, took effect immediately.
  - Consent manager registration takes effect after 12 months (13 November 2026).
  - Substantive obligations take effect after 18 months (**13 May 2027**): notice and consent, fiduciary duties, children's data, data principal rights, cross-border transfer requirements, and the Board's penalty powers.
  - Source: [AZB & Partners](https://www.azbpartners.com/bank/update-indias-digital-personal-data-protection-framework-comes-into-effect/)
  - Some sources give 14 November 2025 as the notification date. — [BDO India](https://www.bdo.in/getmedia/87552494-85d2-4edb-95da-0f118fdb3052/The-DPDP-Rules_BDO-India_2025.pdf); [SCC Online](https://www.scconline.com/blog/post/2025/12/26/digital-personal-data-protection-rules-2025-key-highlights/)
- **Cross-border transfer:**
  - Transfers are generally permitted, except to countries the government restricts by notification.
  - For Significant Data Fiduciaries, the government may restrict transfer of specified personal data and related traffic data, on a committee's recommendation.
  - The government may require a fiduciary to make personal data available to foreign states or their agencies.
  - Source: [AZB & Partners](https://www.azbpartners.com/bank/update-indias-digital-personal-data-protection-framework-comes-into-effect/)
  - Sources disagree on the rule number (Rule 14 vs Rule 15). — [BDO India](https://www.bdo.in/getmedia/87552494-85d2-4edb-95da-0f118fdb3052/The-DPDP-Rules_BDO-India_2025.pdf)
- **Notice and consent:** the notice must be clear and kept separate from other information. It must give an itemised list of the personal data, the specified purposes, and a link to withdraw consent, exercise rights, and complain to the Board. — [AZB & Partners](https://www.azbpartners.com/bank/update-indias-digital-personal-data-protection-framework-comes-into-effect/)
- **Retention:**
  - All fiduciaries must keep personal data, traffic data and logs for at least one year for specified government purposes.
  - Three-year erasure rules apply only to large e-commerce, gaming and social media classes. — [AZB & Partners](https://www.azbpartners.com/bank/update-indias-digital-personal-data-protection-framework-comes-into-effect/)
- **Children:** verifiable parental consent is required, including verifying that the parent is an identifiable adult (for example via a DigiLocker-style token). — [AZB & Partners](https://www.azbpartners.com/bank/update-indias-digital-personal-data-protection-framework-comes-into-effect/)
- **Breach notification:** notify the Board and affected people without delay, then send a detailed report to the Board within 72 hours. CERT-In's separate 6-hour reporting rule also applies. — [AZB & Partners](https://www.azbpartners.com/bank/update-indias-digital-personal-data-protection-framework-comes-into-effect/)

### Inferences
- **No special biometric category (not verified).** My understanding is that the DPDP Act 2023 has no separate "sensitive" or "biometric" category, unlike the older SPDI Rules 2011 under the IT Act. Face embeddings would be ordinary personal data, but high-risk in practice.
- **Who is the fiduciary.**
  - The photographer or host is probably the Data Fiduciary for the event photos.
  - The SaaS is likely their Data Processor, under a contract.
  - The SaaS may become a fiduciary itself for guests' selfies if it decides the purposes.
- **Consent design.**
  - The selfie upload is naturally consent-based: guests opt in.
  - Indexing every guest's face in event photos without their consent is the harder issue. Mitigations include notice at the venue or in invitations, an opt-out or erasure flow, and auto-deleting vectors after the event window.
- **Children.** Wedding photos routinely include minors. Their faces are indexed without parental consent, which is a key risk to review with counsel before May 2027.
- **Data residency.** Using Rekognition in ap-south-1, or self-hosting in India, avoids exposure to future restricted-country notifications. Routing to China-based Face++ adds risk.

### Gaps
- I did not fetch the MeitY Gazette text, so rule numbers and exact wording are unverified.
- The penalty cap (commonly cited as up to INR 250 crore) was not confirmed in the fetched source.
- I did not research whether a wedding-photo SaaS could be notified as a Significant Data Fiduciary.

---

## Summary table: estimated cost per event (3,000 photos × 10 faces, 300 selfie searches)

| Option | India region? | Access | Est. cost per event (USD) | INR (@88) | Confidence |
|---|---|---|---|---|---|
| AWS Rekognition, Mumbai | Yes (ap-south-1). Hyderabad: no | Open | ~$4.49 + $0.36/month storage | ~INR 395 + ~INR 32/month | High (official price list) |
| AWS Rekognition, US East | No | Open | ~$3.60 + $0.30/month | ~INR 317 | High |
| Azure AI Face, Central India | Yes | **Limited Access, Microsoft-managed customers only** | ~$33.9 (assumes one AddFace call per face) + $0.30/month | ~INR 2,980 | Medium (call pattern inferred) |
| Google Cloud Vision | n/a | n/a | Not possible: no recognition | n/a | High |
| Face++ | Unknown (China-based) | Open signup | Unknown | Unknown | n/a |
| Luxand.cloud | Unknown | Open | Needs Enterprise plan (54K faces) at $1,949/month | ~INR 1.7 lakh/month | Medium |
| Kairos | Unknown | Open | ≥$1,650 if $0.50 per call is current | ≥INR 1.45 lakh | Low (stale-looking price) |
| Self-hosted (CompreFace / InsightFace / DeepFace) | Yes (your own infrastructure) | Model licence needed for commercial use | Compute only, likely <$1 marginal + InsightFace licence fee (unknown) | <INR 88 + licence | Low to medium |
