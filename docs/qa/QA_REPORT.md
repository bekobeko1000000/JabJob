# JabJob QA report

2 January 2027. Branch `qa/full-regression`, tested at commit `2f039e2` and documented after it; compared with `main` at `464cc8d`.

## 1. Summary

**Recommendation: GO WITH CONDITIONS** for this branch. The version on `main` should not stay live as it is: it has 13 High defects, all fixed here.

40 defects were found or carried in: 0 Critical, 13 High, 16 Medium, 11 Low. All are fixed. 10 smaller points are open; none is High. The suite passes on a fresh clone with an empty database: 263 of 263 tests. No worker phone or email appeared in any answer before round 2.

Conditions before or right after release:

1. Merge this branch and run `sudo deploy/update.sh main`. It upgrades the database (module 19.0.1.32.0). Then run `sudo deploy/install.sh` once, because it writes the web server settings that are part of QA-03. If videos are already on Cloudflare R2, run `sudo deploy/move-videos-to-r2.sh` too, to update the video worker. Do it soon: the repository is public, so the fixes show what was wrong.
2. Make one live Paymob payment and refund it.
3. Try recording, upload and playback on a real iPhone and a cheap Android phone.
4. Have a native speaker read the new Arabic error messages.

## 2. Scope, environment and assumptions

Tested on a local copy only: Docker, Odoo 19, Postgres 16, SeaweedFS for videos, Chromium in phone and desktop sizes, a local mail catcher. All accounts and data were made for the test. Production was not touched.

Assumptions:

- The brief says pay per unlock. The code sells monthly plans with a number of unlocks, so that was tested. Limits apply only with `JABJOB_BILLING=1`. There is no credit wallet.
- The phone number is the paid contact. By design it appears at round 2, offer or hire. People who applied themselves do not use an unlock.
- "Admin" is the Odoo back office. "Pause a job" is close and reopen. "Invoice" is the emailed receipt. These, and a separate audit log, do not exist as features: a report keeps who reviewed it and when.
- Languages are English and Arabic; there are no others.
- Pull request 53 (account deletion) was still open, so its fix is merged into this branch.

## 3. Coverage

| What | Tested | Total | Share |
|---|---|---|---|
| Modules | 17 | 17 | 100%, phone shells only as web pages |
| Endpoints called | 184 | 184 | 100% |
| Endpoints that answered with success | 183 | 184 | 99% |
| Screens opened (2 languages, 3 sizes, 516 views) | 46 | 46 | 100% |
| Workflows with every case passed | 51 | 51 | 100% |
| Scheduled jobs run | 13 | 13 | 100% |
| Controls pressed | 1841 |  | English and Arabic, at 360 px |

Endpoints without a success answer: `/auth/role`. `/auth/role` always refuses by design.

Controls: 899 pressed in Arabic and 942 in English. The first 45 controls of each screen were pressed; the page had to open, show text and give no script or server error after each. Sign out and delete were left to the journeys. A swipe was tried in the journeys only.

Not tested, and why:

- Live Paymob, WhatsApp, SMS, push, Claude and speech to text: real messages and payments were a hard stop, and there are no sandbox keys here. Their requests were checked against stand-ins.
- Real phones, the App Store and Play builds, Safari and TalkBack or VoiceOver: none here. Chromium only imitates a phone.
- R2 and the Cloudflare worker, and the production server settings: not reachable from here.
- Load with many users at once, and a penetration test by someone else.
- Recovery from a backup.

## 4. Results by module

| Group | Passed | Failed | Not run |
|---|---|---|---|
| ANALYTICS | 1 | 0 | 0 |
| API | 14 | 0 | 0 |
| BILLING | 5 | 0 | 0 |
| CATALOG-MESSAGING | 13 | 0 | 0 |
| CLOSING | 11 | 0 | 0 |
| CV-INVITE | 13 | 0 | 0 |
| DESCRIPTION | 5 | 0 | 0 |
| FLOW | 6 | 0 | 0 |
| FULLAPP | 13 | 0 | 0 |
| INTERVIEW | 6 | 0 | 0 |
| JOB-CHAT | 10 | 0 | 0 |
| JOB-SLIDES | 9 | 0 | 0 |
| MEDIA | 6 | 0 | 0 |
| PRIVACY | 7 | 0 | 0 |
| PUSH | 4 | 0 | 0 |
| QA-ACCESS | 13 | 0 | 0 |
| QA-BACKOFFICE | 16 | 0 | 0 |
| QA-HAPPY | 5 | 0 | 0 |
| QA-PAYWALL | 12 | 0 | 0 |
| QA-REGRESSION | 19 | 0 | 0 |
| REPORT | 3 | 0 | 0 |
| RICHER | 10 | 0 | 0 |
| SCREENING | 10 | 0 | 0 |
| SCRIPT-VOICE | 9 | 0 | 0 |
| SESSIONS | 7 | 0 | 0 |
| STORAGE | 7 | 0 | 0 |
| TINDER | 4 | 0 | 0 |
| TITLES | 3 | 0 | 0 |
| VIRAL | 8 | 0 | 0 |
| WORKFLOW | 14 | 0 | 0 |
| Browser, network and race checks | 38 | 0 | 0 |

