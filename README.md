# JabJob MVP — "No CV" hiring

Candidates record short skill videos ("Vesumes") instead of sending a CV. Employers
describe a job (spoken, typed or pasted) and check it as slides, share a link, swipe through candidates (right to shortlist,
left to reject), send follow-up video questions, invite the best to a round 2
interview and hire. Everything is stored in **Odoo 19 Community** (Recruitment).

```
 browser ──► web (React, nginx :8080) ──/api, /web──► odoo (:8069) ──► postgres
                     │                                    │
                     └──── presigned PUT/GET ───────► storage (S3, :8333)
```

| Part | Where | What it is |
|---|---|---|
| Odoo module | `addons/jabjob` | Models, JSON API, back office, tests |
| Web app | `web/` | React 19 + Vite + TypeScript, English and Arabic (RTL) |
| Object storage | `storage/` | SeaweedFS S3 for videos (any S3-compatible store works) |
| Odoo image | `odoo/` | `odoo:19.0` plus the `anthropic` Python SDK |

## Run it

```bash
cp .env.example .env          # optional: add an ANTHROPIC_API_KEY
docker compose up -d --build
```

- Web app: http://localhost:8080 (candidate and employer sign-in by phone).
- Odoo back office: http://localhost:8069 (first start creates database `jabjob`, user `admin` / `admin`).
- In local mode the one-time sign-in code is shown on screen (`JABJOB_OTP_DEBUG=1` in
  `docker-compose.yml`). Turn it off and plug in an SMS or WhatsApp gateway before going live.

The web app calls the API on its own address by default. When it is hosted elsewhere (Vercel), build
it with `VITE_API_URL=https://api.your-domain` (see "Deploy to production"; not needed when the
server hosts the app).

Front-end development without Docker for the web part:

```bash
cd web && npm install && npm run dev   # http://localhost:5173, proxies /api to ODOO_URL (default localhost:8069)
```

## Mobile app (Android and iOS)

`web/` is also a [Capacitor](https://capacitorjs.com) app (`web/android`, `web/ios`). The installed
app opens your JabJob server's web app inside its own WebView, so the app, the API and the videos
share one HTTPS address and recording works exactly as in a phone browser (teleprompter, retakes,
camera and microphone permissions asked by the app). On first start the app asks for the server
address once; build with `VITE_APP_SERVER_URL=https://your-server` to preset it. Candidates who
open a job link can still apply in the browser without installing anything.

- **Android APK**: every push builds one in GitHub Actions (workflow "Android app"); download
  `jabjob-android-debug` from the run's Artifacts and install it on the phone (allow installs from
  this source). Locally: `cd web && npm ci && npm run build && npx cap sync android && cd android && ./gradlew assembleDebug` (needs Node 24, JDK 21 and the Android SDK).
- **iOS**: `cd web && npm run build && npx cap sync ios && npx cap open ios`, then run from Xcode on a Mac.
- Push notifications are not switched on yet: they need a Firebase project (Android) and an Apple
  push key (iOS). Until then, WhatsApp and SMS carry the notifications.

### Try it on your phone

Phones only allow the camera on HTTPS. To test against the stack on your computer, give it a
temporary HTTPS address with a tunnel, for example
`cloudflared tunnel --url http://localhost:8080` (free, no account), then open the printed
`https://….trycloudflare.com` address in the phone's browser or enter it in the app.

### Store releases (Google Play and App Store)

Step-by-step go-live checklist: [docs/RELEASE.md](docs/RELEASE.md).

The **Store release** workflow (Actions tab → Store release → Run workflow) builds signed store versions
and sends them to Google Play's internal testing track and to TestFlight. Release to the public stays a
button in Play Console / App Store Connect. Listing texts, privacy answers and review notes are in
[store/listing.md](store/listing.md); privacy policy and terms are at `/privacy` and `/terms`, and
accounts can be deleted in the app (Account → Delete account), as both stores require.

