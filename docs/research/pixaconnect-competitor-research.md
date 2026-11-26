# PixaConnect: competitor research

Source: https://www.pixaconnect.com/. All 14 feature pages plus the pricing, blog, privacy and terms pages were read on 2026-11-20. The privacy and terms pages were last updated on 2026-09-21.

## Snapshot

- **What it is:** a client-gallery platform for Indian wedding and event photographers. Guests find their photos with a selfie, galleries carry the studio's branding, and every gallery asks for a Google review and an Instagram follow.
- **Company:** Yantrashala Private Limited, India. Contact: info@pixaconnect.com.
- **Positioning:** "Every guest finds their photos with one selfie." Free for 1,000 photos, paid plans from ₹499/year, and "your originals stay on your own Google Drive."
- **Pitch on price:** it charges for the software, not for storage, because originals live on the studio's own Google Drive. This is the same hybrid-storage idea as ours (ADR 0005).
- **Front end:** Angular. A "Download the app" page exists (mobile app and camera relay), but it showed no downloads.

## Pricing (homepage, the most complete version)

| | Free | Starter | Studio (most popular) | Max (most value) |
|---|---|---|---|---|
| Yearly | ₹0 | ₹499 (₹42/mo) | ₹2,499 (₹208/mo) | ₹4,499 (₹375/mo) |
| Monthly | ₹0 | ₹79 | ₹349 | ₹549 |
| Photos | 1,000, hosted by PixaConnect | 10,000 on own Drive | Unlimited on own Drive | Unlimited on own Drive |
| Teaser reels / year | 1 | 10 | 100 | 250 |
| Face-scan delivery | ✓ | ✓ | ✓ | ✓ |
| Google review + Instagram prompts | ✓ | ✓ | ✓ | ✓ |
| Reels without "Powered by" | ✓ | ✓ | ✓ | ✓ |
| Smart client selection | ✓ | ✓ | ✓ | ✓ |
| Event pre-registration | ✗ | ✓ | ✓ | ✓ |
| Universal QR code | ✗ | ✗ | ✓ | ✓ |
| Grow Audience lead gate | ✗ | ✗ | ✓ | ✓ |
| Remove "Powered by PixaConnect" | ✗ | ✗ | ✓ | ✓ |
| Own branding on galleries | ✗ | ✗ | ✓ | ✓ |
| Own gallery address | ✗ | ✗ | ✓ | ✓ |
| Watermarks | ✗ | ✗ | ✓ | ✓ |
| Team upload | ✗ | ✗ | ✓ | ✓ |
| Gallery Insights (most-loved photos) | ✗ | ✗ | ✓ | ✓ |
| Albums | ✗ | ✗ | ✓ | ✓ |
| "Studio" (studio tools) | ✗ | ✗ | ✓ | ✓ |
| People (per-person galleries) | ✗ | ✗ | ✗ | ✓ |
| See who viewed each gallery | ✗ | ✗ | ✗ | ✓ |
| Leads from upcoming celebrations | ✗ | ✗ | ✗ | ✓ |
| AI photo tagging | ✗ | ✗ | ✗ | ✓ |
| Culling Studio | ✗ | ✗ | ✗ | ✓ |

- Billing is in INR through Razorpay (UPI, cards, netbanking). Yearly is the default.
- Clients and guests pay nothing.
- Archived and deleted photos don't count toward the photo limit.
- Refunds: generally none, but a refund can be requested within 7 days of the first purchase if the paid features weren't substantially used.
- After a downgrade, data over the new limit is kept for a grace period.
- **The site contradicts itself.**
  - The /pricing page in the browser shows the same Starter, Studio and Max grid as the homepage. Its raw HTML still says "Starter Drive" and "Pro Drive" (stale copy).
  - Its "Included in every plan" box lists team upload with per-event access and the portfolio site, yet the grid above it locks team upload until Studio.
  - The feature pages say "every feature on this page is part of every plan".
  - The Culling Studio FAQ calls it "a separate product with its own plans", but the grid puts it in Max.
  - The terms name the tiers "Basic, Studio and Premium".
  - The homepage grid is the most likely to be current.
