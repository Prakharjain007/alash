# Kwikpic vs Studio Slate

Written 2026-11-27, updated the same day.

**Sources:**
- Kwikpic's weddings page and llms.txt
- the owner's fuller feature analysis, which also draws on Kwikpic's helpdesk and business app listings

The photographer-dashboard page renders only in JavaScript, so its screens weren't read. Kwikpic's figures are their own claims (for example "99.9% accuracy").

**Status:** research only. Nothing here is approved or built. Take feature ideas only: never copy their name, copy or design (CLAUDE.md).

**In one line:** Kwikpic is a delivery and gallery product with add-ons for sale. Studio Slate runs the whole studio (booking, quotations, GST invoices, crew, selection) and does delivery too.

## 1. Feature by feature

✅ = we have it · ◐ = partly · ✗ = we don't · ⛔ = rejected or out of scope

### AI and guest flow

| Kwikpic | Studio Slate | |
|---|---|---|
| Face matching across the event, "99.9%" | ONNX on CPU behind an interface. The face AI reads the original, not the 2048 px copy. Our own fine-tune is measured (TAR@1e-3 0.566). | ✅ |
| QR → contact details → selfie | QR → consent screen → selfie. Sign-in is optional (D1). | ✅ |
| Liveness check, an **extra that costs 2 credits per guest** | Blink liveness on every search, included | ✅ ahead |
| Selfie storage not stated | Selfie deleted after matching; faceprints deleted on expiry; "Forget me" | ✅ ahead |
| **Family profiles:** 1 main face + 2 more (mobile app only) | One face per search | ✗ |
| No manual face tagging | We can name people and mark VIPs, but we can't merge or split people either | ◐ same |
| People gallery and "close friends" (mobile app only) | People view in the gallery | ◐ |

### Access and privacy

