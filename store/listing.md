# JabJob store listings

Copy these into Google Play Console and App Store Connect. Package / bundle id: `com.jabjob.app`.

## Basics

| Field | Value |
|---|---|
| App name | JabJob: No CV Jobs |
| Category | Business (Play) / Business, secondary Productivity (Apple) |
| Price | Free |
| Privacy policy | https://app.jabjobs.com/privacy |
| Terms | https://app.jabjobs.com/terms |
| Account deletion (Play asks for a URL) | https://app.jabjobs.com/account (in the app: Account → Delete account) |
| Support email | support@jabjobs.com |
| Website | https://jabjobs.com |
| Age rating | 18+ job seekers; no violence, gambling or mature content. Answer "No" to all content questions; user-generated video: "Yes, with moderation and reporting". |
| Countries | Egypt and United Arab Emirates first |

## Short description (Play, max 80 characters)

EN: No CV. Show your skill in a short video and get hired faster.
AR: من غير سي في. ورّي مهارتك في فيديو قصير واتعيّن أسرع.

## Apple subtitle (max 30 characters)

EN: No CV. Show your skill.
AR: من غير سي في. ورّي مهارتك.

## Full description

EN:

JabJob replaces the CV with a short video.

Looking for a job?
• Record a short video about your skills, with a teleprompter so you never forget what to say.
• Pick the roles you want: front desk, call centre, sales, retail, cashier, waiter, barista, events and more.
• Find open jobs near you and apply with one tap.
• Answer the employer's questions on video when you are shortlisted, and book your interview in the app.
• Delete any video at any time.

Hiring?
• Describe the job in a chat. JabJob writes the job card and the interview questions for you.
• Swipe through candidates' videos: right to shortlist, left to pass.
• Shortlisted candidates answer your questions on video, so you only meet the best.
• Share your job link on WhatsApp, TikTok or with a QR code.
• Everything is saved in your hiring pipeline.

AI helps with communication only: captions, transcripts and hints. It never judges faces or appearance, and a person always decides.

AR:

JabJob بيغيّر السي في بفيديو قصير.

بتدوّر على شغل؟
• صوّر فيديو قصير عن مهاراتك، ومعاك ملقّن عشان ما تنساش اللي عايز تقوله.
• اختار الوظايف اللي تناسبك: استقبال، كول سنتر، مبيعات، كاشير، ويتر، باريستا، إيفنتات وغيرها.
• لاقي وظايف قريبة منك وقدّم بضغطة.
• لما يختاروك، جاوب على أسئلة صاحب الشغل بالفيديو واحجز ميعاد المقابلة من التطبيق.
• تقدر تمسح أي فيديو في أي وقت.

بتعيّن؟
• اكتب الوظيفة في شات، وJabJob يكتبلك الإعلان وأسئلة المقابلة.
• قلّب في فيديوهات المرشحين: يمين للاختيار، شمال للرفض.
• المرشحين اللي اخترتهم بيجاوبوا على أسئلتك بالفيديو، فتقابل الأحسن بس.
• شارك لينك الوظيفة على واتساب أو تيك توك أو بكود QR.

الذكاء الاصطناعي بيساعد في التواصل بس: ترجمة وكتابة الكلام وملاحظات. عمره ما بيحكم على الشكل، والقرار دايمًا لإنسان.

## Keywords (Apple, 100 characters)

jobs,hiring,video resume,cv,recruitment,Egypt,Dubai,call center,hotel,sales,وظائف,شغل

## Data safety (Play) / App privacy (Apple)

| Data | Collected | Shared | Purpose | Optional |
|---|---|---|---|---|
| Phone number | Yes | With an employer only after a round 2 invite | Account, sign-in, messages | No |
| Name | Yes | With employers (candidates) | App functionality | No |
| Videos and voice | Yes | With employers (published Vesumes; answers to the employer who asked) | App functionality | Yes |
| Approximate location (area chosen by the user) | Yes | With employers | App functionality | Yes |
| Purchase history (employers) | Yes | No (Paymob processes the card) | App functionality | Yes |
| Messages (chat between employer and candidate) | Yes | Only with the other side of the conversation | App functionality | Yes |
| App interactions (screens opened, taps on key buttons) | Yes | No | Analytics | No |
| Crash logs | Yes | No (Sentry processes them) | Analytics / app stability | No |

Data is encrypted in transit (HTTPS). Users can request deletion (in the app and by email). No ads, no tracking across apps (Apple: "Data not used to track you").

## Review notes (both stores)

Paste this into App Store Connect → App Review Information → Notes, and Play Console → App content →
App access ("All or some functionality is restricted" → add instructions).

> JabJob is a hiring app for Egypt and the UAE that replaces the CV with a short video ("Vesume").
> Sign in: enter the phone number **+20 100 000 0909** and tap "Send code". This review number signs in
> without a code (real users get a one-time code on WhatsApp or SMS). The account is a candidate; tap
> "⇄ Employer" at the top to see the hiring side with the same account.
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
> Payments: the app sells nothing. Employer plans are bought on the website, and the app shows no prices,
> buttons or links to buy.

The review number must be in `JABJOB_OTP_TEST_PHONES` in the server's `.env` and must already have a
published Vesume and one open job, so the reviewer sees real content (see docs/RELEASE.md step 3).

## Screenshots

Ready-made sets (captioned, store sizes) are in the project files under `store-release/screenshots/`:
`apple-6.7in/` (1290x2796, App Store "6.7-inch / 6.9-inch display") and `google-play/` (1080x1920),
plus `play-feature-graphic-1024x500.png` and `play-icon-512.png`. They were taken from the automated test
run, which uses a synthetic camera; before the public release retake the camera and swipe-deck shots with
a real Vesume (`MOBILE=iphone node scripts/e2e.js` writes 1290x2796 shots, `MOBILE=1` Android shots).

## Payments

Employer plans are sold on JabJob's website checkout (Paymob) only. Both stores require their own
billing for digital purchases inside apps, so the installed app hides plan prices and checkout; employers
see their current plan and usage there and buy on app.jabjobs.com in a browser. Do not mention prices or
the website checkout in the store listings or in the app.