- **Plan changes and renewals (from the terms):**
  - Upgrades start a new subscription at full price with no proration.
  - Plans renew automatically.
  - Unpaid fees have a 15-day grace period.
  - Free accounts inactive for 12 months can be closed.
  - Data is kept for 90 days after termination.
  - Prices exclude GST.
- **Pay-to-unlock commission:** PixaConnect takes a commission on gallery unlock payments that clients make through Razorpay. The rate is shown to the photographer before they turn it on. This is a second revenue stream.
- **Free trial:** the blog posts and calls to action promise "30 days free, no credit card". The terms say a trial ends by dropping to the free tier, with no automatic charge.

### Cloud-hosted plans (hidden section on /pricing, yearly only)

For studios that want PixaConnect to host the originals instead of Google Drive:

| | Starter - Cloud | Pro - Cloud | Studio - Cloud |
|---|---|---|---|
| Price per year | ₹4,999 | ₹8,999 | ₹14,999 |
| Storage | 200 GB | 400 GB | 1,000 GB |
| Teaser reels / year | 10 | 100 | 250 |
| Pre-registration, universal QR, Grow Audience, branding, no "Powered by", watermarks, team upload | ✓ | ✓ | ✓ |
| Gallery Insights, Albums, Studio tools | ✗ | ✓ | ✓ |
| Own gallery address | ✗ | ✗ | ✓ |
| People, who viewed, celebration leads, AI tagging, Culling Studio | ✗ | ✗ | ✓ |

The Monthly toggle doesn't change these prices. Hosting costs make cloud about 10 times the Drive price for a similar feature set: the cloud Starter at ₹4,999 has roughly the features of the Drive Studio plan at ₹2,499. **This supports our choice of Drive for originals. Our ₹10k a year sits between their Pro - Cloud and Studio - Cloud plans.**

## The Features page (/features)

- **Headline:** "One gallery platform. The whole job." **Subhead:** "From the first enquiry to the delivered album."
- It is a grid of 13 cards, each with a one-line pitch and an Explore link. The cards appear in the order of the sections below.
- **Every feature page follows the same template:**
  - eyebrow, H1 and a pitch paragraph
  - 3 hero figures
  - 3 or 4 numbered sections, each with three ✓ bullets
  - a three-step "How it works"
  - an "Included, not extra" price band
  - an FAQ
  - related links, the 13-feature link strip and a final call to action
- **No real product screenshots.** Every hero image is a "Drop your screenshot here" placeholder (1600×920). The images for pre-registration, people, grow-audience and gallery-insights load the 404 page.
- **The guest gallery domain is `gallery.pixaconnect.com`** (shown on the 404 page).
- **Copy that contradicts the pricing grid:** the price band on several pages says "Every feature on this page is part of every PixaConnect plan" (face-scan, grow-your-studio and others). On Pre-registration, People, Grow Audience and Insights it says "eligible plans" instead.

## Feature pages in depth

Each entry gives the page's SEO title, pitch, sections, steps and FAQ answers. The plan comes from the homepage grid.

### 1. Face-scan galleries (/features/face-scan-galleries). All plans.
- **SEO title:** "AI Face Recognition Photo Gallery — Guests Find Their Photos With a Selfie".
- **Pitch:** a QR at the venue, a selfie in the phone browser, every photo the guest is in. "3,000 photos to 300 people without sending a single WhatsApp."
- **Hero figures:** "1 selfie", "No app", "1,000 free".
- **How guests get their photos:**
  - It works from a QR standee, a WhatsApp link or an Instagram DM.
  - Guests see only their own photos, never the whole gallery.
  - Guests can re-scan later, and their photos stay downloadable.
- **Built for Indian weddings:** low light, sangeet colours, movement, 500 guests, "the bride in 2,000 of 5,000 frames".
  - All faces are clustered into people first, then the selfie is matched against the **whole person**, not one frame.
  - Groups can be named (Bride / Groom / Guest 1) so the dashboard "reads like a guest list".
  - **VIP flag** (bride, groom, parents): their photos get priority in albums and highlights.
- **Privacy and control:**
  - Face search is on or off per gallery (on for the wedding, off for a corporate event).
  - Optional **phone or PIN gate** before scanning.
  - Delivered galleries can be closed or archived any time.
