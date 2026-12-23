# Releasing JabJob to the App Store and Google Play

The checklist from "code ready" to "live in both stores". Steps marked **(Adel)** need the account
owner; everything else is automated by `.github/workflows/release.yml` ("Store release").

## 1. Code and server

1. Merge the open release PRs into `main`. **(Adel)**
2. GitHub → Settings → General → Default branch → `main`. The "Run workflow" button only appears for
   workflows on the default branch. **(Adel)**
3. Server: `sudo deploy/update.sh main`, then in `.env` add the review number
   `JABJOB_OTP_TEST_PHONES=+201000000909,+201000000808` (candidate, employer) and re-run
   `sudo deploy/install.sh`. Sign in with the first number as a candidate and record a real Vesume, then with
   the second as an employer and publish one real-looking job, so the reviewer sees content. **(Adel)**
4. Sign-in must work for real people: regenerate the WaPilot token and set `JABJOB_WAPILOT_TOKEN`.
   **(Adel)**
5. `support@jabjobs.com` must receive mail (it is the support address in both stores). **(Adel)**

## 2. Apple (App Store Connect)

1. developer.apple.com → Certificates, IDs & Profiles → Identifiers → **+** → App ID `com.jabjob.app`,
   capability **Push Notifications**. **(Adel)**
2. App Store Connect → Apps → **+** → New App: iOS, name "JabJob: No CV Jobs", primary language English,
   bundle id `com.jabjob.app`, SKU `jabjob-ios`. **(Adel)**
3. Users and Access → Integrations → App Store Connect API → Team key, role **Admin** → download the
   `.p8` once. Add GitHub secrets `APPSTORE_KEY_ID`, `APPSTORE_ISSUER_ID`, `APPSTORE_KEY_P8` (whole file)
   and `APPLE_TEAM_ID` (developer.apple.com → Membership). **(Adel)**
4. Push: Keys → **+** → Apple Push Notifications service (APNs) → download the `.p8`; on the server set
   `JABJOB_APNS_KEY` (file contents), `JABJOB_APNS_KEY_ID`, `JABJOB_APNS_TEAM_ID`. **(Adel)**
5. Actions → Store release → Run workflow (platforms `ios`). The build appears in TestFlight in about
   15 minutes. Install it with TestFlight on an iPhone and run the smoke test below.
6. Fill the listing from `store/listing.md` (texts, keywords, privacy answers, review notes; in the age rating
   questionnaire answer Yes to user-generated content), add the screenshots from `store/screenshots/*/apple-6.9in/`, pick the build, Submit for Review.

## 3. Google Play

1. Check the developer account type in Play Console → Settings → Developer account. A **personal**
   account created after November 2023 must run a **closed test with at least 12 testers for 14 days**
   before production is unlocked. An organisation account (needs a D-U-N-S number) skips that. **(Adel)**
2. Play Console → Create app: "JabJob: No CV Jobs", app, free. **(Adel)**
3. Upload key: on the server run `scripts/make-android-upload-key.sh`, add the three secrets it prints
   (`ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`), keep a copy of the key
   in a password manager, delete it from the server. **(Adel)**
4. Firebase (push): console.firebase.google.com → project → add Android app `com.jabjob.app` → download
   `google-services.json` → GitHub secret `GOOGLE_SERVICES_JSON`. Project settings → Service accounts →
   generate a key → server `.env` `JABJOB_FCM_CREDENTIALS`. **(Adel)**
5. Actions → Store release → Run workflow (platforms `android`). Download the `.aab` from the run and
   upload it by hand once in Testing → Internal testing (Google requires the first upload by hand).
6. Google Cloud service account with a JSON key, invited in Play Console → Users and permissions with
   release rights → GitHub secret `PLAY_SERVICE_ACCOUNT_JSON`. From then on the workflow uploads itself
   (`play_track`: internal → closed/beta → production). **(Adel)**
7. App content: privacy policy URL, ads "No", app access (review notes), content rating questionnaire,
   target audience 18+, data safety (table in `store/listing.md`), account deletion URL. Store listing:
   texts, icon `store/icons/play-store-icon-512.png`, feature graphic `store/graphics/`, phone screenshots `store/screenshots/*/google-play-phone/`.

## 4. Smoke test on a real phone (TestFlight and internal testing build)

- The logo animation plays and the app opens app.jabjobs.com sign-in (no "server address" screen).
- Airplane mode on, open the app: the "No internet connection" screen shows; Try again works.
- Sign in with WhatsApp code; sign up as candidate; record a Vesume (camera and mic permission prompts
  appear with JabJob's text); the video plays back.
- Invite friends → Share opens the phone's share sheet; a WhatsApp link opens WhatsApp, not inside JabJob.
- Employer side: post a job, swipe (phone gives a light tap), message a shortlisted candidate.
- In a chat: ⋮ → Block, then Unblock; ⋮ → Report this person.
- Push: from another phone send a message; the notification arrives and opens the chat.
- Tap a job link in WhatsApp with the app closed, then again with the app open: both times the app opens on
  that job, not the browser. (Update the server first: phones read `/.well-known/` from it when the app is
  installed. A link typed in the browser's address bar stays in the browser; that is normal.)
- No prices or "buy" buttons anywhere in the app (Plan shows usage only).
- Account → Delete account works.

## Rejection risks we addressed

| Store rule | What JabJob does |
|---|---|
| Apple 4.2 minimum functionality (web wrapper) | Native camera and mic recording with a teleprompter, push, share sheet, haptics, offline screen; no server-address screen in store builds; outside links leave the app. |
| Apple 1.2 user-generated content | Terms with zero tolerance accepted at sign-in; Report on videos, jobs and chats; Block on chats; 24-hour review; auto-hide after 3 reports. |
| Apple 5.1.1(v) / Play account deletion | In-app Account → Delete account, plus the web page. |
| Apple 3.1.1 / Play payments | No digital goods sold or advertised in the app. |
| Apple privacy manifest | `web/ios/App/App/PrivacyInfo.xcprivacy`. |
| Apple 2.1 demo account | Review number that signs in without a code, with real content. |
| Play target API level | targetSdk 37. |