Blocked: 7 live integrations (Paymob, WhatsApp, SMS, push, Claude, speech to text, R2).

## 5. Defect register

All of these are fixed. Each server defect has a test that was seen failing without the fix and passing with it. The screen and network defects were seen in the browser before and were gone after.

| ID | Severity | Module | Defect | Commit | Test |
|---|---|---|---|---|---|
| PR-53 | High | Accounts | People could not find how to delete their account | `c5dd8e8` | API delete_employer_account |
| QA-01 | High | Moderation | A hidden video could be made public again by its owner | `c07c64b` | qa_01 |
| QA-02 | High | Moderation | A job taken down by moderation could be reopened by the employer | `2aff988` | qa_02 |
| QA-03 | High | Security | Uploads accepted any file type | `47a7ef6` | qa_03, qa_03b |
| QA-04 | High | Paywall | Plan limits could be passed with simultaneous requests | `9aff686` | RACE-02 |
| QA-06 | High | Payments | A repeated payment message after a refund gave the plan back; currency was not checked | `caac83c` | qa_06, qa_06b |
| QA-07 | High | Payments | Paying twice in advance gave overlapping months | `e461595` | qa_07 |
| QA-09 | High | Accounts | An email could be confirmed with a code sent for something else | `f00a398` | qa_09 |
| QA-13 | High | Privacy | Deleting a worker account left personal data behind | `f68ba77` | qa_13 |
| QA-14 | High | Privacy | Photos of workers were open to anyone with a number in the link | `5a2f21c` | qa_14 |
| QA-16 | High | Paywall | Undo gave the unlock back after the phone number was shown | `fd745c1` | qa_16 |
| QA-32 | High | Moderation | Blocking an account left its other videos and jobs online | `3e524cb` | qa_32 |
| QA-33 | High | Verification | A verified company could rename itself and keep the tick | `cec43a8` | qa_33 |
| QA-05 | Medium | Paywall | Bonus unlocks were not returned on undo | `6690f57` | qa_05 |
| QA-08 | Medium | API | Broken values caused server errors | `411163d` | QA-ACCESS broken_input |
| QA-10 | Medium | Privacy | Confidential jobs gave the company away in some lists | `bf5ce7c` | qa_10 |
| QA-11 | Medium | Security | Text typed by a worker could run as a formula in the Excel export | `80f7fc7` | qa_11 |
| QA-12 | Medium | Security | The Odoo connector could be pointed at internal addresses | `52cfd82` | qa_12 |
| QA-15 | Medium | Paywall | Talent search at the plan limit showed an error instead of the plans screen | `e65fb76` | qa_15 |
| QA-17 | Medium | Paywall | People who can no longer be hired were shown and charged for | `a6325b6` | qa_17 |
| QA-22 | Medium | Screens | Pages slid sideways on a 320 px phone | `cce75c1` | SCREENS |
| QA-23 | Medium | Screens | Account was blank when signed out | `29cc091` | SCREENS |
| QA-24 | Medium | Screens | A page that does not exist loaded for ever | `a69a546` | SCREENS |
| QA-28 | Low | Performance | The web container sent app files uncompressed | `482fce7` | NET-01, NET-10 |
| QA-29 | Medium | Offline | A page stayed empty after the connection came back | `e2b5d02` | NET-04 |
| QA-34 | Medium | Video | A Vesume could be published without its file | `f101fc0` | qa_34 |
| QA-35 | Medium | Privacy | The chat of a confidential job showed the recruiter's name | `5832142` | qa_35 |
| QA-37 | Medium | Back office | Staff could not open the WhatsApp/SMS outbox, chat or notification lists | `dec911c` | qa_37 |
| QA-38 | Medium | Arabic | 166 of 189 server messages were English in the Arabic app | `d4a7fef` | qa_messages.py |
| QA-40 | Medium | Abuse | No limit on team invitations sent by WhatsApp | `5313d90` | qa_40 |
| QA-18 | Low | Plans | The number of people in a plan was not enforced | `59e895a` | qa_18 |
| QA-19 | Low | API | The same label twice caused a server error | `411163d` | qa_19 |
| QA-21 | Low | Paywall | A double tap on a decision gave an error | `031ccee` | qa_21, RACE-01 |
| QA-25 | Low | Screens | Copy did nothing without clipboard access | `e9f5b71` | Checked by hand, no automated test |
| QA-26 | Low | Accessibility | Two controls had no name for screen readers | `deffdab` | SCREENS |
| QA-27 | Low | Arabic | Two kinds of digits on one screen | `494b7e2` | Checked by hand, no automated test |
| QA-30 | Low | Screens | The worker home slid sideways in Arabic at 320 px | `0426457` | SCREENS |
| QA-31 | Low | Moderation | Dismissing a late report left the content hidden | `47b1c9a` | qa_31 |
| QA-36 | Low | Security | The web container sent no security headers | `024c13b` | NET-10 |
| QA-39 | Low | Interviews | Negative or endless interview lengths were saved | `f84229b` | qa_39 |