- **Live delivery:** camera Wi-Fi/FTP relay, mobile app or laptop folder sync. Photos are processed as they land, and second shooters upload live. "Guests … walk out with their photos the same night."
- **Steps:**
  1. One project per event, giving a branded link and a QR standee.
  2. Upload: faces are detected and grouped, and can be checked and named in the dashboard.
  3. Guests selfie-search, then view, download and share.
- **FAQ:**
  - No app or account is needed.
  - Guests never see the whole gallery; the full gallery stays with the photographer and the client who holds the selection link.
  - Included on the free plan.
  - Face search can be turned off, and a phone or PIN can be required.
  - The same person in two galleries scans once per event, and their download links keep working.
  - Groups can be named and marked VIP.

### 2. Grow your studio (/features/grow-your-studio). All plans.
- **SEO title:** "Get Google Reviews & Instagram Followers From Every Client Gallery".
- **Pitch:** ask for the review "the second someone sees themselves in a beautiful photo". "Three hundred guests, three hundred chances."
- **Hero figures:** every guest is asked for a review, every gallery nudges a follow, ₹0 extra.
- **Google reviews:**
  - One review link per studio, applied to every gallery.
  - The prompt shows at download time.
  - Optionally, the review becomes **a required step before the full-resolution download**.
  - It works for guests, not only the paying client ("300 people, not 2").
- **Instagram:**
  - A follow nudge on the gallery's **closing page** (it needs only the handle).
  - **Selfie-by-DM:** a guest DMs a selfie to the studio's Instagram and gets their photos, with following built into the flow. This needs the Instagram account connected.
  - The studio's handle and branding are on every photo a guest shares.
- **At the venue:**
  - A printable QR standee per event, **or one universal QR for the studio**.
  - Scans and matches are tracked per gallery.
  - Guests keep a **personal page** to come back to.
- **Steps:**
  1. Add the review link and handle once in studio settings. Galleries inherit them and can override.
  2. Deliver with face-scan.
  3. The review prompt appears before download, and the follow nudge on the way out.
- **FAQ:** the review gate can be required or kept gentle; the follow nudge needs only the handle; it's included on all plans; it reaches every guest, not just the couple.

### 3. Pre-registration (/features/pre-registration). Starter and up.
- **SEO title:** "Event Pre-Registration — Guests Get Photos by WhatsApp".
- **Pitch:** share a QR **before** the event (in the invite, a WhatsApp group, or a standee at the mehendi). Guests register with phone, name and one selfie days ahead. When the photos are matched, each guest gets **a personal WhatsApp message** linking to their own photos.
- **Hero figures:** "Before the event", "WhatsApp", "Zero scans".
- **Before the event:**
  - A print-ready QR from the dashboard, "up to poster size", sized for invites, standees or a WhatsApp status.
  - Registration is phone, name and one selfie, and takes about a minute.
- **After upload:** the same face matching as face-scan, one WhatsApp message per guest, and no second scan.
- **Why it matters:** it reaches guests who leave early or miss the standee.
- **FAQ:**
  - It is separate from the face-scan a guest does in the gallery.
  - Nothing is needed at the venue.
  - Available on "eligible plans".
- **For us:** this needs a WhatsApp template message, because the studio sends it first. It also means storing the selfie embedding until the event is processed, which conflicts with our "delete the selfie right after matching" rule unless the selfie is matched at registration time.

### 4. Branded galleries (/features/client-galleries). Studio and up (on the grid).
- **SEO title:** "White-Label Client Gallery Software for Photographers in India".
- **Hero figures:** "Full white-label, logo to favicon", "Curated premium themes, your accent", "Per gallery: override any studio default".
- **Studio branding:**
  - Logo, colours, typography, **loading screen**, tab title and favicon.
  - Only an optional small "powered by" line in the footer.
  - Studio defaults with per-gallery overrides.
- **Themes:**
  - Curated presets (editorial, minimal, cinematic) plus an accent colour and font choices.
  - **An edited theme is saved as a private studio version.**
- **Experience:**
  - Opens fast from a WhatsApp link on phones.
  - Face search, favourites, downloads and the review prompt sit in one branded frame.
  - **Video delivery** and a **highlights strip** are inside the gallery.
  - Optimised previews with full-resolution downloads.