One-time setup, as repository secrets (Settings → Secrets and variables → Actions):

| Secret | Where it comes from |
|---|---|
| `ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS` | Run `scripts/make-android-upload-key.sh` on any machine with Docker; it prints them. |
| `PLAY_SERVICE_ACCOUNT_JSON` | Google Cloud service account with a JSON key, invited in Play Console → Users and permissions with "Release to testing tracks". |
| `APPSTORE_KEY_ID`, `APPSTORE_ISSUER_ID`, `APPSTORE_KEY_P8` | App Store Connect → Users and Access → Integrations → App Store Connect API → Team key with the **Admin** role (needed to create the signing certificate). `APPSTORE_KEY_P8` is the whole .p8 file. |
| `APPLE_TEAM_ID` | developer.apple.com → Membership → Team ID. |
| `GOOGLE_SERVICES_JSON` | Push on Android: Firebase console → project → add Android app `com.jabjob.app` → download `google-services.json`, paste its contents. |

Before the first run: create the app in Play Console (package `com.jabjob.app`) and in App Store
Connect (bundle id `com.jabjob.app`, registered under Identifiers). Google only accepts API uploads
after the first AAB was uploaded by hand: download it from the first run's artifacts and upload it
in Play Console → Testing → Internal testing. Plans are sold on the website only; the installed app
hides prices and checkout, as both stores require their own billing for in-app digital purchases.

## Deploy to production (jabjobs.com)

Everything runs on one server:

```
phone / browser ──► app.jabjobs.com   web app (also opened by the Android and iOS app)
                    api.jabjobs.com   API and Odoo back office (/odoo)
                    jabjobs.com       landing page (web/site); job links there open the app
                         │
             one server: Caddy (automatic HTTPS) → web app, Odoo, Postgres, video storage (deploy/)
```

**1. Server** — Ubuntu 24.04, at least 2 vCPU and 4 GB RAM (8 GB is comfortable), 40 GB+ disk.
Only ports 22, 80 and 443 need to be open. It can share a server with other sites (see below).

**2. DNS records** at your domain registrar, all to the server's IP address:

| Name | Type | Value |
|---|---|---|
| `api` | A | server IP |
| `app` | A | server IP |
| `@` (jabjobs.com) | A | server IP |
| `www` | CNAME | `jabjobs.com` |

**3. Install** (on the server):

```bash
git clone -b claude/project-thread-u6z8bw-phase6 https://github.com/bekobeko1000000/JabJob.git && cd JabJob
sudo deploy/check-server.sh      # read-only: RAM, disk, what uses ports 80/443, Docker containers
sudo deploy/install.sh api.jabjobs.com https://app.jabjobs.com you@example.com
```

It installs Docker if needed, generates the secrets into `deploy/.env`, builds the web app, gets
HTTPS certificates for all four names, installs the Odoo module, replaces Odoo's default
`admin/admin` password (printed once) and sets up nightly backups to `/var/backups/jabjob`. Before
an SMS gateway is set up, put the testers' phone numbers in `JABJOB_OTP_TEST_PHONES` in
`deploy/.env` (their sign-in code then shows on screen) and run the script again. Later:
`sudo deploy/update.sh` deploys new code (backup, rebuild, module upgrade); after changing
`deploy/.env` or the domains, run `sudo deploy/install.sh` again (it keeps secrets and data).

**Landing page (jabjobs.com)**: plain HTML in `web/site`, English at `/` and Arabic at `/ar/`, no build
step. Preview it with `python3 -m http.server -d web/site`. It ships with the web app's image, so
`deploy/update.sh` publishes text changes. When plan prices change in Odoo, change them in both
`index.html` files too.

**Server already hosting another site?** JabJob runs in its own Docker project (`jabjob-prod`:
its own containers, network and volumes, nothing published except its web port), so it doesn't
touch other containers. If another web server already holds ports 80/443, `install.sh` notices,
leaves it alone, runs JabJob on `127.0.0.1:8480` only, and prints the nginx or Caddy block to add
to that web server (which then does HTTPS, e.g. with `certbot --nginx`). If that web server itself
runs in Docker, set `JABJOB_LOCAL_BIND=172.17.0.1` in `deploy/.env` and run `install.sh` again.

