# Kwikpic's own public disclosures about its face-AI pipeline (as of 2026-11-16)

Method note: kwikpic.in is a client-rendered single-page app (every route returns the same ~13 KB HTML shell), so many pages could not be read by a normal fetch. Instead, I read: the public JS bundle served to every visitor (`https://www.kwikpic.in/assets/index-ChoswSHb.js`, fetched 2026-11-16), the privacy-policy PDF linked from the sign-up screen, the WordPress blog via its public JSON API, the Kaggle thread via Kaggle's public JSON endpoint, app store listings and press releases. No logins and no form submissions. "States" = Kwikpic's own words; "Inference" = mine.

## 1. Kaggle discussion 468958: who posted it and what it says

### Takeaway
It is **not** from Kwikpic staff and reveals nothing about Kwikpic's stack. An outside learner asked what Kwikpic might use. Two other users replied with generic suggestions.

### Cited Findings
- Title: "Seeking Insights on Face Detection and working at https://www.kwikpic.in/". Posted 2024-01-18 in Questions & Answers by **Shreyash Avinash Kamble** (`shreyashk26`, Kaggle tier "Contributor"). 4 messages in total. — [Kaggle](https://www.kaggle.com/discussions/questions-and-answers/468958)
- The poster says he "just discovered" the face detection on kwikpic.in. He asks which **algorithms or APIs** it uses. He says he had already tried `face_recognition` (dlib) and a Haar cascade in Python 3 and wants something faster and more accurate, "for personal growth". — [Kaggle](https://www.kaggle.com/discussions/questions-and-answers/468958)
- Reply 1 (2024-01-18, HAROONKHAN, "Expert"): learn YOLOv8 and CNNs for detection and recognition. Poster's follow-up: "Are there any other APIs we can use?" — [Kaggle](https://www.kaggle.com/discussions/questions-and-answers/468958)
- Reply 2 (2024-01-19, Rajendra K Pandey, "Expert"): a generic list covering OpenCV DNN, TensorFlow/Keras, dlib, ArcFace, the Microsoft Azure Face API, the Google Cloud Vision API, transfer learning (ResNet/VGG/EfficientNet), and Siamese/triplet one-shot learning. Poster thanked him on 2024-01-22. — [Kaggle](https://www.kaggle.com/discussions/questions-and-answers/468958)

### Inferences
- No reply speaks for Kwikpic, and nobody from Kwikpic took part. The models and APIs named are generic suggestions, not evidence of what Kwikpic uses. Treat this thread as zero signal on Kwikpic's pipeline.

### Gaps
- None for this thread. It was read in full, including all replies.

## 2. Wedding solution page (/solutions/kwikpic-for-weddings)

### Takeaway
Marketing-level only. The page gives the selfie-to-own-photos flow and three access roles. It has no accuracy %, no throughput, no clustering and no AI culling.

### Cited Findings
- It calls the product "AI powered face recognition and customizable privacy settings" and "advanced AI powered facial recognition technology". — [Kwikpic weddings](https://www.kwikpic.in/solutions/kwikpic-for-weddings) (page footer © 2026)
- Guests "Take a selfie to register on Kwikpic" and get photos "instantly" in three steps. — [Kwikpic weddings](https://www.kwikpic.in/solutions/kwikpic-for-weddings)
- Roles: Admin, Viewer (Full Access) and Viewer (Partial Access). Partial-access viewers see only their own photos, "sorted using face recognition", plus a Highlights folder. Guest uploads go to a separate Guest Upload folder. — [Kwikpic weddings](https://www.kwikpic.in/solutions/kwikpic-for-weddings)
- Not mentioned anywhere on the page: accuracy %, photos/hour, clustering, AI culling, storage limits. — [Kwikpic weddings](https://www.kwikpic.in/solutions/kwikpic-for-weddings)

### Gaps
- The help desk (`/helpdesk/`), pricing, FAQ and terms routes render client-side only. Their text was not readable beyond what is embedded in the JS bundle.

## 3. Other kwikpic.in disclosures (site bundle, blog)

### Takeaway
Kwikpic's own site claims **99.9% accuracy**, **200M faces scanned** and **70M photos delivered**. It also states selfie-quality rules and shows a "fake selfie" check, which is some kind of anti-spoofing or liveness gate. No model, vendor, embedding or clustering details appear anywhere.

### Cited Findings (site, bundle fetched 2026-11-16; text undated)
- Landing counters: "200M" "Total Faces Scanned", "70M" "Photos Delivered to Users", "99.9%" "Face Recognition Accuracy". — [kwikpic.in bundle](https://www.kwikpic.in/assets/index-ChoswSHb.js)
- Feature blurb: Kwikpic "uses facial recognition to find photos of just you!" and "curates individual collections of people present in group photos". It "will intelligently detect your friends and family". — [kwikpic.in bundle](https://www.kwikpic.in/assets/index-ChoswSHb.js)
- Sign-up step: "register your face by clicking a selfie". Route `/auth/click-selfie`, using the browser camera (`facingMode: "user"`). — [kwikpic.in bundle](https://www.kwikpic.in/assets/index-ChoswSHb.js)
- Selfie rules shown to guests: "Only 1 face", "No Mask", "No blur", "No spectacles". — [kwikpic.in bundle](https://www.kwikpic.in/assets/index-ChoswSHb.js)
- Server error messages in the join flow:
  - "Cannot join the group. User selfie is not processed yet." This implies the selfie is processed asynchronously before matching.
  - "Fake selfie detected. Please upload a real selfie and try again."
  - "Your selfie does not meet our requirements…" This one tells web users to retake the selfie in the mobile app.
  
  — [kwikpic.in bundle](https://www.kwikpic.in/assets/index-ChoswSHb.js)
- "Anonymous viewing" setting: guests can view "without Login. Selfie, number & email will become optional." There is a separate `/anonymous/anonymous-selfies` route. — [kwikpic.in bundle](https://www.kwikpic.in/assets/index-ChoswSHb.js)
- Group privacy: "Private groups to let everyone see all photos and Public groups to let everyone see only their photos". — [kwikpic.in bundle](https://www.kwikpic.in/assets/index-ChoswSHb.js)
- Plan marketing: "Unlimited Events, Guests and Face Recognition". The bundle shows no per-face or AI quota. — [kwikpic.in bundle](https://www.kwikpic.in/assets/index-ChoswSHb.js)
- Upload client: it de-duplicates by **file name + size** (status `DUPLICATE`) before upload. Resumable batches go to `upload3.kwikpic.in`. Desktop "Instant Upload" watches a "Sync Folder". — [kwikpic.in bundle](https://www.kwikpic.in/assets/index-ChoswSHb.js)
- Testimonial on their own site: "facial recognition is blazing fast and 100% accurate". This is a customer quote that Kwikpic chose to publish. — [kwikpic.in bundle](https://www.kwikpic.in/assets/index-ChoswSHb.js)
- Blog 2026-02-12 FAQ:
  - The "AI-powered engine automatically detects faces".
  - Guests "scan a QR code, enter their contact details, and take a quick selfie", then get photos "Within seconds".
  - It claims software "stores face data securely and temporarily", which conflicts with the privacy policy (see 4).
  
  — [Kwikpic blog](https://www.kwikpic.in/blog/from-selfies-to-memories-creative-uses-of-face-recognition-in-event-photography/)
- Blog 2026-07-05: "In a few seconds, Kwikpic starts sending them photos featuring their faces." — [Kwikpic blog](https://www.kwikpic.in/blog/wedding-photo-sharing-app/)
- Blog 2026-01-06 claims photographers who switched report a "70% reduction in post-processing and delivery time". No method is given. — [Kwikpic blog](https://www.kwikpic.in/blog/smart-photographer-photo-sharing-website/)
- Other 2025–2026 blog posts are SEO articles that describe face recognition in generic terms (geometry/markers) with nothing specific to Kwikpic. — e.g. [blog 2026-10-05](https://www.kwikpic.in/blog/photo-sharing-facial-recognition-software/), [blog 2026-10-15](https://www.kwikpic.in/blog/face-recognition-photo-sharing-platform/)
- No "AI culling", blur/duplicate-photo detection, face-cluster browsing or "people" view was found in the bundle or the blog. The only "duplicate" logic is the upload file-name check above. — [kwikpic.in bundle](https://www.kwikpic.in/assets/index-ChoswSHb.js)

### Inferences
- "Selfie is not processed yet" plus "Fake selfie detected" suggests this order: selfie upload → server-side quality, spoof and face checks → embedding → match against the group's photos. Kwikpic does not describe this order itself.
- "Add up to 3 faces/profiles in 1 account" (App Store, see 5) suggests that matching is keyed on stored reference selfies per user, not per event.

### Gaps
- No public statement on detector or embedder models, the vector store, thresholds, clustering, or how long matching takes for a whole event.

## 4. Privacy policy: biometric data, retention, sub-processors

### Takeaway
Kwikpic's own policy says it **stores the selfie for 10 years**. It reserves the right to use personal data to **train its own and third parties' face-recognition models**. It names **no** sub-processors or cloud vendors.

### Cited Findings (PDF "Kwikpic Ai Solutions Privacy Policy", S3 Last-Modified 2024-10-31, linked from the current sign-up screen; may be older text)
- Data controller: Kwikpic Ai Solutions Private Limited, 159 Rabindra Sarani, 4th Floor, Kolkata 700007. "Country" is defined as West Bengal, India. — [Privacy Policy PDF](https://kwikpicmarketing.s3.ap-south-1.amazonaws.com/Kwikpic+Ai+Solutions+Privacy+Policy.pdf)
- Data collected includes name, phone, **Contact List** and **Facial Data**. — [Privacy Policy PDF](https://kwikpicmarketing.s3.ap-south-1.amazonaws.com/Kwikpic+Ai+Solutions+Privacy+Policy.pdf)
- Facial data:
  - "We store your facial data (selfie) on our server"
  - "We store your selfie for 10 years from the date of selfie upload"
  - "We do not share your selfie with third parties."
  
  — [Privacy Policy PDF](https://kwikpicmarketing.s3.ap-south-1.amazonaws.com/Kwikpic+Ai+Solutions+Privacy+Policy.pdf)
- Use for research and training: "To train computer vision and face recognition models, including … of Third Parties". Data "may be transferred to Third Parties to train computer vision models". It may also be processed outside the user's country. — [Privacy Policy PDF](https://kwikpicmarketing.s3.ap-south-1.amazonaws.com/Kwikpic+Ai+Solutions+Privacy+Policy.pdf)
- Retention for other personal data is "as long as is necessary". No event-expiry deletion of faceprints is stated. — [Privacy Policy PDF](https://kwikpicmarketing.s3.ap-south-1.amazonaws.com/Kwikpic+Ai+Solutions+Privacy+Policy.pdf)
- No vendor is named: there is no mention of Amazon Rekognition, AWS, Google Cloud Vision or Azure Face. "Service Provider" appears only as a generic boilerplate definition. — [Privacy Policy PDF](https://kwikpicmarketing.s3.ap-south-1.amazonaws.com/Kwikpic+Ai+Solutions+Privacy+Policy.pdf)
- Apple "App Privacy" label: Contact Info, Contacts and User Content (photos) are linked to the user. No biometric category is declared, and Apple has not verified the label. — [App Store](https://apps.apple.com/us/app/id1635944378?l=en-us)

### Inferences (infrastructure, from public client code, not from Kwikpic statements)
- Photo URLs are built from **AWS S3** keys (`*.s3.<region>.amazonaws.com/...`) and rewritten to a CDN host `photos3.kwikpic.in`. There are `/compress/`, `/original/` and `/web-thumbnail` variants. The marketing bucket is in **ap-south-1 (Mumbai)**. — [kwikpic.in bundle](https://www.kwikpic.in/assets/index-ChoswSHb.js)
- A second delivery path rewrites the same keys to **Backblaze B2** (`f003.backblazeb2.com/file/kwikpic-prod-new/`). This suggests a mirror on B2, or a move to B2, to cut egress costs. — [kwikpic.in bundle](https://www.kwikpic.in/assets/index-ChoswSHb.js)
- Other hosts in the bundle: API `api-prod-new.kwikpic.in`, `analytics.kwikpic.in`, Razorpay checkout, Branch.io deep links. Nothing in the client reveals the face-AI vendor. Server-side matching (the "selfie not processed" message) means it cannot be seen from the browser.
- The 2026 blog's "temporarily" claim conflicts with the 10-year selfie retention in the policy PDF. A newer policy may exist that I could not read, because the HTML route renders client-side.

### Gaps
- No public sub-processor list. I could not determine whether matching is in-house or uses a cloud face API. No DPDP-specific consent or deletion disclosure was found.

## 5. Press, app stores, founders

### Takeaway
All press coverage found is paid VMPL/ANI advertorials, 2025, that repeat company figures: under 1 second delivery, 400K+ events, 500M+ photos, 3M+ users. None names founders or gives technology details.

### Cited Findings
- Tribune/ANI (2025-06-09) carries an "Advertorial Disclaimer". It makes these company claims:
  - "AI facial recognition delivers photos in less than one second"
  - 400K+ events, 500M+ photos, 3M+ active users "in just two years"
  - "unmatched accuracy"
  - top-15 photo and video app ranking
  - flow: create group → upload → share QR or link → guest enters contact details and takes a selfie
  
  — [Tribune India](https://www.tribuneindia.com/news/business/kwikpics-ai-technology-revolutionizes-event-and-wedding-photo-sharing)
- ThePrint/ANI press release (2025-11-19): the selfie "instantly finds all the photos", photos are "uploaded and delivered within seconds", and it claims "proprietary, lossless Image Optimization Technology". — [ThePrint](https://theprint.in/ani-press-releases/why-traditional-photo-sharing-is-broken-and-how-kwikpic-sets-a-new-standard/2787698)
- India CSR (2025-11-26) repeats the same figures and the "less than one second" claim. It has no sponsored label, but it reads as promotional. — [India CSR](https://indiacsr.in/?p=179257)
- G2 listings repeat "up to 99.9% accuracy". — [G2](https://www.g2.com/products/kwikpic/features)
- App Store: developer Kwikpic Ai Solutions Pvt. Ltd. The listing says it "uses Artificial Intelligence to ensure effortless and quick photo sorting and delivery" and "Instantly face match, tag and notify everyone". Latest version 1.7.2 is dated Oct 17 (year not shown, likely 2026). Version notes include "Add up to 3 faces/profiles in 1 account". Rating 2.8 from 25 ratings; some reviewers object to the mandatory selfie. — [App Store](https://apps.apple.com/us/app/id1635944378?l=en-us)
- A separate "Kwikpic Business" iOS app exists for photographers. — [App Store](https://apps.apple.com/in/app/id6468774500)
- A team-member quote on the site reads "Using Facial Recognition to smartly deliver event photos…". The speaker could not be identified from the bundle. — [kwikpic.in bundle](https://www.kwikpic.in/assets/index-ChoswSHb.js)

### Gaps
- No founder interview, podcast, YourStory/Inc42/Entrackr/ET article or Product Hunt page describing the technology was found. Founder names were not found in the sources read.
- The Google Play listing returned 404 at `com.kwikpic.app`. The bundle points to package `com.kwicpic`, which was not fetched.
- Differences between the "under 1 second" and "within seconds" claims are not explained. Under 1 second probably means matching after the selfie is processed, not indexing the event; this is not stated.
- No independent accuracy benchmark exists. "99.9%" has no stated dataset or metric.