- **FAQ:**
  - Fully white-label.
  - Custom domain: "Ask us" (the pricing grid separately sells "Your own gallery address").
  - Themes are free on all plans. This contradicts the grid, where "Your branding on galleries" is Studio and up.

### 5. Smart selection (/features/photo-selection). All plans.
- **SEO title:** "Client Photo Selection & Online Proofing Gallery for Photographers".
- **Pitch:** "No more screenshots on WhatsApp and 'photo number 1,234'." The client shortlists, adds requests and submits once. Full resolution stays locked until the balance is paid.
- **Hero figures:** "Per category selection limits", "One submit instead of 40 messages", "Pay-to-unlock".
- **Limits:**
  - Separate quotas for **album, editing and prints**, set per event or overall.
  - Live counters; the gallery stops at the limit ("we picked 600 for a 40-page album never happens").
  - Special requests attached to specific photos.
- **Get paid:**
  - Watermarked previews while a balance is pending.
  - Unlocks automatically on payment.
  - The blog calls this the "gallery block feature".
- **Curated delivery:** a highlights strip, ordering by quality, and a shortlist mode with quotas per category.
- **Steps:** set limits, the client shortlists, they submit once, and the studio gets an **exportable list**. Downloads unlock when paid.
- **FAQ:** limits per category and event; pay-to-unlock; nothing to install.
- **Missing compared with ours:**
  - Several selectors with a merge view
  - Important / Remove marks
  - A timer and reminders
  - Exporting the picks into Drive folders

### 6. People (/features/people). Max only.
- **SEO title:** "People — A Named, Shareable Gallery for Every Guest".
- **Hero figures:** "Automatic", "Named + roled", "One link".
- **Where it comes from:**
  - It reuses the face-scan clusters with no re-scan.
  - One page per person, with a **cover photo and photo count**, created automatically as photos process.
- **Who's who:** rename "Person 4" to a real name and tag a role (bride, groom, bridesmaid, best man, or anything custom). Changes apply instantly.
- **Sharing:**
  - Each person has their own link and sees only their own photos.
  - **Links already shared keep working even if the studio's plan changes.**
- **FAQ:** naming is optional; there is no access to other people's photos; available on eligible plans.

### 7. Culling Studio (/features/ai-photo-culling). Max only, or a separate product.
- **SEO title:** "AI Photo Culling Software for Wedding & Event Photographers".
- **Hero figures:** "Sharpness: subject-level scoring", "Bursts: near-duplicates grouped", "Ranked: best frame first".
- **What it flags on upload:**
  - **Laplacian and Tenengrad sharpness** and sharpness of the main subject
  - Motion-blur likelihood
  - Noise and grain
  - **EXIF** (camera, lens, ISO, shutter) stored for filtering
- **Near-duplicates:**
  - **Perceptual, difference and colour hashes** group bursts ("the 14 frames of the varmala toss").
  - The sharpest frame is surfaced and the rest are flagged, not deleted.
- **Quality-first galleries:** sorting by quality, highlights from the top of the ranking, and face-search results ordered sharpest first.
- **FAQ:**
  - What it detects: as above.
  - **"Culling Studio is a separate product with its own plans."**
  - It never deletes.
  - **No editing or colour grading.**
- **Our take:** these are classic computer-vision scores, not a learned aesthetic model. They're cheap to copy on CPU.

### 8. Team upload (/features/team-upload). Studio and up.
- **SEO title:** "Team Upload — Multiple Photographers, One Client Gallery".
- **Pitch:** "Four cameras, one gallery."
- **Hero figures:** "Any role", "Per event assignment", "Edit / view access levels".
- **Your team:**
  - Invite by email, active immediately.
  - Assign to a **project or to single events** inside it ("the sangeet team never touches the reception gallery").
  - **Edit** (upload) or **view-only** access.
- **Uploads:**
  - From the app, laptop or a synced folder; everything merges into one event.
  - Culling and face grouping run across the whole team's photos.
  - **Uploads lock once the gallery is delivered**, and only the owner can reopen.
- **Control:** members see only the galleries they're assigned to; delivery, branding, pricing and the client stay with the owner; access can be removed any time.
- **For us:** this matches our team roles. Their crew are logins with event-scoped upload access; our crew are not users by design.