**Hosting the app elsewhere instead** (e.g. Vercel): set `JABJOB_SERVE_APP=0` in `deploy/.env`,
deploy `web/` there with `VITE_API_URL=https://api.jabjobs.com` (`web/vercel.json` is ready), and
the API keeps allowing calls from `JABJOB_APP_ORIGIN` (CORS).

**Security** (once, after the install):

1. On your own computer, make an SSH key and put it on the server:
   `ssh-keygen -t ed25519` then `ssh-copy-id root@<server-ip>` (Windows PowerShell:
   `type $env:USERPROFILE\.ssh\id_ed25519.pub | ssh root@<server-ip> "cat >> ~/.ssh/authorized_keys"`).
   Check that `ssh root@<server-ip>` now logs in without asking for the password.
2. `sudo deploy/harden.sh`: firewall (SSH, 80, 443 and anything else already serving), fail2ban,
   automatic security updates, and SSH keys only (only once a key is there, so no lock-out).

Also in place: HTTPS everywhere with HSTS and security headers, Odoo's database manager off,
Odoo in multi-worker mode, sign-in codes limited per phone and per address and only texted to
`JABJOB_SMS_COUNTRIES` (default Egypt and UAE), test numbers never texted.

**Backups** run nightly to `/var/backups/jabjob` (7 days). Set `BACKUP_S3_BUCKET`,
`BACKUP_S3_ENDPOINT`, `BACKUP_S3_ACCESS_KEY`, `BACKUP_S3_SECRET_KEY` in `deploy/.env` to also copy
them to Cloudflare R2, S3, B2 or Spaces (30 days). Restore the database:
`docker exec -i jabjob-prod-db-1 pg_restore -U odoo -d jabjob --clean < db-<date>.dump`.

**Monitoring**: `deploy/watchdog.sh` checks Odoo, the web app and the disk every 5 minutes and
restarts what stopped answering. For alerts on your phone, install the ntfy app, subscribe to a
long secret topic and set `JABJOB_ALERT_URL=https://ntfy.sh/<topic>`. Set `SENTRY_DSN` for error
reports from the server and the app (no phone numbers are sent). The "Uptime check" workflow
(`.github/workflows/uptime.yml`) checks the app, the API and the video CDN from outside every few
hours (a backup; see docs/LAUNCH-SETUP.md for the real alarm) and alerts through GitHub email and the `JABJOB_ALERT_URL` repository secret.

**4. Phone** — open https://app.jabjobs.com, or install the APK from the latest
"Android app" run in GitHub Actions (it opens app.jabjobs.com by default).

Tested on one machine with the real names mapped locally (`HOST_MAP="*.jabjobs.com 127.0.0.1"
INSECURE=1 BASE_URL=https://app.jabjobs.com MOBILE=1 node scripts/e2e.js`, `JABJOB_LOCAL_CERTS=1`).

## The flow

