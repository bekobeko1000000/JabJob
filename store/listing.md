# JabJob store kit

Everything App Store Connect and Google Play Console ask for, in the order the consoles ask for it.
Bundle id / package name: `com.jabjob.app`. The build is **iPhone only** (no iPad screenshots needed) and
portrait only.

| Folder | What is in it |
|---|---|
| `metadata/apple/en-US`, `metadata/apple/ar-SA` | App Store texts, one file per field (fastlane `deliver` layout) |
| `metadata/google/en-US`, `metadata/google/ar` | Play texts (fastlane `supply` layout) |
| `screenshots/{en,ar}/apple-6.9in` | 1320 x 2868, App Store "iPhone 6.9-inch display" (required) |
| `screenshots/{en,ar}/apple-6.5in` | 1284 x 2778, "iPhone 6.5-inch display" (only if Connect asks for it) |
| `screenshots/{en,ar}/google-play-phone` | 1080 x 1920, Play "Phone screenshots" |
| `graphics/play-feature-graphic-{en,ar}-1024x500.png` | Play feature graphic |
| `icons/app-store-icon-1024.png` | App Store icon, 1024 x 1024, no transparency (the build already contains it) |
| `icons/play-store-icon-512.png` | Play "App icon", 512 x 512 |
| `icons/android-*` | Adaptive icon layers and the Android 13 themed (monochrome) icon, as in the build |
| `tools/` | Scripts that rebuild all of the above (see the end of this file) |

Six screenshots per language, in this order: 1 record a video with the teleprompter, 2 swipe jobs,
3 hire by swipe, 4 post a job by chat (EN) / write your script (AR), 5 video interview questions (EN) /
candidate home (AR), 6 book the interview (EN) / employer dashboard (AR). Upload all six; both stores
show the first three in search results.

## Texts

Every text is in `metadata/` and is checked against the store limits by `tools/metadata.py`.

| Field | Limit | English | Arabic |
|---|---|---|---|
| App name / Play title | 30 | JabJob: No CV Jobs | JabJob: شغل من غير سي في |
| Apple subtitle | 30 | Video resumes. Hire by swipe. | فيديو بدل السي في. عيّن بسحبة |
| Play short description | 80 | No CV. Show your skill in a one-minute video and get hired faster. | من غير سي في. ورّي مهارتك في فيديو دقيقة واتعيّن أسرع. |
| Apple promotional text | 170 | `metadata/apple/en-US/promotional_text.txt` | `metadata/apple/ar-SA/promotional_text.txt` |
| Apple keywords | 100 | `metadata/apple/en-US/keywords.txt` | `metadata/apple/ar-SA/keywords.txt` |
| Description | 4000 | `description.txt` / `full_description.txt` | same, Arabic folders |

App Store Connect: add Arabic under App Information → Localizations → **Arabic**. Play Console: Store
presence → Main store listing → Manage translations → add **Arabic (ar)** and paste the Arabic texts.

## URLs and contact

| Field | Value |
|---|---|
| Privacy policy URL (both stores) | https://app.jabjobs.com/privacy |
| Support URL (Apple) | https://app.jabjobs.com/support (English and Arabic, on this page since this PR) |
| Marketing URL (Apple, optional) / Website (Play) | https://jabjobs.com |
| Terms | https://app.jabjobs.com/terms |
| Account deletion URL (Play → Data safety) | https://app.jabjobs.com/account (in the app: Account → Delete account) |
| Contact email (Play, shown publicly) | support@jabjobs.com |
| Copyright (Apple) | 2026 Superior Business Solutions Middle East LLC |

## Category, price, countries

| Field | Value |
|---|---|
| Apple category | Primary **Business**, secondary **Productivity** |
| Play category | App, **Business**; tags: Jobs, Recruitment |
| Price | Free. No in-app purchases. |
| Countries | Egypt and United Arab Emirates first (add Saudi Arabia, Kuwait, Qatar, Bahrain, Oman, Jordan later) |
| Apple content rights | "Yes, it contains third-party content" → "I have the necessary rights" (users upload their own videos under the Terms) |
| Apple export compliance | Already answered in the build (`ITSAppUsesNonExemptEncryption = NO`, HTTPS only) |

## Age rating

**Apple** (App Information → Age Rating → Edit). Answer:

| Question | Answer |
|---|---|
| All content questions (violence, horror, mature themes, profanity, sexual content, nudity, alcohol/drugs, gambling, contests, medical) | None / No |
| Unrestricted web access | No (only jabjobs.com pages open inside the app; other links open the browser) |
| User-generated content | **Yes** |
| Social media (feed that spreads content to many users) | No (videos are shown only to employers hiring for matching roles) |
| Messaging and chat | **Yes** |
| Advertising | No |
| Parental controls / Age assurance | No |
| Made for Kids | No |

JabJob's Terms are for people aged 18 and over. If the page offers a higher age rating than the one it
calculates, choose **18+**.

**Google Play** (App content → Content rating → IARC questionnaire). Category: **All other app types**.
Violence, sexuality, language, controlled substances, gambling, crude humour: **No** to all.
"Do users interact or exchange content?" **Yes**. "Does the app share the user's current physical
location with other users?" **No** (candidates pick an area; no GPS). "Can users buy digital goods?" **No**.
Expected result: rated for teens/12+ with the "Users interact" notice.