### 9. Album designer (/features/album-designer). Studio and up ("Albums").
- **SEO title:** "Wedding Album Design Software — Layouts, Text, Binding & Export".
- **Hero figures:** "Spreads from the client's picks", "Proof link: online approval", "PDF or PSD".
- **Layouts:**
  - Templates sized by how many photos a spread holds ("a 40-page album from 120 selections in minutes").
  - Drag, swap and reorder across spreads.
  - **Freeform text boxes** (size, alignment, font).
  - **Lay-flat or booklet** binding per album; booklet splits at the fold and applies only to two-page spreads.
  - Album themes.
- **Proofing:**
  - An online proofing link per album.
  - The client flips through, comments and approves, with the approval recorded.
  - PDF proof export.
- **Offline:**
  - An "offline studio" in the browser that uses a **local folder** with no sign-in and no backend.
  - The same editor, which syncs back when online.
- **Export:**
  - A print-ready PDF or a **layered PSD pack per sheet**.
  - A **live low-resolution warning** before export.
  - The approved design stays in the account and can be revised.
- **FAQ:** "AI-assisted layout on eligible plans". The blog mentions face-aware placement.

### 10. Portfolio site (/features/photographer-portfolio). Free plan.
- **SEO title:** "Photographer Portfolio Website Builder With Lead Capture".
- **Hero figures:** "Minutes", "Quote form", "9 looks".
- **Collections:**
  - Photos picked from delivered galleries with no re-upload.
  - Collections (weddings, pre-wedding, events) each have their own page and link.
  - Reorder, feature or hide with one tap.
- **Leads:** a quote form whose enquiries arrive with event details and are answered with a branded proposal. Enquiries are tracked.
- **Looks:**
  - Nine curated looks, each with its own palette and fonts ("bright festival" to a "stark white-cube gallery").
  - Studio branding is applied on top.
  - Pages are fast and **indexable**.
- **Own domain:**
  - DNS verification, the same as branded gallery domains.
  - "Rolling out on eligible plans."
  - The site keeps working at its PixaConnect address either way.

### 11. Quotations and proposals (/features/quotations-proposals). The grid only says "Studio".
- **SEO title:** "Photography Quotation & Proposal Software for Studios in India".
- **Pitch:** "From enquiry to 'yes' in one link."
- **Hero figures:** "Packages", "One link", "Accepted".
- **Packages:** reusable (wedding, pre-wedding, corporate), each with **deliverables, team, days and INR pricing**. Add-ons and custom lines can be added per proposal.
- **Proposals:**
  - "A proposal page, not a PDF": a branded microsite per enquiry with portfolio work, packages, price and an **Accept** button.
  - Acceptance is tracked.
  - Portfolio quote requests are answered this way.
- **After yes:**
  - An invoice is raised.
  - **Payments and earnings** are tracked.
  - The gallery is delivered to the same client, with pay-to-unlock.
- **FAQ:** online acceptance, invoicing in the same account, and the free plan "see pricing".
- **Missing compared with ours:** no GST presets, invoice numbering, versioned quotations, PDF output, bookings with functions or a crew calendar. There is no mention of GST anywhere on the site.

### 12. Grow Audience (/features/grow-audience). Studio and up.
- **SEO title:** "Grow Audience — Capture a Lead From Every Gallery Guest".
- **Hero figures:** "Phone + name, or Instagram", "Before any photo loads", "One toggle per studio".
- **Two ways in:** verify phone and name by **WhatsApp OTP**, or follow the studio's Instagram (needs Instagram connected). The guest clears whichever is faster for them.
- **Why studios turn it on:** every wedding yields verified phone numbers and names, or real follows.
- **Control:**
  - Switched on per studio, choosing phone, Instagram or both.
  - **Applies only to new galleries**; existing ones are unchanged.
  - It pairs with the review and follow prompts, which come after the gallery opens.
- **FAQ:** what it is; the guest picks the method; it does not replace the review prompt; eligible plans.

### 13. Gallery Insights (/features/gallery-insights). Studio and up; visitor detail and celebration leads are Max.
- **SEO title:** "Gallery Insights — See Which Photos Your Clients Love".
- **Hero figures:** "Most-loved photos", "Per gallery and studio-wide" (a drawer per project plus one Insights page), "Off until you switch it on".
- **Most-loved:**
  - Opens, time spent, favourites, shares and downloads combine into a **love score**.
  - A gallery can be sorted by it.
  - It can **suggest an album**, send photos to a **teaser reel**, or add them to the **portfolio** in one step.