1. **Employer** signs up and creates a job by talking to the assistant ("I need 3
   receptionists in Dubai Marina, fluent English, 9–11k a month"). The assistant fills
   a job card (role, skills, languages, area, pay, shifts, Vesume prompt and follow-up
   questions). The employer checks it and publishes.
2. The job gets a **share kit**: link, QR code and a PNG poster for WhatsApp, TikTok or print.
3. **Candidate** opens the link, signs in with a phone code, picks role and skill tags,
   and records a **Vesume**: writes or pastes a script, which scrolls as a teleprompter
   while recording. Retakes are allowed; only the take they publish is visible.
4. AI adds **hints, not decisions**: transcript and captions, suggested skill tags the
   candidate can accept, a delivery and fluency hint, and private tips only the candidate sees.
5. Employer opens the **swipe deck** for the job, filters (language level, area and
   radius, availability, experience, pay), and swipes. Right = shortlist, left = polite
   "not selected" message. Undo is available.
6. From the shortlist the employer sends **follow-up questions**. The candidate answers
   in **video reply mode**: one question on screen at a time, retakes allowed, 72-hour deadline.
7. Employer compares answers side by side, rates them, adds **round 2 slots** and invites.
   The candidate books a slot (a calendar event in Odoo). Contact details appear only from round 2.
8. Employer marks **hired** or **not selected**. Odoo stages move with every step, so
   Recruitment users can work in bulk from the back office.

**One guided flow behind every job link**: the person confirms their phone as a candidate, the camera opens with
the job's video questions one by one (the job title stays on screen), then check and send. No video resume is
needed; a job without questions asks for one instead. The employer sees every answer with its question in Review
candidates, Compare answers and Talent.

**One phone number, one side**: a number is either a candidate or an employer, never both, and it is confirmed with
a code at sign-in. Every `/employer/...` endpoint refuses a candidate and every `/candidate/...` endpoint refuses
an employer. Someone who needs both uses two numbers.

**Screening link** (people found on other websites): every job has a second link, shown under the
share kit. The candidate answers the job's video questions and sends everything once. They stay out of the deck until the answers are in; then they are first in the
deck with the answers as stories on the card, and shortlisting them skips the "send questions" step.

**Invite from CVs** (job page, under the screening link): the employer uploads one or many CVs (PDF, Word,
scans or photos, 10 MB each). The server reads the name and email in each with poppler and tesseract, no AI provider
involved, and does not keep the file. The employer checks the list, confirms these people may be contacted, and sends.
Everyone gets one email with a personal screening link, and the list shows sent, opened, not finished and answered.
Needs `JABJOB_SMTP_*` (see `deploy/env.example`); without it nothing can be sent and the page says so. Limit: 200 a
day per company (`JABJOB_CV_INVITES_PER_DAY`). Code: `services/cv.py`, `models/cv_invite.py`.

## Odoo side

Module `jabjob` depends on `hr_recruitment`, `portal` and `calendar`.

- Catalogue: `jabjob.role` (the 15 Cairo launch role templates from the product concept v0.3, each with its own Vesume prompt and suggested video-reply questions; regenerate `data/jabjob_catalog.xml` with `python3 scripts/gen_catalog.py`),
  `jabjob.skill`, `jabjob.language`, `jabjob.area` (Cairo and Dubai areas with coordinates).
- People: `jabjob.candidate` (portal user, tags, languages, area, availability, pay,
  casting attributes). Employers are companies with portal users.
- `jabjob.video` (Vesume or reply; storage key, transcript, captions, hints).
- `jabjob.notification`: the WhatsApp and SMS outbox (see Messaging below).
- `hr.job` and `hr.applicant` extended; `jabjob.swipe`, `jabjob.slot`,
  `jabjob.notification` (outbox), `jabjob.otp`.
- Stages: Applied → Shortlisted → Questions sent → Answered → Round 2 → Hired.
- Back office: Recruitment → JabJob (jobs, applications, candidates, employers,
  video moderation, casting approvals, outbox, swipes) and bulk actions.
- Sign-in: phone + one-time code as an Odoo credential type; candidates and employers are
  portal users with no direct model access; every API call checks ownership.

### API

All routes are under `/api/jabjob`, JSON in and out, and need the header `X-JabJob: 1`
(CSRF guard). Main groups:

| Area | Routes |
|---|---|
| Auth | `auth/otp/request`, `auth/otp/verify`, `auth/logout`, `me`, `catalog` |
| Candidate | `candidate/profile`, `candidate/videos` (+ `complete`, `publish`, `delete`), `candidate/script/tidy`, `candidate/apply`, `candidate/applications` (+ `submit`, `book`), `candidate/notifications` |
| Employer | `employer/jobs`, `employer/jobs/chat`, `employer/jobs/<id>` (+ `write` one slide with the assistant, `publish`, `close`, `deck`, `swipe`, `undo`, `applicants`, `questions/send`, `slots`, `round2`, `bulk/reject`), `employer/applicants/<id>/rate`, `.../decide` |
| Public | `public/jobs/<token>`, `public/card/<slug>` |

## Settings

Environment variables (see `docker-compose.yml` and `.env.example`):

| Variable | Meaning |
|---|---|
| `ANTHROPIC_API_KEY` | Turns on the Claude assistant for the job slides and script tidy. Without it a rule-based assistant is used. |
| `JABJOB_CLAUDE_MODEL` | Default `claude-opus-5-5`. |
| `JABJOB_STT`, `JABJOB_STT_API_KEY` | Speech to text: `none`, `elevenlabs` or `openai`. Without it, captions come from the teleprompter script. |
| `JABJOB_STORAGE` | `s3` or `local` (Odoo attachments, for development). |
| `JABJOB_S3_ENDPOINT`, `JABJOB_S3_PUBLIC_URL`, `JABJOB_S3_BUCKET`, `JABJOB_S3_REGION`, `JABJOB_S3_ACCESS_KEY`, `JABJOB_S3_SECRET_KEY` | Object storage. Browsers upload and play directly with presigned URLs. `JABJOB_S3_PUBLIC_URL=same-origin` (the compose default) sends video traffic through the web app's own address, which `web/nginx.conf` proxies to the store. |
| `JABJOB_VIDEO_CRF`, `JABJOB_VIDEO_THREADS` | Video compression quality, default `26` (23 = sharper, 28 = smaller), and CPU threads it may use (default 2). |
| `JABJOB_OTP_DEBUG` | `1` shows sign-in codes on screen. Never in production. |
| `JABJOB_OTP_TEST_PHONES` | Comma-separated phone numbers whose sign-in code is shown on screen (testers before SMS is set up). |
| `JABJOB_WHATSAPP_GATEWAY`, `JABJOB_SMS_GATEWAY` | `log` (default dev stub), `twilio`, `meta` (WhatsApp Cloud API, WhatsApp only), `wapilot` (WhatsApp only) or `webhook`. |
| `JABJOB_SMS_FALLBACK` | `1` sends by SMS when a WhatsApp message fails. |
| `JABJOB_TWILIO_ACCOUNT_SID`, `JABJOB_TWILIO_AUTH_TOKEN`, `JABJOB_TWILIO_SMS_FROM`, `JABJOB_TWILIO_WHATSAPP_FROM` | Twilio settings. |
| `JABJOB_META_TOKEN`, `JABJOB_META_PHONE_ID`, `JABJOB_META_API_VERSION` | WhatsApp Cloud API settings. |
| `JABJOB_WHATSAPP_GATEWAY=wapilot`, `JABJOB_WAPILOT_TOKEN`, `JABJOB_WAPILOT_INSTANCE`, `JABJOB_WAPILOT_MODE`, `JABJOB_WAPILOT_OTP_TEMPLATE`, `JABJOB_WAPILOT_OTP_LANG` | WhatsApp through WaPilot API v2. Mode `qr` (linked phone, default) sends any text; `official` sends sign-in codes with an approved authentication template. |
| `JABJOB_OTP_CHANNEL` | `whatsapp` sends sign-in codes by WhatsApp (e.g. with WaPilot); default `sms`. |
| `JABJOB_WEBHOOK_URL`, `JABJOB_WEBHOOK_TOKEN` | Your own adapter for a local SMS provider: receives `{"channel","to","body","kind","id"}` as JSON. |

### Messaging

Every WhatsApp or SMS message (sign-in codes, shortlist, questions, round 2, decision) is stored in
Recruitment → JabJob → WhatsApp / SMS outbox and sent through the gateway set for its channel.
Failed messages are retried every 10 minutes, up to 3 attempts, and can be re-sent from the outbox.
Sign-in codes are sent but never stored: the outbox keeps a masked copy and never retries them.
With the `log` stub nothing leaves the server; messages appear in the Odoo log.
Before launch with the `meta` gateway, get a WhatsApp message template approved for each message
kind: WhatsApp only allows free text within 24 hours of the person writing to you.

**Sign-in codes for launch** (docs/LAUNCH-SETUP.md has the sign-up steps): codes go by WhatsApp from
an official Meta sender (`JABJOB_OTP_WHATSAPP_GATEWAY=meta`, an approved AUTHENTICATION template with
a copy-code button in `JABJOB_META_OTP_TEMPLATE`), while other messages can stay on their gateway.
With an SMS gateway set (`smsmisr` for Egypt, or `twilio`), `JABJOB_SMS_FALLBACK=1` sends by SMS when
WhatsApp refuses, and the code screen offers "Send by SMS instead" after 30 seconds, for messages that
were accepted but never arrived.

### Plans and payments

Employers see their plan, usage and the plans to buy under **Plan** in the app. Plans (Free, Starter,
Basic, Growth, Business, Enterprise, in EGP ex-VAT) are editable in Recruitment → Configuration →
JabJob → Plans. Paying goes through Paymob's hosted checkout (cards and wallets); Paymob calls
`/api/jabjob/paymob/callback`, which is checked with the HMAC secret before the plan is switched on.
Repeated callbacks are ignored, a wrong amount is refused, and a refund ends the plan.
Limits (open jobs and candidates shortlisted from search per 30 days; applicants who applied
themselves are free) apply only with `JABJOB_BILLING=1`. Staff can give a plan by hand in
Recruitment → JabJob → Employer plans. Payments are listed in Recruitment → JabJob → Payments.

| Variable | Meaning |
|---|---|
| `JABJOB_PAYMOB_SECRET_KEY`, `JABJOB_PAYMOB_PUBLIC_KEY`, `JABJOB_PAYMOB_HMAC_SECRET` | From Paymob → Developers → API keys. |
| `JABJOB_PAYMOB_INTEGRATION_IDS` | Payment integration ids to offer (card, wallet), comma separated. |
| `JABJOB_PAYMOB_BASE_URL` | Default `https://accept.paymob.com` (UAE: `https://uae.paymob.com`). |
| `JABJOB_VAT_PERCENT` | VAT added at checkout, default 0. |
| `JABJOB_BILLING` | `1` applies plan limits. |
| `JABJOB_SALES_WHATSAPP` | Number for the "Talk to us" button. |

### Analytics

Kept inside Odoo, with no outside trackers. **JabJob → Analytics → Numbers per day** shows the
funnel per day (sign-ups, Vesumes, jobs, job-link views, applications, shortlists, questions,
answers, round 2, hires, payments and revenue) as a graph, pivot or list, updated hourly; "Recount
last 90 days" fills in the past. **App events** counts what leaves no other record (app opened,
job link opened and from where: `?src=whatsapp`, `?src=qr` are added to shared links, sign-in
started, recording started, job chat started) by platform and language. No IP address or device id
is stored, and events older than 400 days are deleted.

