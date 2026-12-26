# Launch setup: what Adel signs up for and runs

Technical launch blockers. The code is in the repository; these are the accounts, keys and
server commands. Run server commands one block at a time, in the JabJob folder on the server.

Find the folder once (it prints the one that holds the live settings):

```
ls -d ~/jabjob/deploy/.env ~/JabJob/deploy/.env 2>/dev/null
```

Then go there (use whichever path was printed, without `/deploy/.env`):

```
cd ~/jabjob
```

First, get the new code onto the server (PDPL, sharing and these launch changes together):

```
sudo deploy/update.sh main
```

Check that jabjobs.com forwards shared links to the app (expect `301` or `308` and a
`location: https://app.jabjobs.com/j/test` line):

```
curl -sI https://jabjobs.com/j/test | head -3
```

A `200` instead means jabjobs.com still shows the registrar's parking page: point its `@` and `www`
DNS records at the server. Shared links use app.jabjobs.com until you set
`JABJOB_SHARE_ORIGIN=https://jabjobs.com` in `deploy/.env`.

---

## 1. Videos to Cloudflare R2 (with backups)

Cost: free up to 10 GB stored and 10 million video reads a month; then about $0.015 per GB a month.
No download (egress) fees. The media Worker is free up to 100,000 requests a day; the $5/month
Workers plan lifts that when traffic grows.

**Sign up (about 15 minutes, in the browser):**

1. Create a free account at https://dash.cloudflare.com/sign-up.
2. Left menu **R2 Object Storage** → **Purchase R2 / Get started** (asks for a card; the free tier is
   not charged). On the R2 page, copy the **Account ID** on the right.
3. Left menu **Workers & Pages** → open it once and pick a `workers.dev` name when asked
   (e.g. `jabjob`).
4. Top right person icon → **My Profile** → **API Tokens** → **Create Token** → template
   **Edit Cloudflare Workers** → *Account Resources*: your account, *Zone Resources*: All zones →
   **Continue** → **Create Token**. Copy the token.
5. **R2 Object Storage** → **Manage API tokens** (or *API* → *Manage API tokens*) →
   **Create Account API token** → Permissions **Object Read & Write**, Specify bucket(s):
   **Apply to all buckets** → **Create**. Copy the **Access Key ID** and **Secret Access Key**
   (the secret is shown once).

**On the server (one block at a time, paste your values in place of the CAPITALS):**

```
echo 'CLOUDFLARE_ACCOUNT_ID=PASTE_ACCOUNT_ID' | sudo tee -a deploy/.env
```

```
echo 'CLOUDFLARE_API_TOKEN=PASTE_API_TOKEN' | sudo tee -a deploy/.env
```

```
echo 'R2_ACCESS_KEY_ID=PASTE_ACCESS_KEY_ID' | sudo tee -a deploy/.env
```

```
echo 'R2_SECRET_ACCESS_KEY=PASTE_SECRET_ACCESS_KEY' | sudo tee -a deploy/.env
```

```
sudo deploy/move-videos-to-r2.sh
```

It creates the `jabjob-videos` bucket and the `jabjob-backups` bucket, publishes the media Worker,
copies every video, switches the app, and copies again. The app keeps working throughout. Then open
the app and play a few Vesumes, record a new one, and run:

```
sudo deploy/move-videos-to-r2.sh check
```

Both counts should match. Test the nightly backup now (takes a few minutes):

```
sudo deploy/backup.sh
```

The videos stay on the server too until we remove the old store later. To undo:
`sudo deploy/move-videos-to-r2.sh back`.

## 2. Uptime monitoring

The server already restarts stuck parts itself every 5 minutes. This adds a check from outside.

1. If you have not yet: install the **ntfy** app on your phone, tap **+**, subscribe to a long
   secret topic such as `jabjob-alerts-7f3k29qx`. Your alert address is
   `https://ntfy.sh/jabjob-alerts-7f3k29qx`.
2. Server alerts (skip if `JABJOB_ALERT_URL` is already in deploy/.env):