| Kwikpic | Studio Slate | |
|---|---|---|
| Per-guest roles: admin / full / partial | Per-gallery: private (everything) or face-only | ◐ |
| **Partial access = own photos + Highlights** | Face-only guests see only their matches; highlights are filtered to them too | ✗ (easy) |
| Anonymous viewing (₹2,000 add-on) | No sign-in needed (D1), included | ✅ |
| Invite-only groups | PIN or album ID + date; no approved-phone list | ◐ |
| Downloads on/off (₹2,000), screenshot block | `guest_downloads`, `client_downloads`, `screenshot_protection`, included | ✅ |
| Group ownership transfer | Not built (bookings belong to the studio, so it's rarely needed) | ✗ low value |

### Upload

| Kwikpic | Studio Slate | |
|---|---|---|
| Computer upload; desktop app ("1,000 photos in 5 min") | Browser upload with drag-and-drop of files or a whole folder | ✅ |
| **One-Shot Upload: subfolders become folders** (Haldi/, Mehendi/…) | A dropped folder goes into **one** chosen folder; subfolders aren't split out | ◐ |
| Import from a link (Drive, Dropbox, OneDrive) | Not built | ✗ |
| Instant camera / folder upload (₹3,000) | Not built (Wave 3 #14, camera FTP) | ✗ later |
| Video, YouTube links | Out of scope | ⛔ |
| Guest upload folder | Not built, not in the PRD | ✗ skip |

### Delivery, gallery and branding

| Kwikpic | Studio Slate | |
|---|---|---|
| Several download sizes | Social 1080 px, high 2048 px, the original from Drive for the couple | ✅ |
| Watermark (₹2,000) | Watermark added as images are served, included | ✅ |
| 50+ gallery designs (₹2,000): layout, colour, fonts, cover, **cover focal point** | A few studio-chosen themes and a cover photo; no focal point | ◐ |
| Branded QR, invite and join pages | Studio branding on the QR poster and guest pages | ✅ |
| Sponsor branding (₹4,000) | Not built (corporate events, not weddings) | ✗ skip |
| Digital flipbook (₹3,000; up to 100 photos, PIN, page-turn) | Not built | ✗ |
| Portfolio site, custom-built apps | Studio QR page; richer portfolio is Wave 2 #12; branded apps rejected | ◐ |
| Offline viewing in their app | No app (web only by plan) | ⛔ |

### Selection, analytics and business

| Kwikpic | Studio Slate | |
|---|---|---|
| Client favourites + comments (₹2,000) | Selected / Important / Remove, several selectors, merge view, pick limit, timer, WhatsApp reminders | ✅ ahead |
| TXT/CSV of selected filenames; desktop app copies originals | Selections Excel export, plus originals copied in the studio's Drive into Selected/Important/With comments with Comments.txt | ✅ ahead |
| Registration data and leads | Contact opt-in list (D4), views Excel, love score | ✅ |
| Analytics (₹2,000) | Views and downloads per photo, "Most loved", included | ✅ |
| Multiple logins (₹2,000) | Team with owner / manager / photographer / editor roles | ✅ ahead |
| Wallet, paid downloads | Wave 3 #16 | ✗ later |
| WhatsApp delivery | Built | ✅ ahead |
| Booking, quotations, invoices, crew, clash checks | Built (S1–S6) | ✅ ahead |

## 2. Worth building (ranked)

These need no new paid service unless the item says so.

1. **"My photos + highlights" visibility** (about 1 day). This is a third option next to private and face-only. In `visible_photo_ids` (`backend/app/features/gallery/public.py:210`), add the top highlight IDs to the guest's matches. Search still stays inside one event.
2. **Keep subfolders on upload** (about 2 days). When a studio drops "Wedding/Haldi, Mehendi, Reception", offer to make one folder per subfolder, and match them to the booking's function names where they agree. The browser already reads the folder tree (`frontend/src/features/media/folder-files.ts`). This is the biggest time-saver for studios.
3. **Family search, up to 3 faces** (2–3 days). Allow more selfies in one session and show all their matches together. Each selfie is still deleted. **Needs your decision:** the consent text must say the guest has permission from the people they add, and children need a parent's consent under DPDP.
4. **Cover focal point** (about half a day). The studio taps the important spot on the cover photo, and we store x/y so phone crops keep faces in frame.
5. **Invite-only gallery** (1–2 days). Only phone numbers on a list the studio uploads can open it, checked with a one-time code.
6. **Import from a Drive link** (3–4 days). This depends on the open Google Picker question: does a Picker selection grant access under `drive.file`? Dropbox and OneDrive can wait until studios ask.
7. **Merge or split people** (2 days). Kwikpic can't do this either. It would let a studio fix a wrong grouping before VIP and personal links (Wave 2 #10) rely on it.

**Skip:** guest uploads, sponsor branding, YouTube and video, ownership transfer, offline app viewing.

**Flipbooks:** wait. They're decorative, but couples like them. If studios ask, a simple page-turn view of the Selected photos would be about 3 days.

## 3. What to say in marketing

- **Everything included.** Kwikpic sells watermark, analytics, downloads on/off, anonymous viewing, client favourites, multiple logins and gallery designs as ₹2,000–₹4,000 add-ons, and liveness costs credits. All of these are in Studio Slate's single plan.
- **Your originals are never at risk.** If a Kwikpic plan isn't renewed, photos over the free limit are **deleted after a week**. Our originals live in the studio's own Google Drive, so nothing is lost if they stop paying.
- **Privacy we can prove:** a consent screen, a liveness check for every guest, the selfie deleted at once, and faceprints deleted on expiry.
- **Selection that goes all the way to the album:** several selectors, Important and Remove marks, reminders, and originals sorted in Drive. Theirs is favourites, comments and a filename list.
- **The studio runs on it:** bookings, quotations, GST invoices and crew. Kwikpic has none of these.

## 4. Their prices (for `pricing-plans-india-us.md`)

From their helpdesk and llms.txt; possibly out of date.

| Plan | Price | Photo limit |
|---|---|---|
| Free | ₹0 | 1,000 in year 1, then 100 a year |
| Basic Lite | ₹169/yr | 1,000 |
| Basic | ₹3,490/yr | 20,000 |
| Standard | ₹7,490/yr (or ₹849/mo) | 1,00,000 |
| Essential | ₹14,990/yr (or ₹1,699/mo) | 2,00,000 |
| Premium | ₹29,990/yr | 5,00,000 |

**Add-ons:**
- ₹2,000 each: downloads on/off, anonymous viewing, watermark, client favourites, multiple logins, gallery designs, analytics
- ₹3,000 each: flipbooks, instant camera/folder upload
- ₹4,000: sponsor branding

It isn't clear whether add-ons are paid once or every year. Face recognition is unlimited on every plan.

**What it means for us:** a studio wanting watermark, favourites, analytics, team logins and download control pays ₹7,490 + ₹10,000 = about **₹17,500 a year** for Standard plus those five add-ons. Our planned ₹10k a year covers all of that, plus the studio side.
