# Plan: closing the gaps with PixaConnect

Written 2026-11-21, from `pixaconnect-vs-studio-slate.md` and a check of the current code.

**Status:**
- Nothing below is built.
- It is a proposal for the owner to approve, change or cut.
- Sizes are rough developer-days for one person, including tests.

## The short version

- **Wave 1 (about 2 weeks):** six small features we can build now with no new services or monthly cost.
- **Wave 2 (about 4–6 weeks):** the 1.1 features studios will ask for first. Two of them need your decision on face data and payments.
- **Wave 3:** heavy or costly work. Hold it until real studios ask for it.
- **Not planned:** PixaConnect's production tools (culling, album design, reels). They are a different product, and we compete on running the studio, not editing.

Before any of this, four decisions are yours (next section). The rest of the plan depends on them.

---

## 1. Decisions needed first

**Approved by the owner on 2026-11-26: all four recommendations below (D1–D4), as written.**

| # | Question | Why it matters | My recommendation |
|---|---|---|---|
| D1 | **Guest search without signing in?** PixaConnect lets a guest take a selfie straight away. We ask for WhatsApp or Google sign-in first. | Sign-in is our biggest friction point at the venue. But it tells the studio who looked and lets us send photos on WhatsApp. | **Keep the consent screen. Make sign-in optional**: search first, then "Send these to my WhatsApp" asks for the number. A guest who doesn't sign in gets results only on screen. |
| D2 | **Review prompts** (ask guests or the couple for a Google review). Today this is rejected scope. | PixaConnect makes it a headline feature, and reviews bring studios new clients. | **Allow a polite, optional prompt** after a download or selection, linking to the studio's Google review page. **Never** make it a gate before downloads. |
| D3 | **Pre-registration** (guests send a selfie before the event; photos arrive on WhatsApp after). | To match photos that don't exist yet, we must **keep the guest's faceprint** (numbers, not the image) until the photos are uploaded. Today we keep nothing after matching. | **Allow it with its own consent text**: "We keep a face code, not your photo, until this wedding's gallery expires." Delete it on expiry and on "Forget me". Never keep the selfie image. |
| D4 | **Collecting guests' contact details** (PixaConnect "Grow Audience", Instagram follow gate). | It is a growth tool for studios, but it gates photos behind marketing. | **No gate.** Keep today's optional Instagram follow prompt and Enquire card. Show the studio a list of signed-in guests who agreed to be contacted (a tick box on the consent screen). |

**Still rejected unless you say otherwise:** pay-balance-to-unlock downloads, contract e-sign, the client portal.

---

## 2. Wave 1: quick wins (no new services, about 2 weeks)

**Built and tested locally on 2026-11-26** (not committed yet). Changes from the plan:
- Highlights are chosen automatically (sharpness plus the love score), because the studio app shows upload progress, not thumbnails.
- The upload lock stops photographers and editors; owners and managers can still upload.
- The studio QR has its own page `/s/<code>`, because the public portfolio was removed on 2026-11-12.

| # | Feature | What we build | Fits the code because | Size |
|---|---|---|---|---|
| 1 | **Gallery highlights and smart order** (a 1.1 item) | The studio stars photos as highlights, which show first in a strip. "Best first" ordering uses a sharpness score computed when the web copy is made, plus picks, views and downloads. | `photos.position` exists. `gallery_views` already records views and downloads per photo. Picks are in `gallery_picks`. The worker already reads each image. | 3 days |
| 2 | **Love score** in event insights | A per-photo score from views, downloads, picks and "Important" marks. Shown as a "Most loved" list in the gallery panel, and used to pre-fill highlights. | All the inputs are already stored. | 2 days |
| 3 | **Couple accepts the quotation online** | An **Accept** button on the quotation share link. It records the version, time and name, then tells the studio. It is not a signature, and the studio still clicks "Mark as booked". | `accepted_version` is already on the booking. The share link already shows the latest version. | 2 days |
| 4 | **Download sizes** | Guests and the couple choose a size: social (1080 px), high (2048 px), or the original from Drive for the couple. | The 1080 px size is resized from the 2048 px copy as the image is served. Originals stay in Drive, so no big files pass through us (hard rule 3). | 2 days |
| 5 | **One studio QR** | One QR code for the whole studio. It opens a page of the studio's live events, the guest picks one, then the usual flow runs. | Search stays inside one event (a hard rule), so this is only a chooser in front of today's flow. The portfolio QR already exists. | 1.5 days |
| 6 | **VIP and named people; upload lock** | Name a face group and mark it VIP, so VIPs sort first in the people view. Add a "Delivered: lock uploads" switch per gallery, so only the owner can add or remove photos after delivery. | `people.name` already exists; we add `is_vip`. The lock is one flag checked in the upload service. | 2 days |