### Moderation

Anyone can report a Vesume (from the employer's deck or a public skill card) or a job (from its
link page). Reports land in **JabJob → Moderation queue**: *Hide content* hides the video (the
candidate gets a WhatsApp message and cannot republish it) or closes the job; *Dismiss* closes the
reports; *Hide and block account* also switches the account off. Three reports from different
people hide an item straight away until someone reviews it. One report per person per item, and
at most 20 reports a day from one address.

### Push notifications

The installed app asks for notification permission at launch and gives its push token to the
account that signs in on it (`jabjob.push.device`, menu **JabJob → Push phones**). Every WhatsApp
message to a person (shortlisted, questions, round 2, hired, payment) also arrives as a push on
their phones; a tap opens the matching screen. Sign-in codes never go by push. Both senders are
optional:

| Setting | Value |
|---|---|
| `JABJOB_FCM_CREDENTIALS` | Android. Firebase console → Project settings → Service accounts → Generate new private key; paste the downloaded JSON on one line (for example `jq -c . key.json`). |
| `JABJOB_APNS_KEY`, `JABJOB_APNS_KEY_ID`, `JABJOB_APNS_TEAM_ID` | iPhone. developer.apple.com → Keys → new key with Apple Push Notifications service; the .p8 contents (one line, `\n` for line breaks), its Key ID and the Team ID. |
| `JABJOB_APNS_SANDBOX=1` | Only for builds run from Xcode; TestFlight and App Store builds use production. |

