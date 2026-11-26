# Commercial face-recognition APIs and SDKs for selfie-based wedding photo search (India, 2026)

Research date: 2026-11-16. Exchange rate assumed for INR conversions: about ₹88 per USD (an assumption, not sourced; adjust as needed). No photos were viewed or requested.

## 1. Cloud APIs: AWS Rekognition, Azure Face, Google Cloud, Face++, Luxand, Clarifai, Kairos, CompreFace

### Takeaway
AWS Rekognition is the only major cloud API that is usable today for event photo search from Mumbai (ap-south-1): it is self-serve, has face collections, costs about $0.001 per image indexed or searched, and stores face vectors for $0.00001 per vector per month. Azure Face identification is gated behind Microsoft's Limited Access review (managed customers only, approved use cases only), so it is not a realistic option for a small Indian SaaS. Google Cloud Vision does detection only, not identity matching. Face++ and Luxand are cheap or easy but have no Indian data residency, and Luxand's plan quotas are too small.

### Cited Findings

**AWS Rekognition**
- Group 1 APIs (IndexFaces, SearchFacesByImage, CompareFaces, AssociateFaces and others): $0.0010 per image for the first 1M images per month, then $0.0008, $0.0006 and $0.0004 in higher tiers. Group 2 (DetectFaces and others) starts at the same $0.0010. The pricing page's worked examples use US East. Tier boundaries in the examples are inconsistent, and the page does not show Mumbai-specific rates. — [AWS Rekognition pricing](https://aws.amazon.com/rekognition/pricing/)
- Face metadata storage costs $0.00001 per face vector per month and $0.00001 per user vector per month, pro-rated. — [AWS Rekognition pricing](https://aws.amazon.com/rekognition/pricing/)
- The free tier gives 1,000 Group 1 and 1,000 Group 2 images per month, plus 1,000 stored face vectors, for 12 months. New accounts from 15 July 2025 can get up to $200 in credits. — [AWS Rekognition pricing](https://aws.amazon.com/rekognition/pricing/)
- **Mumbai (ap-south-1) has standard Rekognition Image endpoints.** The region-restriction notes cover only Canada (Central) and Israel (Tel Aviv), plus a video-streaming FaceSearch list that excludes Mumbai. That list applies to streaming video, not to image face collections. — [AWS General Reference: Rekognition endpoints and quotas](https://docs.aws.amazon.com/general/latest/gr/rekognition.html)
- **The default rate limit in Mumbai is low: 5 TPS per account** for IndexFaces, SearchFaces, SearchFacesByImage and SearchUsersByImage (N. Virginia, Oregon and Ireland get 50). DetectFaces and CompareFaces get 25 TPS in Mumbai. Quota increases can be requested. — [AWS General Reference](https://docs.aws.amazon.com/general/latest/gr/rekognition.html)
- Minimum face size: the quotas page says 40×40 px in a 1920×1080 image, scaling up proportionally for larger images. The input-image recommendations page says 50×50 px at up to 1920×1080. — [Rekognition guidelines and quotas](https://docs.aws.amazon.com/rekognition/latest/dg/limits.html); [Recommendations for facial comparison input images](https://docs.aws.amazon.com/rekognition/latest/dg/recommendations-facial-input-images.html)
- With face model versions after 1.0, IndexFaces indexes the 100 largest faces in an image (version 1.0 indexed 15). A collection holds up to 20 million face vectors and 10 million user vectors. Quality filtering needs face model version 3 or later. Rekognition does not save the detected face images themselves. — [IndexFaces API reference](https://docs.aws.amazon.com/rekognition/latest/APIReference/API_IndexFaces.html); [Rekognition limits](https://docs.aws.amazon.com/rekognition/latest/dg/limits.html)
- "User vectors" (aggregating several face vectors of one person) are AWS's recommended way to improve face-search accuracy. — [AWS ML Blog: Improve accuracy of Amazon Rekognition face search with user vectors](https://aws.amazon.com/blogs/machine-learning/improve-accuracy-of-amazon-rekognition-face-search-with-user-vectors)
- **Training on customer data:** by default, Rekognition "may store and use image and video inputs" to improve the service, unless the customer opts out through an AWS Organizations AI-services opt-out policy. — [Rekognition FAQs](https://aws.amazon.com/rekognition/faqs/)
- **Consent:** the AWS FAQ says biometric laws often require notice to and consent from end users, and that customers should obtain consent on behalf of their service providers, including AWS. It also gives sample consent language. — [Rekognition FAQs](https://aws.amazon.com/rekognition/faqs/)
- Accuracy evidence: AWS publishes no numeric accuracy figure for its face search. Its pages make only qualitative claims, and AWS has argued that facial *analysis* results should not be used to judge facial *recognition*. I found no NIST FRTE entry for Rekognition in this research. — [AWS: What is facial recognition](https://aws.amazon.com/what-is/facial-recognition/); [AWS ML Blog on research paper](https://aws.amazon.com/de/blogs/machine-learning/thoughts-on-recent-research-paper-and-associated-article-on-amazon-rekognition/)

**Azure Face (Microsoft)**
- Face identification and verification are Limited Access features. They need a registration form and approval, and are available only on the S0/E0 tiers, not F0. Face Detection needs no registration. — [Microsoft Learn: Limited Access features of Face (updated 2026-10-19)](https://learn.microsoft.com/en-us/legal/cognitive-services/computer-vision/limited-access-identity)
- Access is at "Microsoft's sole discretion". The Face API "is available only to customers managed by Microsoft, defined as those customers and partners who are working directly with Microsoft account teams", and only for certain use cases chosen at registration. — [Microsoft Learn](https://learn.microsoft.com/en-us/legal/cognitive-services/computer-vision/limited-access-identity)
- Pricing: the official pricing page rendered without values in search results. Third-party listings give Standard rates of $1 per 1,000 transactions (0–1M), $0.80 (1–5M), $0.60 (5–100M) and $0.40 (100M+), with 30,000 free transactions per month on the free tier. These are not verified against Microsoft. — [Azure Face pricing page](https://azure.microsoft.com/en-us/pricing/details/cognitive-services/face-api/) (values not rendered); third-party figures summarised via [TrustRadius](https://www.trustradius.com/compare-products/azure-face-api)

**Google Cloud**
- Cloud Vision face detection costs $1.50 per 1,000 units (1,001–5M), with the first 1,000 free. It returns landmarks, emotion likelihoods and head angles, but recognising specific individuals is not supported, so it cannot compare faces or search a gallery. — [Google Cloud Vision pricing](https://cloud.google.com/vision/pricing); summarised in [Eden AI: best face recognition APIs 2026](https://www.edenai.co/post/best-face-recognition-apis)

**Face++ (Megvii)**
- The free tier shares capacity: the facial recognition API set is limited to 3 QPS in total for free users. Paid throughput is sold as QPS concurrency packages. One blog reports $0.002 per face search or compare call, with failed calls also billed. These per-call figures are older and unverified. — [DEV Community: best face recognition APIs 2026](https://dev.to/sightradar/best-face-recognition-apis-in-2026-7-options-ranked-for-photo-search-and-face-matching-32h1); [ai-engine.net comparison](https://ai-engine.net/blog/best-face-recognition-apis)

**Luxand Cloud**
- Sources conflict. One lists Start at $9/month (1,500 requests, 20/min, 500 stored faces) and Basic at $39/month (10,000 requests, 100/min, 2,500 faces). Another lists 500 free requests per month and paid plans from $49/month for 5,000 requests. Overage pricing is not published. — [ai-engine.net](https://ai-engine.net/blog/best-face-recognition-apis); [Eden AI](https://www.edenai.co/post/best-face-recognition-apis)

**Clarifai**
- Pricing found only on third-party directories ("$30/month" vs "quote based"). Clarifai does not prominently publish NIST FRTE results. — [SpotSaaS](https://www.spotsaas.com/compare/amazon-rekognition-vs-clarifai); [Fitgap](https://us.fitgap.com/products/clarifai)

**CompreFace (Exadel, open source)**
- It supports two recognition libraries, FaceNet (the default "General Purpose" build, which runs on CPUs without AVX2) and InsightFace (the "High Speed CPU" MobileNet build needs AVX2). Custom builds can use InsightFace RetinaFace/SCRFD detection and ArcFace r100 recognition. — [CompreFace Custom builds doc](https://github.com/exadel-inc/CompreFace/blob/master/docs/Custom-builds.md); [SCRFD discussion #903](https://github.com/exadel-inc/CompreFace/discussions/903)

### Inferences
- **Rekognition per-wedding cost** (Group 1 at $0.001 per image, first tier; IndexFaces is charged per image, not per face, and indexes up to 100 faces per image):
  - 5,000 photos: IndexFaces $5.00 + 300 searches $0.30 + storage of 15,000 vectors for 1 month $0.15 ≈ **$5.45 (≈ ₹480)**.
  - 15,000 photos: $15 + $0.30 + $0.45 ≈ **$15.75 (≈ ₹1,390)**.
  - 30,000 photos: $30 + $0.30 + $0.90 per month ≈ **$31.20 (≈ ₹2,750)**, plus $0.90 for each further month the gallery stays live.
  - If the pipeline also calls DetectFaces separately (Group 2), add up to another $0.001 per image. Mumbai rates may differ from the US East examples.
- At a ₹10,000 per year studio plan, a studio with 10–20 weddings a year of about 15,000 photos would cost ₹14,000–₹28,000 a year in Rekognition fees alone. That is more than the plan price, so **Rekognition is viable only as a benchmark or a paid add-on, not as the default engine.** The self-hosted CPU pipeline keeps a large cost advantage.
- Rekognition also sends **originals or large copies to AWS**. CLAUDE.md's "heavy bytes never go through AWS egress" rule concerns egress, not ingress, but uploading 30,000 multi-MB originals from R2 to Rekognition would incur R2 Class B reads (R2 has no egress fees) plus Rekognition limits on request size. Rekognition would also need its own copy (S3) or byte uploads, whose size limits were not checked here; see Gaps.
- At the default 5 TPS in Mumbai, indexing 30,000 photos takes about 100 minutes per account, and concurrent weddings share that quota. A quota increase would be needed at scale.
- **Rekognition's 40–50 px minimum face at 1080p** means that for 24 MP originals (about 6000×4000) the minimum face grows proportionally to roughly 125–160 px. Rekognition may miss back-row faces unless images are tiled or cropped before the call, which multiplies per-image charges. This is an inference from the "proportionally larger" rule.
- **Azure rough cost** (if access were granted, at about $1 per 1,000 transactions): detecting 30,000 images plus adding about 90,000 faces to a large face list plus 300 searches ≈ 120,000 transactions ≈ $120 per wedding. The Limited Access gate makes this moot for an Indian startup without a Microsoft account team. This is an inference; Microsoft's transaction model was not verified in detail.
- **Face++**: at $0.002 per call, about $10–$60 plus search fees per wedding, with no India data residency (Megvii is Chinese, with servers in China or the US). Sending Indian guests' biometrics there raises DPDP and reputational concerns.
- **Luxand**: 10,000 requests for $39 per month cannot cover a single 30,000-photo wedding, so it is not suitable.
- **CompreFace**: its InsightFace builds inherit the InsightFace non-commercial weight licence, which conflicts with Hard rule 5. FaceNet weights (2018) are far weaker. It adds little over the current self-hosted pipeline.

### Gaps
- Exact ap-south-1 Rekognition prices (the pricing page shows US East examples only). Check the AWS Pricing Calculator.
- Rekognition image-size limits (bytes vs S3 object) were not fetched in this session.
- Official current Azure Face prices: the page values did not render.
- Microsoft's current list of approved and disallowed Face use cases (in the Transparency Note, not fetched), and whether "consumer photo tagging" or event photo search is allowed.
- Kairos and SmartClick: no current pricing or status found in this session's searches.
- Face++ current price sheet and data-centre locations: no primary source fetched.

## 2. On-premise SDKs and NIST FRTE standings (Neurotechnology, Cognitec, Innovatrics, Idemia, NEC, Paravision) and Indian vendors

### Takeaway
NIST FRTE 1:N leaders in 2026 include NEC, Idemia and Paravision, with Chinese and Kazakh vendors often ahead on specific tracks. All of them sell through enterprise or government quotes, with no public per-image pricing, so none fits a ₹10k-per-year SaaS without a negotiated OEM deal. HyperVerge is the most credible Indian vendor (it has NIST FRVT history) but is KYC- and liveness-focused. I found no evidence that Staqu, Innefu, FRSLabs or FaceTagr offer event-photo search APIs.

### Cited Findings
- In NIST FRTE 1:N rounds reported in August and September 2026, NEC v12 and Idemia v13 are in the top accuracy tier, each with a displayed FNIR of 0.1%. Idemia halved its previous 0.2% error rate. NEC's profile-image error fell from 38% to 13.4%. — [Biometric Update, Aug 2026](https://www.biometricupdate.com/202608/nist-1n-results-show-face-recognition-accuracy-race-is-tightening); [Biometric Update, Sep 2026](https://www.biometricupdate.com/202609/new-nist-frte-1n-results-illustrate-facial-recognition-accuracys-multidimensionality)
- Paravision was reported top in visa-to-border (1:N), and Paravision v20 was in a four-way tie for first in mugshot-to-mugshot (1:1). — [Biometric Update, Sep 2026 1:N](https://www.biometricupdate.com/202609/new-nist-frte-1n-results-illustrate-facial-recognition-accuracys-multidimensionality); [Biometric Update, 1:1](https://www.biometricupdate.com/202609/nist-frte-11-update-shows-shifting-leaders-persistent-demographic-disparities)
- Vendors including QazSmartVision, SenseTime and CloudWalk often lead specific tracks. 1:1 accuracy is converging across top vendors. — [Biometric Update](https://www.biometricupdate.com/202608/nist-frte-11-shows-facial-verification-accuracy-converging); [Biometric Update: race shifting beyond accuracy](https://www.biometricupdate.com/202608/nist-frte-1n-shows-face-recognition-race-shifting-beyond-accuracy)
- Paravision's own (marketing) page calls Cognitec "mid-tier" on NIST FRTE and puts Neurotechnology outside the top 20 on 1:N. There is no independent confirmation. — [Paravision blog](https://www.paravision.ai/best-face-recognition-technology-top-vendors-accuracy-and-use-cases/)
- Paravision SDK pricing is not public. — searched without result ([Software Advice Folio3 listing](https://www.softwareadvice.com/product/451632-Folio3-AI-Face-Recognition/))
- HyperVerge: its own release claims 7th in NIST FRVT 1:1, 2nd in the Border benchmark and 5th in the 1:N Investigation track. Independent coverage (2021) put it in the top 15% of 331 algorithms. It was a winner of the IndiaAI face authentication challenge in 2026. — [Newswire (vendor PR)](https://www.newswire.com/view/content/hyperverge-tops-the-nist-rankings-in-both-frvt-1-1-and-1-n-categories-21724038); [Biometric Update 2022](https://www.biometricupdate.com/202202/hyperverge-impresses-in-nist-biometric-identification-paperless-travel-tests); [Biometric Update 2026](https://www.biometricupdate.com/202603/hyperverge-wins-indiaai-face-authentication-challenge)
- FaceTagr (Chennai) did face-to-ID matching for State Election Commission by-elections in about 3 seconds. No NIST results were found. — [Biometric Update 2023](https://www.biometricupdate.com/202306/india-using-face-biometrics-to-fight-fraud-in-voting-and-mobile-registration)

### Inferences
- NIST FRTE accuracy is measured on mugshot, visa, border and webcam imagery, not on candid, crowded, low-light, profile-heavy wedding photos. Rankings indicate model strength but do not predict event-photo recall. A local benchmark on the project's own (private) data remains the only reliable comparison.
- Top-tier SDKs (NEC, Idemia, Paravision, Cognitec, Innovatrics, Neurotechnology) are sold per server, per device or per transaction under negotiated licences. Expect minimums sized for government or enterprise buyers. They would need a quote, and they would break the "pricing from config" cost model only if the per-wedding licence cost is low.
- Indian vendors (HyperVerge and others) target KYC 1:1 and liveness. Their 1:N event search product fit is unproven. HyperVerge's liveness could be relevant to the selfie step, but our own blink liveness already covers that.

### Gaps
- No primary NIST FRTE leaderboard page was fetched; standings come from Biometric Update reporting.
- No public pricing for Neurotechnology (VeriLook), Cognitec (FaceVACS), Innovatrics, Idemia, NEC or Paravision.
- Staqu, Innefu and FRSLabs: no relevant results on NIST participation or event photo APIs.
- Minimum face sizes for the on-prem SDKs were not found.

## 3. What event-photo platforms use and claim (Kwikpic, Kamero, FotoOwl, Pic-Time, Pixieset, SmugMug, Waldo, Zno, Pixnif, Google Photos)

### Takeaway
No event-photo platform publishes an independently audited accuracy figure. FotoOwl claims 99.8% and Kwikpic 99.9%, both self-reported. Kamero gives only qualitative claims and a speed claim (under 3 s across 100,000+ photos). Pic-Time says its selfie search runs on an in-house model, does not send images to third-party providers, and does not keep selfies beyond the session. None of the platforms checked names a cloud vendor publicly.

### Cited Findings
- FotoOwl claims 99.8% face recognition accuracy. The reviewer calls this self-reported and unverified. — [findme.photo FotoOwl review](https://findme.photo/blog/fotoowl-review-pixieset-alternative)
- Kwikpic advertises 99.9% accuracy for its proprietary matching. — [Acciopix: best AI photo sharing apps 2026](https://acciopix.com/blog/best-ai-photo-sharing-apps-2026)
- FotoOwl's own ranking says no vendor publishes an independently audited accuracy percentage as of 2026 (a self-interested source). — [FotoOwl blog: face match software ranked by accuracy](https://fotoowl.ai/blogs/face-recognition-software-ranked-by-accuracy-in)
- A guide advises asking vendors for group-shot accuracy, where platforms "quietly underperform". — [FotoOwl corporate events blog](https://fotoowl.ai/blogs/best-photo-gallery-apps-for-corporate-event-photographers)
- Kamero names no vendor or model. It describes face embeddings in a similarity index, gives no numeric accuracy, claims results "under 3 seconds, even across events with 100,000+ photos", and says deleting a selfie erases it and its thumbnail from servers and object storage. Face data is not sold or shared. No data-residency statement. — [Kamero: how event photo face recognition works](https://kamero.ai/resources/ai-face-recognition-how-it-works)
- Pic-Time offers Selfie Search, Suggested People and keyword search, with an option to make guests scan their face to view photos. Selfie data is not retained after the session, and the AI runs on an in-house model, not third-party providers. — [Pic-Time help: face scan](https://help.pic-time.com/en/articles/9655382-how-can-gallery-guests-view-or-search-the-gallery-using-face-scan); [Pic-Time blog: Selfie Search](https://blog.pic-time.com/blog/selfie-search-for-client-galleries); [Pic-Time AI search features](https://it.pic-time.com/features/ai-powered-gallery-search)
- Pixieset and SmugMug: only competitor pages, which say they lack face recognition (unverified). — [FotoOwl: Pixieset alternatives](https://fotoowl.ai/blogs/best-pixieset-alternatives-2026-fotoowl-ai-vs-pixieset-and-top-client-gallery-platforms); [9pic SmugMug comparison](https://9pic.ai/compare/smugmug.md)
- Waldo Photos automatically identifies people and delivers photos to them. Pricing listed by a third party: Waldo Plus $4.99/month, Photo Manager $29.99/month. No accuracy figures. — [SourceForge: Waldo Photos](https://sourceforge.net/software/product/Waldo-Photos/)

### Inferences
- Pic-Time (in-house model) and the Indian players' silence on vendors suggest that serious event platforms self-host embeddings rather than pay per-image API fees. This fits the economics in section 1.
- "99.x%" marketing figures are probably LFW-style pairwise verification accuracy, not event recall. Studio Slate should report recall and precision on its own wedding benchmark rather than copy such a claim.

### Gaps
- Zno, Pixnif and Google Photos face grouping: not researched in this session (tool-call budget).
- No platform's underlying vendor could be confirmed. Kwikpic's tech stack is not public in the sources found.

## 4. Licence, terms and DPDP gotchas

### Takeaway
Using a cloud API makes the vendor a data processor of guests' biometric data. AWS requires the customer to collect consent on AWS's behalf and, by default, may use inputs to improve its models unless the customer opts out at the AWS Organizations level. Azure requires Microsoft's approval. Under DPDP (Rules notified November 2025), the studio or platform is the data fiduciary and needs informed, itemised consent. The project's existing consent screen and selfie deletion already align with this.

### Cited Findings
- AWS Rekognition stores and uses inputs to improve its services unless the customer opts out through an AWS Organizations AI-services opt-out policy. Customers should get end-user consent on behalf of AWS. — [Rekognition FAQs](https://aws.amazon.com/rekognition/faqs/)
- Azure Face identification requires Limited Access approval and is banned for US police. — [Microsoft Learn](https://learn.microsoft.com/en-us/legal/cognitive-services/computer-vision/limited-access-identity)
- The DPDP Rules 2025 were notified in mid-November 2025 with phased implementation. Consent notices must follow a prescribed format. Significant data fiduciaries face audits and impact assessments. The maximum penalty is ₹250 crore for failing to keep reasonable security safeguards. — [SCC Online](https://www.scconline.com/blog/post/2025/12/26/digital-personal-data-protection-rules-2025-key-highlights/); [LiveLaw](https://www.livelaw.in/articles/data-privacy-law-in-india-and-digital-personal-data-protection-rules-analysis-310865); [Grant Thornton brochure](https://www.grantthornton.in/globalassets/1.-member-firms/india/assets/pdfs/flyers/dpdpa-rules-detailed-brochure_final-25th-november-2025-1.pdf)
- HyperVerge has published a 2026 guide on facial recognition and privacy in India (vendor perspective, not fetched). — [HyperVerge blog](https://hyperverge.co/blog/facial-recognition-privacy-india/)

### Inferences
- If Rekognition is ever used, the AI-services opt-out policy must be set before any guest data is sent. The consent screen must name the processor, and Rekognition collections must be deleted with DeleteFaces or DeleteCollection on event expiry, matching Hard rule 2.
- Every face in every photo is indexed, including guests who never consent. That is the same with self-hosted embeddings, but with a cloud API, non-consenting people's faceprints sit with a third party. This strengthens the case for self-hosting.
- The DPDP Act has no separate "sensitive biometric" category (unlike the old SPDI Rules), but faceprints are personal data. Cross-border transfer is allowed unless the government blacklists a country, so Face++ (China) carries political and blacklist risk. This is general knowledge, not verified in this session.

### Gaps
- No source found that addresses DPDP treatment of event-photo face indexing specifically. Legal advice is needed.
- Face++, Luxand and Clarifai terms on training with customer data were not checked.