- **Who visited:**
  - Each signed-in guest, when they came, and what they viewed and downloaded.
  - Anonymous visits are counted.
  - Visits, downloads and shares over time.
  - A **nudge when a client's selection has stalled**.
  - **Guest list as CSV.**
- **Celebration leads:**
  - Face-scan guests are asked **once** whether they have a celebration coming up, "at a natural pause, never over another prompt".
  - Never asked on the client's selection link; not asked again after an answer or dismissal.
  - A lead becomes a proposal in one tap.
- **Transparency:**
  - Off by default, with studio defaults and per-gallery switches.
  - A notice under the gallery gate or in the footer, naming the studio.
  - Guests can opt out for their visit.
- **FAQ:** what's tracked; guests are told; who is asked; "celebration leads on the top plan".

### Not on a feature page
- **Teaser reels** (1/10/100/250 a year by plan; no reel caption without "Powered by"). The only other mention is that Insights can send top photos to a reel.
- **AI photo tagging** (Max).
- **Watermarks** (Studio and up). Their pay-to-unlock previews are watermarked.
- **Universal QR** (Studio and up; mentioned on Grow your studio).
- **Mobile app and camera relay:** "Download the app" points to /downloads, which shows "No downloads yet". The app isn't public.

## Tech and privacy facts (from their privacy policy)

- **Face model: InsightFace/ArcFace, self-hosted.** Those pretrained weights are not cleared for commercial use, which is a possible licence weakness (our Hard rule 5).
- Hosting is Microsoft Azure AKS in India. Cloudflare serves the CDN and image processing, R2 stores image variants, Google Drive stores originals on Drive-backed plans, Razorpay handles payments, MSG91 sends WhatsApp OTP and messages, Meta verifies Instagram follows, and PostHog runs analytics.
- Guest sign-in uses a PIN, WhatsApp/SMS OTP, or Google/Apple.
- **Selfie embeddings are kept** for the life of the gallery or until a deletion request. Face embeddings from uploads are deleted with the project. Backups persist for 30 more days.
- Consent is "implied by uploading a selfie". There is no separate consent screen. Photographers can turn face detection off per project.
- **Embedding details:** 512-number embeddings, stored "linked to the corresponding photograph or user profile". The terms say **"the selfie image itself may be stored temporarily or as part of the user's profile for re-matching"**, so selfie images may be kept, not just the embeddings. Instagram DM selfies are matched the same way.
- **Minors:** embeddings are made for everyone in the photos, children included. The photographer is responsible for consent, and parents have to ask for deletion.
- **Gallery Pass:** after verifying, a guest gets a signed pass tied to that one gallery, used for selection and downloads.
- **Download quality** is set by the photographer: social, medium, high or original, with optional watermark.
- **Instagram follow gate:** usually the guest just says they followed. It is checked through Meta's API only where that access exists.
- **Other services:** Google Places is used for the review nudge. Sign in with Apple is supported. Drive OAuth tokens are encrypted with Fernet. Media goes through time-limited signed URLs.
- **Logs and analytics:** PostHog analytics are kept for 26 months, server logs for 90 days, and payment records for 8 years.
- **Legal setup:** liability is capped at the greater of 12 months' fees or ₹10,000. Disputes go to arbitration in Mumbai. The registered office address is left as a placeholder ("[Registered Office Address]").
- **What the terms call the product:** "a camera-to-cloud delivery platform". The terms describe galleries, the album designer, studio operations (team, projects, proposals, invoicing), the portfolio and a mobile app. AI culling scores and "scene classification" are mentioned.

## Blog (26 posts, all read)

**Two kinds of posts, with different claims:**
- **Older SEO posts, dated 2026-03-11:** five comparisons, the AI-tools and culling guides, the workflow guide, the instant-sharing guide and ten city pages. They describe a different, broader product:
  - **AI auto colour grading and editing**, with LUT and preset support and a **"preset marketplace"**
  - AI culling covering **expressions, closed eyes and composition**
  - **"Smart Categorization"** by ceremony stage
  - **3D digital albums**
  - A **desktop sync app**, camera FTP relay and PWA
  - A print store "coming soon"
  - "Personal AI learning" planned
  - A "strictness level" setting for culling
  - **None of this appears on the current feature pages**, which say "Does PixaConnect edit my photos? No." Treat these as old or aspirational claims.