How to see each one on the old version, the cause and the place. File lines are those before the fix.

| ID | Steps | Seen and expected | Cause | File and line before the fix |
|---|---|---|---|---|
| PR-53 | Sign in as an employer, open Privacy, choose Delete account. | Deleting looked impossible; now the page opens on two clear buttons. Already known and open as pull request 53; included here. | The page opened with nothing to delete in sight, and the last button needed the English word DELETE. | `controllers/auth.py:187`, `models/res_users.py:75`, `web/src/i18n.tsx:260`, `web/src/pages/Account.tsx:1` |
| QA-01 | As a worker, take a video that moderation has hidden. Call complete, then publish. | Completing the upload again set it back; it must stay hidden. | Completing an upload set the state without looking at the hidden state. | `models/video.py:159` |
| QA-02 | Report a job until it is hidden. As the employer, press Open again. | Publish worked; it must be refused. | Hiding only closed the job, and nothing remembered that moderation did it. | `models/hr_job.py:14`, `models/report.py:89` |
| QA-03 | Ask for an upload address with a web page type, or send an SVG with a script as a photo. Open the file. | A file that is not a video or picture could be served from the app address. Only real videos and pictures pass now, and storage answers cannot run as pages. | The sender's file type was trusted and stored. | `controllers/candidate.py:11`, `controllers/candidate_extra.py:1`, `controllers/common.py:13`, `controllers/employer.py:11` |
| QA-04 | On a plan of 3 unlocks, shortlist 7 people at the same moment. | 7 unlocks went through on a plan of 3; now 3. | Each request counted before the others had saved. | `models/billing.py:117` |
| QA-06 | Pay for a plan, refund it, then send the first payment message again. Also pay the right number in another currency. | A refunded payment must stay refunded, and the currency must match. | A paid message was applied whatever the state; only the amount was compared. | `models/billing.py:281` |
| QA-07 | Pay for the same plan three times in advance and read the dates. | Three payments gave two months; now three. | Each renewal started from the active plan, not from the last one waiting. | `models/billing.py:135` |
| QA-09 | Ask for a sign-in code by phone, then use it to confirm any email address. | Each code now works only for what it was sent for. | A code was not tied to its purpose and address. | `controllers/closing.py:283`, `models/otp.py:65` |
| QA-13 | Fill in a full worker profile, chat and do an interview, delete the account, then read the database. | Work history, messages and answers stayed; they are erased now. | The deletion cleared only the main fields. | `models/res_users.py:67` |
| QA-14 | Signed out, open the photo link and count the number up. | Photos now need a sign-in with a reason to see them; company logos stay public. | The photo route did not ask who was looking. | `controllers/public.py:70` |
| QA-16 | Shortlist, invite to round 2, read the phone, turn down, bring back, press Undo. | No undo from round 2 on. | Undo looked at the last swipe only, not at the history. | `models/swipe.py:66` |
| QA-32 | In the back office, block the account behind a reported video. Look for its other videos and jobs. | Only the reported item went down; now everything does. | Only the reported item was changed. | `models/report.py:126` |
| QA-33 | Get a company verified, then change its name in the company page. | The name is locked while verified; support can change it. | The name could be edited without touching the verified mark. | `controllers/employer_extra.py:323` |
| QA-05 | Use a bonus unlock, then undo. | They are returned, and counted once. | Bonus unlocks were counted in two places and not given back. | `models/billing.py:107`, `models/swipe.py:24`, `models/viral.py:226` |
| QA-08 | Send text for a number, a list for text, or a huge number to any endpoint. | Every endpoint now answers with a plain message. | Conversion errors were not caught in the common wrapper. | `controllers/common.py:15` |
| QA-10 | Apply to a confidential job. Look at who viewed the Vesume, the data export and job alerts by company name. | The name is hidden everywhere until round 2. | These lists did not check the confidential mark. | `controllers/privacy.py:88`, `models/candidate_extra.py:70`, `models/closing.py:116`, `web/src/api.ts:320` |
| QA-11 | Apply with a name that starts with an equals sign and export the applicants to Excel. Also export a job with a colon in the title. | Exported as text. | Cells were written as they came; sheet names were not cleaned. | `controllers/closing.py:134` |
| QA-12 | Set the Odoo address of the connector to an internal one and press Test. | Only public https addresses. | The address was not checked. | `models/closing.py:15` |
| QA-15 | Use up the plan, then pick someone in Talent. | Answers 402, which opens the plans. | The plan error was turned into a general error. | `controllers/talent.py:8` |
| QA-17 | Set a worker to not looking, open the deck of a matching job, and shortlist someone without a Vesume. | They are left out. | The deck and the swipe used looser rules than the search. | `models/growth.py:49`, `models/swipe.py:48`, `models/talent.py:16` |
| QA-22 | Open any page at 320 px. | Header and titles fit. | The word mark and role label did not shrink. | `web/src/design.css:448` |
| QA-23 | Signed out, open /account. | It asks for the sign-in and comes back. | The route had no sign-in check. | `web/src/App.tsx:64` |
| QA-24 | Open an application or job that was removed. | It says so and offers a way out. | A failed load was treated as still loading. | `web/src/components/ui.tsx:3`, `web/src/i18n.tsx:205` |
| QA-28 | Open the jobs page for the first time on slow 3G. | First jobs screen on slow 3G: 25.5 s locally, now 8.4 s. The live site was not affected: its front server (Caddy) already compressed them, as checked on 2 January. | Compression was off in nginx. | `web/nginx.conf:37` |
| QA-29 | Go offline, open a page, go online again. | It loads by itself. | Nothing asked the page to load again. | `web/src/components/Layout.tsx:1`, `web/src/components/ui.tsx:5` |
| QA-34 | Ask for an upload address, send nothing, call complete and publish. | The server checks that the file arrived. | The server took the app's word. | `models/video.py:165`, `services/storage.py:38` |
| QA-35 | Apply to a confidential job and get a chat message from the recruiter. | Hidden until round 2. | The message always carried the sender's name. | `controllers/chat.py:76`, `models/message.py:90` |
| QA-37 | In the back office open the message outbox with two or more records. | They crashed with more than one record; they open now. | A field named read replaced a built-in Odoo function. | `controllers/candidate.py:600`, `controllers/chat.py:63`, `controllers/inbox.py:33`, `models/inbox.py:66` |
| QA-38 | In Arabic, cause any error, such as a wrong code. | All have Arabic now. | The messages had no Arabic entries. | `web/src/serverMessages.ts:1` |
| QA-40 | Invite 21 people to a team in one day. | 20 a day for each company. | No limit existed. | `models/team.py:2` |
| QA-18 | With plan limits on, invite more people than the plan allows. | It is, when plan limits are on. | The number was shown but never checked. | `controllers/employer_extra.py:406`, `models/billing.py:121` |
| QA-19 | Save the same label or saved search twice. | A plain message. | The database refusal was not caught. | `controllers/common.py:15` |
| QA-21 | Send the same swipe several times. | It returns the same decision. | Each call added a record. | `models/swipe.py:35` |
| QA-25 | Press Copy in a browser without clipboard access. | It works, or says it could not. | The failure was ignored. | `web/src/components/HiredCard.tsx:7`, `web/src/components/ScreeningLink.tsx:5`, `web/src/components/ShareVideo.tsx:7`, `web/src/pages/Invite.tsx:7` |
| QA-26 | Read the question list and the skill card link with a screen reader. | Named. | The controls had no label. | `web/src/pages/candidate/Vesumes.tsx:92`, `web/src/pages/employer/InterviewRoom.tsx:126` |
| QA-27 | In Arabic, open plans or a job with dates. | One kind. | Dates used the browser's default Arabic digits. | `web/src/components/JobFacts.tsx:6`, `web/src/components/VideoPlayer.tsx:11`, `web/src/components/ui.tsx:129`, `web/src/i18n.tsx:1409` |
| QA-30 | Open the worker home in Arabic at 320 px with an interview waiting. | The buttons wrap. | The two buttons could not wrap. | `web/src/design.css:198` |
| QA-31 | Report an item until it is hidden, report it once more, dismiss the last report. | Any report on the item brings it back. | Only the report that caused the hiding was marked. | `models/report.py:113` |
| QA-36 | Read the headers of any page. | Added. The live site already sent these headers through Caddy, as checked on 2 January. | None were set in nginx. | `web/nginx.conf:96` |
| QA-39 | Create interview times with a length of -30 or 100000 minutes. | 5 minutes to 8 hours. | The length was not checked. | `controllers/employer.py:488` |