**Play target audience** (App content → Target audience): **18 and over** only. "Could the app appeal to
children?" **No**.

## Other Play "App content" answers

| Section | Answer |
|---|---|
| Ads | No, the app has no ads |
| App access | Some functionality is restricted → add the review login below |
| Government app / Financial features / Health / News / COVID | No / None |
| Data safety | See the table below |
| Account deletion | Yes, in the app and at https://app.jabjobs.com/account |

## Privacy answers

Data is encrypted in transit (HTTPS). Users can delete their data (in the app, or by email). No ads,
no tracking across other companies' apps or websites ("Data not used to track you"). No data is sold.

**Apple App Privacy** (App Privacy → Get started → "Yes, we collect data"). Every type below is
**linked to the user** and **not used for tracking**.

| Apple data type | Purpose |
|---|---|
| Contact Info → Name | App functionality |
| Contact Info → Phone number | App functionality (sign-in, messages) |
| Location → Coarse location (the area the candidate picks) | App functionality |
| User Content → Photos or videos | App functionality |
| User Content → Audio data | App functionality (sound of the videos, captions) |
| User Content → Emails or text messages (in-app chat) | App functionality |
| User Content → Other user content (scripts, job posts, notes) | App functionality |
| Identifiers → User ID | App functionality |
| Usage Data → Product interaction | Analytics |
| Diagnostics → Crash data | App functionality, Analytics |

**Google Play Data safety.** Collected: Yes. Shared: **No** for every type (Play does not count service
providers that process data for JabJob, or data a user chooses to show other users, such as a published
video or a chat message, as sharing). Every type is **required**, except videos, audio and messages,
which are **optional**. Processed ephemerally: No.

| Play data type | Purposes |
|---|---|
| Personal info → Name | App functionality, Account management |
| Personal info → Phone number | App functionality, Account management |
| Personal info → User IDs | App functionality, Account management |
| Location → Approximate location (area picked by the candidate) | App functionality |
| Messages → Other in-app messages | App functionality |
| Photos and videos → Videos | App functionality |
| Audio → Voice or sound recordings | App functionality |
| App activity → App interactions | Analytics |
| App activity → Other user-generated content (scripts, job posts) | App functionality |
| App info and performance → Crash logs, Diagnostics | Analytics, App functionality |

Employer payments happen on the website (Paymob), not in the app, so no financial data is collected
by the app.

## Review login and notes (both stores)

Apple: App Review Information → Sign-in required: **Yes**. User name `+201000000909`, password
`no code needed`. Contact: Adel, phone and email of the account owner.
Play: App content → App access → "All or some functionality is restricted" → add instructions: name
"Review account", username `+201000000909`, password `no code needed`, and paste the notes below.

> JabJob is a hiring app for Egypt and the UAE that replaces the CV with a short video ("Vesume").
> Sign in: enter the phone number **+20 100 000 0909** and tap "Send code". This review number signs in
> without a code (real users get a one-time code on WhatsApp or SMS). This account is a candidate. For
> the hiring side, sign out, choose "I'm hiring" and sign in with **+20 100 000 0808** the same way.
>
> What to try: record a Vesume with the in-app camera and teleprompter (Profile → Record), swipe jobs
> (Jobs → Swipe), and on the employer side describe a job in the chat, swipe candidates (Talent), and open
> a conversation (Messages).
>
> Native features: in-app camera and microphone recording with a teleprompter, push notifications for new
> messages and interview invites, the system share sheet for job links, haptic feedback on swipes, an
> offline screen, and Arabic (right-to-left) and English.
>
> User-generated content: every video, job and chat has Report; chats have Block (⋮ menu). Users agree to
> the Terms (zero tolerance for objectionable content) before signing in. Reports are reviewed within 24
> hours; content is hidden automatically after 3 reports.
>
> Account deletion: Account → Delete account.
> Payments: the app sells nothing and shows no prices or links to buy.

Before submitting, both review numbers must be in `JABJOB_OTP_TEST_PHONES` on the server. The candidate
must have a published Vesume and the employer one open job, so the reviewer sees real content (docs/RELEASE.md, step 1.3).

## Payments

Employer plans are sold on JabJob's website (Paymob) only. Both stores require their own billing for
digital purchases inside apps, so the installed app hides prices and checkout. Do not mention prices or
the website checkout in the store listings or in the app.

## Rebuilding the assets

1. Start the local stack (`docker compose up -d`, then `cd web && npx vite --port 8080`).
2. `python3 store/tools/people.py sara /tmp/ss/sara.y4m` (and `omar`, `mariam`, `ahmed`, `nour`) draws the
   illustrated presenters used as the fake camera, so screenshots show a person and no real face.
3. `node store/tools/store-shots.js` seeds demo candidates and an employer and captures the raw English
   and Arabic screens at 1290 x 2796 into `/tmp/store-raw`. Set the local company and job currency to AED
   first (the default database uses USD).
4. `node store/tools/compose.js /tmp/store-raw store` frames them with the captions at every store size
   and draws the feature graphics. Captions live in `SLIDES` in that file.
5. `python3 store/tools/metadata.py` rewrites `metadata/` and checks the character limits.