**Wave 1 total:** about 12–13 days, with no new monthly cost and no new third-party accounts.

---

## 3. Wave 2: the 1.1 features studios will ask for first (about 4–6 weeks)

| # | Feature | Approach | Needs | Size |
|---|---|---|---|---|
| 7 | **Lighter guest gate** (after D1) | Consent screen, then selfie, then results. Sign-in moves to "Send to WhatsApp" and "Download all". Rate limits and the liveness check stay. | Your decision on D1. A review of the privacy text. | 3 days |
| 8 | **Pre-registration with a WhatsApp push** (after D3) | A guest registers before the event: consent, two selfies, then the faceprint is kept and the selfie deleted. When photos are uploaded, a job matches them and sends one WhatsApp message. | Your decision on D3. An approved WhatsApp **template** (studio-initiated, so each message costs a fee). Deletion on expiry. | 6 days |
| 9 | **Payment on invoices: UPI QR first, then links** | Step 1: print a UPI QR on invoices and receipts from the studio's own UPI ID, for that exact amount. This is free and the money goes straight to the studio. Step 2: Razorpay payment links on the studio's **own** Razorpay account, marked paid automatically by webhook. | Step 1 needs nothing. Step 2 needs each studio's Razorpay keys, stored encrypted. India only: for US studios read the region and hide this. | 2 + 5 days |
| 10 | **Personal guest links** | The couple shares a link for one person (for example "Nani's photos"). It is built from a named face group and is a signed, expiring link. | Builds on #6. | 3 days |
| 11 | **Review prompt** (after D2) | After a download or a finished selection, an optional card: "Enjoyed your photos? Review Aangan Studio on Google." It links to the studio's review page. No gate. | Your decision on D2. A Google review link in the studio profile. | 1 day |
| 12 | **Richer portfolio** | Collections made from galleries (only photos the studio marks public), three or four layouts and an enquiry form per collection. | Builds on today's `/p/[slug]`. | 5 days |
| 13 | **Custom gallery and portfolio domain** | The studio points `photos.theirstudio.in` at us. Cloudflare custom hostnames give it HTTPS. | **A cost question:** Cloudflare for SaaS is free for the first 100 hostnames, then paid per hostname. Needs your OK (hard rule 3). | 4 days |

**Wave 2 total:** about 30 days.

---

## 4. Wave 3: heavy or costly (hold until studios ask)

| # | Feature | Why wait |
|---|---|---|
| 14 | **Camera FTP relay** for live delivery at the venue | Needs an always-on FTP server and testing with real cameras. It could run on the beta Oracle server, feeding R2 staging and then the same pipeline. |
| 15 | **Hosted originals add-on** | Storage cost per studio, so it needs a price first (pricing is still open). |
| 16 | **Paid downloads and wallet** | Razorpay Route, payouts and KYC for every studio. A big compliance job. |
| 17 | **Mobile upload app, laptop folder sync** | Already planned for Later (Windows app, then mobile). |

## 5. Not planned

These are PixaConnect strengths we choose not to chase in V1 or 1.1:
- **AI culling, album designer with PSD export, teaser reels, AI tagging:** a separate production product.
- **Selfie by Instagram DM:** needs Meta app review, and the selfie would pass through Instagram, so we couldn't promise to delete it.

---

## 6. Suggested order

1. Make decisions D1–D4 (this week).
2. Wave 1, items 1 to 6, in that order. Each is shippable on its own.
3. Then items 7, 9 (UPI QR only), 11 and 8. These hit guest friction, getting paid and reviews.
4. Then 10, 12, 9 (payment links) and 13.
5. Wave 3 only when a paying studio asks.

**Expected effect on the comparison scores** (from `pixaconnect-vs-studio-slate.md`, estimated):
- Wave 1 and Wave 2:
  - delivery 6.3 → about 7.5
  - growth 6.0 → about 7.0
  - quotations 8 → 9
- Overall average: 6.0 → about 7.0, above PixaConnect's 6.7.
- PixaConnect stays ahead on production tools and price.

## 7. What to lead with in marketing meanwhile

These are the things PixaConnect can't match today:
- GST quotations and invoices
- bookings with functions and clash checks
- multi-selector album selection with Drive export
- privacy (consent, selfie deleted, licensed model path)

The marketing site's four focus features already cover these.