Open:

| ID | Severity | Module | Point |
|---|---|---|---|
| OPEN-1 | Medium | Paywall | A worker can type or say a phone number in the headline, chat or video, and an employer then sees it before round 2. The API never adds it. Masking is a product decision. |
| OPEN-2 | Medium | Plans | Moving to another plan ends the current one at once, and the paid days left are lost. Needs a business rule. |
| OPEN-3 | Medium | Payments | When staff set a payment to refunded by hand, the plan goes on. Only a refund reported by Paymob ends it. Read in the code. |
| OPEN-4 | Medium | Moderation | Three reports without sign-in from three addresses hide a video or job until staff look. By design, but it can be abused. |
| OPEN-5 | Low | Team | A new employer with a waiting team invitation joins that company without being asked, and a second company's invitation replaces the first. Read in the code. |
| OPEN-6 | Low | Payments | Refunding one of two boosts ends both. Read in the code. |
| OPEN-7 | Low | Video | No size limit when a phone uploads straight to R2. Read in the code. |
| OPEN-8 | Low | Privacy | Free-text notes that an employer wrote about a worker stay after the worker deletes the account. |
| OPEN-9 | Low | Accessibility | Some small text links and dots are under 24 px high. |
| OPEN-10 | Low | Performance | The whole app is one 885 KB script (smaller once compressed). The dashboard and job list use about 4 to 5 more queries for each added job and applicant. |

