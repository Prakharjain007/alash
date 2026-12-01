# How guest photo search works: a note for families

*For studios to share with the couple and their families before the wedding. It describes what Studio Slate actually does today. Fill in the bracketed parts.*

---

**[Studio name] uses Studio Slate to deliver your wedding photos.** Guests can find the photos they're in by taking a selfie. Here is exactly what happens.

**Before anything is scanned**
- Every guest sees a consent screen first. Nothing happens until they tick "I agree" themselves.
- Selfie search is optional. Guests can still open the gallery and browse by function without a selfie, if the studio has shared it with them.
- No app to install, no Instagram follow, no payment to see their own photos.

**The selfie**
- The guest takes one or two selfies on their phone and blinks or turns their head, so we know it's a real person.
- The selfies are compared **only with photos from your wedding**, never with any other event.
- **The selfies are deleted as soon as the search finishes. They are never saved.**

**The wedding photos**
- To make search possible, each face found in your wedding photos is turned into a "faceprint": a list of numbers, not a picture.
- Faceprints are used only within your wedding's gallery.
- **They're deleted automatically when the gallery expires** ([date], at most one year after it opens) or when the studio deletes the booking. Your original photos stay in the studio's own Google Drive.

**Guest details**
- We keep a guest's name, phone number and the list of photos they're in until the gallery expires. Then they're deleted.
- Any guest can tap **"Forget me"** at any time to delete their name, number and matches for your wedding straight away.

**Who to contact**
- Questions or a request to delete data: [studio name, phone, email].
- Studio Slate's privacy policy: [site]/privacy.

*This note follows India's Digital Personal Data Protection Act, 2023: consent first, use for one stated purpose only, and deletion when that purpose ends. It is not legal advice.*

---

**For the studio, before sharing this note:**
- Check the gallery expiry date in the gallery settings, and put it in the note.
- If you've turned off selfie search for this event, don't share this note: guests won't be asked for a selfie at all.
- Facts behind each line:
  - consent screen and "Forget me": `frontend/src/features/guest/guest-app.tsx`;
  - selfies kept only in memory: `backend/app/features/faces/service.py` `match_selfies`;
  - deletion when the gallery expires: `backend/app/features/maintenance.py` `expire_galleries` and `purge_gallery_faces`;
  - one-year gallery validity: `backend/app/features/gallery/service.py` `VALIDITY`.