```
echo 'JABJOB_ALERT_URL=https://ntfy.sh/YOUR_TOPIC' | sudo tee -a deploy/.env
```

3. Outside check: GitHub → the JabJob repository → **Settings** → **Secrets and variables** →
   **Actions** → **New repository secret**: name `JABJOB_ALERT_URL`, value the same address.
   Then the **Variables** tab → **New repository variable**: name `JABJOB_MEDIA_URL`, value the
   Worker address that step 1 printed (`https://jabjob-media.<name>.workers.dev`).
   This is only a backup: GitHub runs the "Uptime check" workflow hours apart, not every 10 minutes
   (on 25 December 2026 an outage was seen once and alerted nobody's phone).
4. **Needed for a real alarm:** a https://uptimerobot.com account with monitors for
   `https://app.jabjobs.com` and `https://app.jabjobs.com/web/health`, and its phone app with
   notifications on. It checks every few minutes from outside, so it also notices when the whole
   server is off (the server's own alerts can't).

## 3. Sign-in codes from an official WhatsApp sender, with SMS fallback

Today codes go from a personal number linked to WaPilot. WhatsApp can ban such numbers when
volume grows, which would stop every sign-in. The fix: an official WhatsApp Business sender from
Meta for codes, and SMS as the backup.

**WhatsApp (Meta, 1 to 7 days, mostly waiting for verification):**

1. A phone number that is **not** on WhatsApp today (a new SIM or a landline that can get a call
   or SMS once). It becomes "JabJob" on WhatsApp.
2. https://business.facebook.com → create or pick the business (Superior Business Solutions
   Middle East or the JabJob company) → **Security Centre** → **Start verification** (commercial
   register + a utility bill or bank letter). Unverified businesses can only message 250 people a day.
3. https://developers.facebook.com → **My Apps** → **Create app** → type **Business** → add the
   **WhatsApp** product → **API Setup** → **Add phone number** (display name `JabJob`, category
   *Professional services*). Note the **Phone number ID**.
4. **WhatsApp Manager** → **Message templates** → **Create template** → category
   **Authentication** → name `jabjob_code` → **Copy code** button → language **English (US)** →
   submit. Authentication templates are usually approved within minutes.
5. **WhatsApp Manager** → **Payment settings**: add a card (Meta charges per code sent; see
   https://developers.facebook.com/docs/whatsapp/pricing for the Egypt rate).
6. **Business settings** → **Users** → **System users** → **Add** (Admin) → **Assign assets**: the
   app and the WhatsApp account (full control) → **Generate new token** → the app, never expires,
   permissions `whatsapp_business_messaging` and `whatsapp_business_management`. Copy the token.

**SMS (SMS Misr, Egypt, a few working days for the sender name):**

1. Sign up at https://smsmisr.com and buy a starter bundle.
2. Request the sender name `JabJob` (they ask for the commercial register and an authorisation
   letter) and an **OTP template**. Their dashboard then shows the API username, password, the
   sender token and the OTP template token.

UAE numbers: SMS Misr covers Egypt. If UAE sign-ups matter at launch, Twilio (already supported)
covers both; say so and we switch the SMS gateway.

**On the server once both are ready (one block at a time):**

```
echo 'JABJOB_OTP_CHANNEL=whatsapp' | sudo tee -a deploy/.env
```

```
echo 'JABJOB_OTP_WHATSAPP_GATEWAY=meta' | sudo tee -a deploy/.env
```

```
echo 'JABJOB_META_TOKEN=PASTE_SYSTEM_USER_TOKEN' | sudo tee -a deploy/.env
```

```
echo 'JABJOB_META_PHONE_ID=PASTE_PHONE_NUMBER_ID' | sudo tee -a deploy/.env
```

```
echo 'JABJOB_META_OTP_TEMPLATE=jabjob_code' | sudo tee -a deploy/.env
```

```
echo 'JABJOB_SMS_GATEWAY=smsmisr' | sudo tee -a deploy/.env
```

```
echo 'JABJOB_SMS_FALLBACK=1' | sudo tee -a deploy/.env
```

```
echo 'JABJOB_SMSMISR_USERNAME=PASTE' | sudo tee -a deploy/.env
```

```
echo 'JABJOB_SMSMISR_PASSWORD=PASTE' | sudo tee -a deploy/.env
```

```
echo 'JABJOB_SMSMISR_SENDER=PASTE_SENDER_TOKEN' | sudo tee -a deploy/.env
```

```
echo 'JABJOB_SMSMISR_OTP_TEMPLATE=PASTE_TEMPLATE_TOKEN' | sudo tee -a deploy/.env
```

```
sudo deploy/update.sh main
```

Then sign in on a phone that is **not** a test number: the code should arrive from "JabJob" on
WhatsApp with a Copy code button. Wait 30 seconds and tap **Send by SMS instead** to test SMS.
Odoo → Recruitment → JabJob → WhatsApp / SMS outbox shows each message and any error.

Other messages (shortlisted, questions, round 2...) stay on WaPilot for now. Moving them to the
official sender needs one approved *Utility* template per message kind; that is a follow-up.

## 4. jabjobs.com on Cloudflare: media.jabjobs.com and support@jabjobs.com

Shared links, QR codes and the end card of shared videos now use `jabjobs.com/...` (it forwards
to the app). Two things need the domain's DNS on Cloudflare (free; the domain stays registered at
GoDaddy, only the DNS moves): videos from `media.jabjobs.com` with edge caching, and a working
`support@jabjobs.com` inbox (the store listings and the privacy policy show it).