- **Newer posts, dated 2026-08-24:** all-in-one software, CRM, getting more clients, AI album design, face-recognition sharing. They follow the current story: lead to quote to invoice to delivery, all in one platform.
  - They also claim **versioned quotations**, a **marketplace listing** where couples search photographers by city and style, **team payouts**, **"AI culling and editing in your own style"**, and **face-aware album placement**.
  - None of these has a feature page yet.

**Notable posts:**
- **All-in-one studio software:** the stack it claims to replace (gallery $20–50, culling $10–30, editing $10–30, CRM $20–40, site $15–30, so $75–180+ a month). Seven jobs: Book, Shoot, Cull, Edit, Deliver, Get paid, Grow. It also gives a buyer's checklist: covers the business half, real-time delivery, local payments, team access, clean exit.
- **Photography CRM:** the leaky funnel (slow first reply, quote never sent, no follow-up, lost context). The CRM chain is capture, versioned quote, follow-up reminders, invoice, then payment tied to gallery delivery. Follow-up reminders aren't on any feature page.
- **Stop delayed payments:** the "Gallery Lock" feature. Thumbnails stay visible, and full-resolution downloads and digital albums sit behind payment through the "integrated payment gateway", which unlocks instantly.
- **Select wedding photos from Google Drive:** a **free tool for couples, "PixaConnect Select"**. The couple pastes a public Drive folder link and gets a gallery with heart, skip and comment, plus a share link for the photographer. No account is needed, and the photographer doesn't have to sign up. The post also gives selection numbers: album 60–120, retouching 30–60, social 20–40, parents' prints 15–25. Each partner (and the parents) picks separately, then they merge. **This is a way in for couples whose studios dump photos in Drive, and the guidance overlaps with our selection flow.**
- **Instant gallery sharing for Indian weddings:** uploads resume over 4G/5G, sub-galleries per ceremony each with its own QR, or a master gallery with filtering. It claims the model handles "heavy bridal makeup, jewellery, veils, turbans". ROI pitch: 40 weddings × 8 hours × ₹2,000 an hour = ₹6.4 lakh.
- **Comparison posts** (Pixieset, Aftershoot, Narrative Select, FotoOwl, Samaro AI): each says "use them if you want one tool, use us for everything". Their tables give PixaConnect ✓ on every row.
- **City pages** (Mumbai, Delhi, Bangalore, Hyderabad, Chennai, Kolkata, Jaipur, Pune, Ahmedabad, Lucknow): one template filled with local venues and ceremony names.
  - They suggest charging couples an "instant gallery sharing" premium, from ₹8–15k in Lucknow to ₹1–2 lakh in Jaipur.
  - Claims found only here: drone content, an analytics dashboard (Bangalore), "99.9% uptime", one-tap Instagram Stories sharing, PIN-protected pre-release galleries, sneak peeks for the couple with the full gallery locked (Delhi), and a battery-efficient mobile app.

## Compared with Studio Slate

**They have and we don't (yet):**
- Google review gate before download
- Instagram follow nudge and selfie-by-DM
- Grow Audience lead gate
- Event pre-registration with a WhatsApp push
- Live camera FTP relay
- Per-person galleries
- Culling scores
- Album designer with PSD export and offline mode
- Portfolio site
- Gallery Insights and celebration leads
- Teaser reels
- Pay-to-unlock downloads (our CLAUDE.md lists pay-balance-to-unlock as rejected scope)

**We have and they don't:**
- Bookings with functions, POCs, crew and clash checks
- GST invoices with presets and versions
- Quotation maker with PDF versions
- Billing passcode
- Selection with Important/Selected/Remove marks, merge of several selectors, a timer and tapering reminders
- Export of selected originals inside Drive by function
- Selfie deleted right after matching, plus an explicit DPDP consent screen
- A commercially clean face model path

**Price:** their paid range is ₹499–₹4,499 a year. Our planned ₹10k/studio/year is 2–20× higher, so the case for it has to rest on booking, billing and selection.