## 6. Paywall and security

- **Contact details**: the raw answers of every employer and public endpoint, and the notifications to employers, were searched for the worker's phone and email before round 2. None had them. Another company still saw nothing after the first one unlocked.
- **Charged once**: 8 taps at the same moment used one unlock. 7 different unlocks at once on a plan of 3 gave 3. An undo returns one unlock, once. Six copies of one payment gave one plan.
- **Access**: signed out, expired session, wrong side, another company's numbers, viewer and recruiter were tried on every endpoint that applies. No leak remains.
- **Scripts in text**: names, headlines and job texts with HTML were shown as text on all screens.
- **Secrets**: no live keys found in the git history or the web files. `npm audit` found 0 known problems in the shipped packages.
- **Headers and uploads**: see QA-03 and QA-36.
- **Left**: OPEN-1 is the one way round the paywall, by the worker's own choice.

## 7. Traceability

[TRACEABILITY.md](TRACEABILITY.md) ties each workflow, screen and endpoint to its cases, with the answers seen. [INVENTORY.md](INVENTORY.md) has modules, roles and lifecycles; [TEST_PLAN.md](TEST_PLAN.md) the groups and priorities.

| ID | Role | Workflow | Cases | Result |
|---|---|---|---|---|
| W01 | Worker | Sign up with phone and code; wrong, expired and too many codes | FLOW-06, API-01, SESSIONS-06, CATALOG-MESSAGING-06, RACE-06, E2E | PASS |
| W02 | Worker | Ask for the code by SMS instead of WhatsApp | API-07, CATALOG-MESSAGING-12 | PASS |
| W03 | Worker | Give, renew and withdraw consents; download my data | PRIVACY-01, PRIVACY-03, PRIVACY-04 | PASS |
| W04 | Worker | Fill in the profile, photo, languages, experience, portfolio | RICHER-09, QA-HAPPY-03, QA-REGRESSION-04, FULLAPP-06 | PASS |
| W05 | Worker | Record a Vesume in the app, with or without a script | E2E, E2E-CAMERA, NET-06, NET-08, SCRIPT-VOICE-01 | PASS |
| W06 | Worker | Upload from the gallery; broken, slow and missing uploads; wrong file types | NET-05, NET-09, QA-BACKOFFICE-10, QA-REGRESSION-03 | PASS |
| W07 | Worker | Replace or delete a Vesume; the file goes too | FLOW-05, MEDIA-06, QA-BACKOFFICE-15 | PASS |
| W08 | Worker | Record a proof clip | RICHER-09 | PASS |
| W09 | Worker | Search and filter jobs; swipe jobs | API-02, RICHER-09, TINDER-04, QA-BACKOFFICE-16 | PASS |
| W10 | Worker | Apply, once; super apply and undo | RACE-04, TINDER-04, E2E | PASS |
| W11 | Worker | Answer the employer's video questions before the deadline | E2E, FULLAPP-05, WORKFLOW-10 | PASS |
| W12 | Worker | Apply through a shared link and answer in one sitting | SCREENING-01, SCREENING-02, E2E-SCREENING | PASS |
| W13 | Worker | Withdraw, and apply again | RICHER-04, WORKFLOW-08 | PASS |
| W14 | Worker | Book, move or cancel an interview time | QA-HAPPY-01, RACE-05, CLOSING-11, WORKFLOW-13 | PASS |
| W15 | Worker | Accept or decline an offer | CLOSING-01, CLOSING-02 | PASS |
| W16 | Worker | Saved jobs, alerts, followed companies | FULLAPP-06, RICHER-05 | PASS |
| W17 | Worker | Notifications in the app, push and WhatsApp, in the chosen language | PUSH-04, CATALOG-MESSAGING-05, FULLAPP-02 | PASS |
| W18 | Worker | Review the employer after the interview | FULLAPP-07, QA-HAPPY-01 | PASS |
| W19 | Worker | Featured profile (free or paid) | CLOSING-09, BILLING-04, QA-HAPPY-05 | PASS |
| W20 | Worker | Invite friends, share the Vesume video and the hired card | VIRAL-01, VIRAL-08, VIRAL-07 | PASS |
| W21 | Worker | Answer an invitation from an employer | TINDER-01, QA-HAPPY-01 | PASS |
| W22 | Both | Switch language, English and Arabic; errors included | API-09, API-10, SCREENS | PASS |
| W23 | Both | Stay signed in, sign out, expired session | SESSIONS-01, SESSIONS-03, QA-ACCESS-02, E2E-SIGNED-IN | PASS |
| W24 | Both | Delete the account | API-12, API-13, API-14, QA-REGRESSION-13, QA-BACKOFFICE-15 | PASS |
| W25 | Both | Chat; block and report | FULLAPP-03, FULLAPP-04, QA-HAPPY-02, QA-BACKOFFICE-11 | PASS |
| W26 | Both | Confirm an email address and sign in with it | CLOSING-10, QA-REGRESSION-09 | PASS |
| W27 | Employer | Sign up as a company; join a team by invitation | API-05, FULLAPP-01, E2E | PASS |
| W28 | Employer | Company papers, waiting for verification, jobs go live | RICHER-06, WORKFLOW-01, QA-BACKOFFICE-07, QA-BACKOFFICE-08 | PASS |
| W29 | Employer | Post a job by text or voice, edit the slides, publish | FLOW-01, JOB-SLIDES-01, JOB-SLIDES-09, E2E-SLIDES | PASS |
| W30 | Employer | Edit, close and reopen a job; closing date; full team | RICHER-07, WORKFLOW-11, WORKFLOW-12, QA-REGRESSION-02 | PASS |
| W31 | Employer | Swipe applicants: shortlist, turn down, undo, bring back | FLOW-03, WORKFLOW-05, WORKFLOW-07, QA-PAYWALL-09 | PASS |
| W32 | Employer | Search and filter the talent pool, save, invite | RICHER-03, FULLAPP-12, FULLAPP-08, QA-REGRESSION-15 | PASS |
| W33 | Employer | Watch Vesumes and answers | E2E-PLAYBACK, QA-REGRESSION-14, CLOSING-05 | PASS |
| W34 | Employer | Unlock: used once, within the plan, returned on undo | QA-PAYWALL-05, QA-PAYWALL-07, QA-PAYWALL-08, QA-PAYWALL-11, RACE-01, RACE-02, RACE-03 | PASS |
| W35 | Employer | Contact details appear at round 2, for that company only | QA-PAYWALL-01, QA-PAYWALL-02, QA-PAYWALL-04, QA-HAPPY-01 | PASS |
| W36 | Employer | Buy a plan; receipt; repeated, forged and wrong callbacks | BILLING-03, BILLING-04, QA-REGRESSION-08, QA-REGRESSION-07, QA-REGRESSION-06, RACE-07, QA-HAPPY-05 | PASS |
| W37 | Employer | Refund ends the plan | QA-REGRESSION-05, BILLING-03, BILLING-04 | PASS |
| W38 | Employer | Interview times, round 2, offer, hire, turn down | E2E, E2E-WORKFLOW, QA-BACKOFFICE-12, WORKFLOW-04 | PASS |
| W39 | Employer | Live video interview with questions, notes and report | INTERVIEW-05, INTERVIEW-06 | PASS |
| W40 | Employer | Upload CVs and email the video interview | CV-INVITE-06, CV-INVITE-11, E2E-CV-INVITES | PASS |
| W41 | Employer | Team roles: owner, recruiter, viewer | QA-ACCESS-06, QA-ACCESS-07, FULLAPP-11, QA-BACKOFFICE-13 | PASS |
| W42 | Employer | Scorecards, labels, question sets, Excel export, Odoo push | RICHER-10, CLOSING-04, CLOSING-06, QA-REGRESSION-11, QA-REGRESSION-12 | PASS |
| W43 | Employer | Confidential job | WORKFLOW-14, QA-REGRESSION-10, QA-BACKOFFICE-11 | PASS |
| W44 | Visitor | Landing, jobs, job link, skill card, company page, legal pages | SCREENS, API-02, QA-ACCESS-01, QA-ACCESS-11, QA-ACCESS-11 | PASS |
| W45 | Visitor | Report a video or a job | REPORT-01, REPORT-03 | PASS |
| W46 | Staff | Review reports: hide, dismiss, block the account | QA-BACKOFFICE-04, QA-BACKOFFICE-05, QA-BACKOFFICE-06, REPORT-02 | PASS |
| W47 | Staff | Back-office screens and rights | QA-BACKOFFICE-01, QA-BACKOFFICE-03, QA-BACKOFFICE-02 | PASS |
| W48 | Staff | Broadcast, featured candidates, casting filters, KPIs | QA-BACKOFFICE-09, FULLAPP-09, FLOW-04, ANALYTICS-01 | PASS |
| W49 | Staff | Data requests and retention | PRIVACY-04, PRIVACY-07, PRIVACY-05 | PASS |
| W50 | System | 13 scheduled jobs | QA-BACKOFFICE-14 | PASS |
| W51 | System | No signal, slow signal, server down, restart | NET-01, NET-02, NET-03, NET-04, E2E-SERVER-DOWN, E2E-LAUNCH | PASS |

## 8. What is left for a person

- Real iPhone and Android: camera, upload on mobile data, calls during recording, push.
- One live payment and refund, and one WhatsApp and SMS code on a number of yours.
- A decision on OPEN-1 (hide typed phone numbers?) and OPEN-2 (credit for paid days left?).
- App Store and Play: web fixes reach the apps through the server; no new store build is needed for them, as read in the code.
- After the update, check that the server really runs the new version and that videos still play.

## 9. How to run it again

```
docker compose up -d --build
scripts/runtests.sh                     # all Odoo tests, fresh database
python3 scripts/qa_messages.py          # Arabic for every server message
export NODE_PATH=$(npm root -g)          # needs Playwright
node scripts/qa_screens.js              # every screen; CLICK=1 presses every control, LANG2=ar in Arabic
node scripts/qa_network.js              # slow and broken networks
MOBILE=1 node scripts/e2e.js            # the full journey; the other e2e-*.js explain their settings
python3 scripts/qa_concurrency.py       # simultaneous requests; needs the .env lines named in the file
python3 scripts/qa_matrix.py LOGDIR     # rebuild the traceability from the logs
```

For the local browser scripts set `JABJOB_VERIFY_EMPLOYERS=0` in `.env`.