1. Cloudflare → **Add a domain** → `jabjobs.com` → **Free** plan. It imports the GoDaddy records.
   Check these four are there, each with the cloud **grey (DNS only)**; fix or add if not:

   | Type | Name | Content |
   |---|---|---|
   | A | `@` (jabjobs.com) | `165.232.144.52` |
   | A | `app` | `165.232.144.52` |
   | A | `api` | `165.232.144.52` |
   | CNAME | `www` | `jabjobs.com` |

   Keep any other imported records (e.g. TXT verification records). Do not add `media`: step 4
   creates it.
2. Cloudflare shows two nameservers. GoDaddy → **My Products** → jabjobs.com → **DNS** →
   **Nameservers** → **Change** → *I'll use my own nameservers* → paste both → **Save**.
3. Wait until Cloudflare marks jabjobs.com **Active** (usually under an hour, at most a day).
   The app keeps working during the change.
4. On the server:

```
sudo deploy/move-videos-to-r2.sh domain media.jabjobs.com
```

   Then set the GitHub variable `JABJOB_MEDIA_URL` to `https://media.jabjobs.com`.
5. Inbox: Cloudflare → jabjobs.com → **Email** → **Email Routing** → **Get started** → add
   `support@jabjobs.com` → forward to your own email → confirm the email it sends you.
   Cloudflare adds its MX and TXT records itself.
6. Optional, to send email (sign-in by email) from `no-reply@jabjobs.com`: a Brevo or Zoho Mail
   account; add the SPF/DKIM records they give you in Cloudflare DNS and the `JABJOB_SMTP_*` lines
   from `deploy/env.example` to `deploy/.env`, then `sudo deploy/update.sh main`.

If you would rather keep the DNS at GoDaddy, everything still works: videos play from the
`workers.dev` address (no edge cache) and support@ needs a mailbox from GoDaddy or Google instead.

## 5. Employer verification back on

Turn it on before the first real employer signs up (before pilot outreach starts). From then on
an unverified company must send its commercial register number from the Company tab before its
first job can go live; the job then waits as "pending" until someone opens the company in Odoo
(Recruitment → JabJob → Employers) and presses **Verify company**, and it goes live at once.
Check that list every morning. Jobs that are already live stay live.

```
sudo sed -i '/^JABJOB_VERIFY_EMPLOYERS=/d' deploy/.env
```

```
sudo deploy/update.sh main
```