### Videos

After each upload, a background job (Odoo cron "JabJob: compress new videos and make thumbnails", started
at once and also every 5 minutes) turns the recording into an H.264/AAC MP4 of at most 720p with the
index at the front, so it plays on every phone (iPhone included) and starts without downloading the whole
file. It also makes a JPEG thumbnail that the app shows before the video plays. Recordings shrink 3 to 8
times. If compression fails, the original is kept and still plays (Recruitment → JabJob → Videos shows
the state). The Odoo image includes ffmpeg.

#### Videos on Cloudflare R2

By default videos live on the server (SeaweedFS). For launch they move to Cloudflare R2: no storage
on the shared server, no egress fees, served from Cloudflare's edge. The app uploads straight to R2
(presigned PUT) and plays through the Worker in `cdn/media-worker.js`, which only serves links that
Odoo signed in the last two hours (`JABJOB_MEDIA_KEY`), with Range requests for seeking. Videos stay
private. `sudo deploy/move-videos-to-r2.sh` creates the bucket, its CORS rule and the Worker, copies
every video, switches the app, and copies again; `check` shows counts, `back` undoes it. With the
Worker on a custom domain (DNS on Cloudflare, see `cdn/wrangler.toml`) it also caches at the edge.
Nightly backups then mirror the bucket to `jabjob-backups` (deleted videos kept 30 days).

