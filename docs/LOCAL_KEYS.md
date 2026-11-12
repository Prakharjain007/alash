# Getting the service keys (local testing)

Goal: run everything on this machine (`http://localhost:3000`) with real third-party services, one at a time.
Every service below is optional locally. Until its keys are in `backend/.env`, the app uses the console/local
stand-in and messages show up at http://localhost:3000/api/v1/dev/outbox.

Put values only in `backend/.env` (never in git, never in chat). Restart the API after each change.

## Order

| # | Service | Effort | Cost | Unblocks |
|---|---|---|---|---|
| 1 | Google Cloud (sign-in, Drive, Picker) | 30 min | Free | Google sign-in, Drive upload/export/import, guest Google sign-in |
| 2 | Resend (email) | 10 min | Free tier | Real emails (to your own address until a domain is verified) |
| 3 | Razorpay (test mode) | 20 min, KYC not needed for test | Free | Checkout, plan purchase, AI packs |
| 4 | WhatsApp Business Cloud (test number) | 30 min | Free test number | Guest photo delivery, reminders |
| 5 | Cloudflare R2 | 15 min | Free tier (10 GB) | Real web-copy storage instead of local disk |
| 6 | MSG91 (SMS OTP) | Days (DLT registration) | Paid per SMS | Phone OTP. Leave on console until DLT is done |

## 0. Two local secrets first

```bash
cd backend
uv run python -c "import secrets;print(secrets.token_urlsafe(48))"          # SECRET_KEY
uv run python -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())"  # ENCRYPTION_KEY
```

## 1. Google Cloud

1. https://console.cloud.google.com → create a project (any name).
2. **APIs & Services → Library**: enable **Google Drive API** and **Google Picker API**.
3. **OAuth consent screen** (Google Auth Platform): User type **External**, status **Testing**.
   Add scopes `openid`, `email`, `profile`, `.../auth/drive.file`. Under **Test users**, add every Google account
   you'll sign in with (only these can sign in while in Testing).
4. **Credentials → Create credentials → OAuth client ID → Web application**.
   - Authorised JavaScript origins: `http://localhost:3000`
   - Authorised redirect URIs (all three):
     - `http://localhost:3000/api/v1/auth/google/callback`
     - `http://localhost:3000/api/v1/guest/google/callback`
     - `http://localhost:3000/api/v1/media/drive/callback`
5. **Credentials → Create credentials → API key**. Restrict it to the Google Picker API and the HTTP referrer
   `http://localhost:3000/*`.

```env
GOOGLE_CLIENT_ID=...apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=...
GOOGLE_API_KEY=...
ENCRYPTION_KEY=...
```

Test: sign in with Google, connect Drive in onboarding, upload a photo, check it appears in Drive.
This also answers the open question of whether a Picker folder choice grants `drive.file` access.

## 2. Resend (email)

1. https://resend.com → sign up → **API Keys → Create** (sending access).
2. Without a verified domain you can send only from `onboarding@resend.dev` and only to your own sign-up address.
   Later, add your domain under **Domains** and set its DNS records.

```env
EMAIL_PROVIDER=resend
RESEND_API_KEY=re_...
EMAIL_FROM=Studio Slate <onboarding@resend.dev>
```

## 3. Razorpay (test mode)

1. https://dashboard.razorpay.com → sign up → switch to **Test Mode** (toggle at the top).
2. **Account & Settings → API Keys → Generate test key**. Copy Key ID and Secret.
3. **Subscriptions → Plans → Create plan** for each paid plan in `backend/seed/dev_catalogue.json`
   (`studio`, `studio_ai`, yearly). Paste each Razorpay plan id into the admin console (`/admin`, Plans).
   A plan without a Razorpay plan id isn't on sale.
4. Webhooks can't reach `localhost`. For local tests, run a free Cloudflare quick tunnel:
   `cloudflared tunnel --url http://localhost:3000` and add a webhook in Razorpay
   (**Webhooks → Add**) pointing to `https://<tunnel>.trycloudflare.com/api/v1/webhooks/razorpay`,
   events `payment.captured`, `subscription.*`, `refund.*`, with a secret you choose.
   Checkout itself works without the webhook; the webhook confirms renewals and refunds.
5. Pay with Razorpay's published test cards or test UPI ID `success@razorpay`.

```env
RAZORPAY_KEY_ID=rzp_test_...
RAZORPAY_KEY_SECRET=...
RAZORPAY_WEBHOOK_SECRET=...
```

## 4. WhatsApp Business Cloud API (test number)

1. https://developers.facebook.com → **My Apps → Create app** → type **Business** → add the **WhatsApp** product.
2. **WhatsApp → API Setup** gives a free test phone number, its **Phone number ID**, and a **temporary access
   token** (expires in 24 h). Add up to 5 recipient numbers (your own phone) and verify them by code.
3. For a token that doesn't expire: **Business Settings → System users → Add** → generate token with
   `whatsapp_business_messaging` permission.
4. Messages the studio starts (reminders, delivery) need approved **message templates** (WhatsApp Manager →
   Message templates). Replies within 24 h of a guest message don't.

```env
WHATSAPP_PROVIDER=meta
WHATSAPP_TOKEN=...
WHATSAPP_PHONE_NUMBER_ID=...
```

## 5. Cloudflare R2 (optional locally)

Local disk works fine for local testing. Switch when you want to test real storage.

1. https://dash.cloudflare.com → **R2** → enable (needs a card; 10 GB free) → **Create bucket** (e.g. `studio-dev`).
2. Bucket **Settings → CORS policy** (browser uploads go straight to R2):
   ```json
   [{ "AllowedOrigins": ["http://localhost:3000"], "AllowedMethods": ["PUT", "GET", "HEAD"],
      "AllowedHeaders": ["*"], "ExposeHeaders": ["ETag"], "MaxAgeSeconds": 3600 }]
   ```
3. **R2 → Manage API tokens → Create** with Object Read & Write on that bucket only. Account ID is on the R2 overview.

```env
STORAGE_PROVIDER=r2
R2_ACCOUNT_ID=...
R2_ACCESS_KEY_ID=...
R2_SECRET_ACCESS_KEY=...
R2_BUCKET=studio-dev
```

## 6. MSG91 (SMS OTP)

Indian SMS needs **DLT registration** (on a telecom portal such as Jio/Vodafone-Idea, with a registered
business entity, a sender ID and an approved OTP template). That takes days, so leave `SMS_PROVIDER=console`
locally; OTPs appear in the dev outbox.

When ready: https://msg91.com → sign up → **API → Auth key**; create an OTP template linked to your DLT template ID.

```env
SMS_PROVIDER=msg91
MSG91_AUTH_KEY=...
MSG91_OTP_TEMPLATE_ID=...
```

## Placeholder prices and name

- `uv run python scripts/seed_catalogue.py` (in `backend/`) fills plan and AI-pack prices from
  `backend/seed/dev_catalogue.json`. Development only; the script refuses other environments.
- The product name is set by `NEXT_PUBLIC_PRODUCT_NAME` (frontend, default "Studio Slate") and `APP_NAME`
  (API title). Not final; no trademark check done.