## AI scope

AI is used only for communication: transcripts, captions, skill-tag suggestions,
spoken-language and delivery hints, job-card drafting and script tidy. It never
judges faces, emotions, personality or appearance, and it never rejects anyone.
Gender, age and appearance filters exist only for jobs flagged as casting or
modelling, and only after a JabJob staff member approves the job.

## Tests

```bash
scripts/runtests.sh                      # Odoo unit, flow, HTTP and video tests (26)
python3 scripts/smoke.py 1234567         # S3 upload/playback smoke test against a running stack
NODE_PATH=$(npm root -g) node scripts/e2e.js   # full browser flow with Playwright and a fake camera
MOBILE=1 NODE_PATH=$(npm root -g) node scripts/e2e.js   # the same flow on a phone screen (Pixel 7)
NODE_PATH=$(npm root -g) node scripts/e2e-screening.js   # the screening link, on a phone screen
NODE_PATH=$(npm root -g) node scripts/e2e-signed-in.js   # staying signed in, the sign-in code screen, the open-in-app banner (local stack only)
```

`e2e.js` writes screenshots to `/tmp/shots`. `BASE_URL` changes the web address.

### Building behind a TLS-intercepting proxy

If `pip` or `npm` fail with certificate errors during `docker build`, pass your CA as a
BuildKit secret: `docker build --secret id=ca,src=/path/to/ca.crt ...`. Both Dockerfiles use it when present.

## Not done yet

- WhatsApp and SMS gateways are written and unit-tested with mocked providers, but not yet tried with a live Twilio or Meta account. WhatsApp templates are not set up.
- Live speech to text and the Claude assistant were not tested against the real APIs (no keys in the build environment); offline fallbacks are tested.
- Live Paymob payment not yet tried (tested with Paymob's documented callback and HMAC); connector to employers' own Odoo; push notifications in the app.
- Dubai role templates (Cairo's 15 are in; Dubai follows the Cairo pilot). The area list needs business review.
