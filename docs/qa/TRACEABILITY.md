# Traceability

Made by `scripts/qa_matrix.py` from the code and the logs of the last run. "Answers seen" are the HTTP
statuses in those logs. Every endpoint is also called by the access cases QA-ACCESS-01 to 13 (signed out,
expired session, wrong side, other company, viewer, missing header, 11 kinds of broken input).

## Workflows

| ID | Role | Priority | Workflow | Cases | Result |
|---|---|---|---|---|---|
| W01 | Worker | P1 | Sign up with phone and code; wrong, expired and too many codes | FLOW-06, API-01, SESSIONS-06, CATALOG-MESSAGING-06, RACE-06, E2E | PASS |
| W02 | Worker | P2 | Ask for the code by SMS instead of WhatsApp | API-07, CATALOG-MESSAGING-12 | PASS |
| W03 | Worker | P1 | Give, renew and withdraw consents; download my data | PRIVACY-01, PRIVACY-03, PRIVACY-04 | PASS |
| W04 | Worker | P1 | Fill in the profile, photo, languages, experience, portfolio | RICHER-09, QA-HAPPY-03, QA-REGRESSION-04, FULLAPP-06 | PASS |
| W05 | Worker | P1 | Record a Vesume in the app, with or without a script | E2E, E2E-CAMERA, NET-06, NET-08, SCRIPT-VOICE-01 | PASS |
| W06 | Worker | P1 | Upload from the gallery; broken, slow and missing uploads; wrong file types | NET-05, NET-09, QA-BACKOFFICE-10, QA-REGRESSION-03 | PASS |
| W07 | Worker | P1 | Replace or delete a Vesume; the file goes too | FLOW-05, MEDIA-06, QA-BACKOFFICE-15 | PASS |
| W08 | Worker | P2 | Record a proof clip | RICHER-09 | PASS |
| W09 | Worker | P1 | Search and filter jobs; swipe jobs | API-02, RICHER-09, TINDER-04, QA-BACKOFFICE-16 | PASS |
| W10 | Worker | P1 | Apply, once; super apply and undo | RACE-04, TINDER-04, E2E | PASS |
| W11 | Worker | P1 | Answer the employer's video questions before the deadline | E2E, FULLAPP-05, WORKFLOW-10 | PASS |
| W12 | Worker | P1 | Apply through a shared link and answer in one sitting | SCREENING-01, SCREENING-02, E2E-SCREENING | PASS |
| W13 | Worker | P1 | Withdraw, and apply again | RICHER-04, WORKFLOW-08 | PASS |
| W14 | Worker | P1 | Book, move or cancel an interview time | QA-HAPPY-01, RACE-05, CLOSING-11, WORKFLOW-13 | PASS |
| W15 | Worker | P1 | Accept or decline an offer | CLOSING-01, CLOSING-02 | PASS |
| W16 | Worker | P2 | Saved jobs, alerts, followed companies | FULLAPP-06, RICHER-05 | PASS |
| W17 | Worker | P2 | Notifications in the app, push and WhatsApp, in the chosen language | PUSH-04, CATALOG-MESSAGING-05, FULLAPP-02 | PASS |
| W18 | Worker | P2 | Review the employer after the interview | FULLAPP-07, QA-HAPPY-01 | PASS |
| W19 | Worker | P2 | Featured profile (free or paid) | CLOSING-09, BILLING-04, QA-HAPPY-05 | PASS |
| W20 | Worker | P3 | Invite friends, share the Vesume video and the hired card | VIRAL-01, VIRAL-08, VIRAL-07 | PASS |
| W21 | Worker | P2 | Answer an invitation from an employer | TINDER-01, QA-HAPPY-01 | PASS |
| W22 | Both | P2 | Switch language, English and Arabic; errors included | API-09, API-10, SCREENS | PASS |
| W23 | Both | P1 | Stay signed in, sign out, expired session | SESSIONS-01, SESSIONS-03, QA-ACCESS-02, E2E-SIGNED-IN | PASS |
| W24 | Both | P1 | Delete the account | API-12, API-13, API-14, QA-REGRESSION-13, QA-BACKOFFICE-15 | PASS |
| W25 | Both | P1 | Chat; block and report | FULLAPP-03, FULLAPP-04, QA-HAPPY-02, QA-BACKOFFICE-11 | PASS |
| W26 | Both | P2 | Confirm an email address and sign in with it | CLOSING-10, QA-REGRESSION-09 | PASS |
| W27 | Employer | P1 | Sign up as a company; join a team by invitation | API-05, FULLAPP-01, E2E | PASS |
| W28 | Employer | P1 | Company papers, waiting for verification, jobs go live | RICHER-06, WORKFLOW-01, QA-BACKOFFICE-07, QA-BACKOFFICE-08 | PASS |
| W29 | Employer | P1 | Post a job by text or voice, edit the slides, publish | FLOW-01, JOB-SLIDES-01, JOB-SLIDES-09, E2E-SLIDES | PASS |
| W30 | Employer | P1 | Edit, close and reopen a job; closing date; full team | RICHER-07, WORKFLOW-11, WORKFLOW-12, QA-REGRESSION-02 | PASS |
| W31 | Employer | P1 | Swipe applicants: shortlist, turn down, undo, bring back | FLOW-03, WORKFLOW-05, WORKFLOW-07, QA-PAYWALL-09 | PASS |
| W32 | Employer | P1 | Search and filter the talent pool, save, invite | RICHER-03, FULLAPP-12, FULLAPP-08, QA-REGRESSION-15 | PASS |
| W33 | Employer | P1 | Watch Vesumes and answers | E2E-PLAYBACK, QA-REGRESSION-14, CLOSING-05 | PASS |
| W34 | Employer | P1 | Unlock: used once, within the plan, returned on undo | QA-PAYWALL-05, QA-PAYWALL-07, QA-PAYWALL-08, QA-PAYWALL-11, RACE-01, RACE-02, RACE-03 | PASS |
| W35 | Employer | P1 | Contact details appear at round 2, for that company only | QA-PAYWALL-01, QA-PAYWALL-02, QA-PAYWALL-04, QA-HAPPY-01 | PASS |
| W36 | Employer | P1 | Buy a plan; receipt; repeated, forged and wrong callbacks | BILLING-03, BILLING-04, QA-REGRESSION-08, QA-REGRESSION-07, QA-REGRESSION-06, RACE-07, QA-HAPPY-05 | PASS |
| W37 | Employer | P1 | Refund ends the plan | QA-REGRESSION-05, BILLING-03, BILLING-04 | PASS |
| W38 | Employer | P1 | Interview times, round 2, offer, hire, turn down | E2E, E2E-WORKFLOW, QA-BACKOFFICE-12, WORKFLOW-04 | PASS |
| W39 | Employer | P2 | Live video interview with questions, notes and report | INTERVIEW-05, INTERVIEW-06 | PASS |
| W40 | Employer | P2 | Upload CVs and email the video interview | CV-INVITE-06, CV-INVITE-11, E2E-CV-INVITES | PASS |
| W41 | Employer | P2 | Team roles: owner, recruiter, viewer | QA-ACCESS-06, QA-ACCESS-07, FULLAPP-11, QA-BACKOFFICE-13 | PASS |
| W42 | Employer | P2 | Scorecards, labels, question sets, Excel export, Odoo push | RICHER-10, CLOSING-04, CLOSING-06, QA-REGRESSION-11, QA-REGRESSION-12 | PASS |
| W43 | Employer | P2 | Confidential job | WORKFLOW-14, QA-REGRESSION-10, QA-BACKOFFICE-11 | PASS |
| W44 | Visitor | P1 | Landing, jobs, job link, skill card, company page, legal pages | SCREENS, API-02, QA-ACCESS-01, QA-ACCESS-11, QA-ACCESS-11 | PASS |
| W45 | Visitor | P2 | Report a video or a job | REPORT-01, REPORT-03 | PASS |
| W46 | Staff | P1 | Review reports: hide, dismiss, block the account | QA-BACKOFFICE-04, QA-BACKOFFICE-05, QA-BACKOFFICE-06, REPORT-02 | PASS |
| W47 | Staff | P1 | Back-office screens and rights | QA-BACKOFFICE-01, QA-BACKOFFICE-03, QA-BACKOFFICE-02 | PASS |
| W48 | Staff | P2 | Broadcast, featured candidates, casting filters, KPIs | QA-BACKOFFICE-09, FULLAPP-09, FLOW-04, ANALYTICS-01 | PASS |
| W49 | Staff | P2 | Data requests and retention | PRIVACY-04, PRIVACY-07, PRIVACY-05 | PASS |
| W50 | System | P1 | 13 scheduled jobs | QA-BACKOFFICE-14 | PASS |
| W51 | System | P1 | No signal, slow signal, server down, restart | NET-01, NET-02, NET-03, NET-04, E2E-SERVER-DOWN, E2E-LAUNCH | PASS |

## Screens

Every route in `web/src/App.tsx`, opened by `scripts/qa_screens.js` in English and Arabic at 320, 360 and
1280 pixels, with every control pressed at 360 pixels (case SCREENS).

| Route | Case |
|---|---|
| `/` | SCREENS |
| `/login` | SCREENS |
| `/jobs` | SCREENS |
| `/privacy` | SCREENS |
| `/terms` | SCREENS |
| `/support` | SCREENS |
| `/account` | SCREENS |
| `/account/privacy` | SCREENS |
| `/inbox` | SCREENS |
| `/invite` | SCREENS |
| `/messages` | SCREENS |
| `/messages/:id` | SCREENS |
| `/j/:token` | SCREENS |
| `/j/:token/interview` | SCREENS |
| `/card/:slug` | SCREENS |
| `/c/:slug` | SCREENS |
| `/i/:token` | SCREENS |
| `/stop/:token` | SCREENS |
| `/r/interview/:token` | SCREENS |
| `/me` | SCREENS |
| `/me/profile` | SCREENS |
| `/me/vesume/new` | SCREENS |
| `/me/applications` | SCREENS |
| `/me/vesumes` | SCREENS |
| `/me/alerts` | SCREENS |
| `/me/record` | SCREENS |
| `/me/clip` | SCREENS |
| `/me/interested` | SCREENS |
| `/me/viewers` | SCREENS |
| `/me/boost` | SCREENS |
| `/me/applications/:id` | SCREENS |
| `/me/applications/:id/answer` | SCREENS |
| `/employer` | SCREENS |
| `/employer/jobs/:id/pipeline` | SCREENS |
| `/employer/company` | SCREENS |
| `/employer/team` | SCREENS |
| `/employer/talent` | SCREENS |
| `/employer/jobs/new` | SCREENS |
| `/employer/jobs/:id/chat` | SCREENS |
| `/employer/jobs/:id` | SCREENS |
| `/employer/jobs/:id/deck` | SCREENS |
| `/employer/jobs` | SCREENS |
| `/employer/interviews/:id` | SCREENS |
| `/employer/calendar` | SCREENS |
| `/employer/plan` | SCREENS |
| `/employer/jobs/:id/shortlist` | SCREENS |
| `*` | SCREENS |

# Endpoints

## auth

| Endpoint | Method | Sign-in | Cases | Answers seen |
|---|---|---|---|---|
| `/auth/otp/request` | POST | public | API-01, API-07, QA-BACKOFFICE-06, QA-REGRESSION-09, SESSIONS-06 | 200, 400, 403 |
| `/auth/otp/verify` | POST | public | API-01, API-03, QA-BACKOFFICE-06, SESSIONS-06 | 200, 400, 401, 403 |
| `/me` | GET | public | API-09, API-13, API-14, PRIVACY-02, SESSIONS-02, SESSIONS-03, SESSIONS-05 | 200 |
| `/auth/role` | POST | user | API-03 | 401, 403 |
| `/auth/delete-account` | POST | user | API-12, API-13, API-14, QA-REGRESSION-13 | 200, 400, 403 |
| `/auth/lang` | POST | user | API-09, QA-ACCESS-10 | 200, 401, 403 |
| `/auth/logout` | POST | public | API-01, API-03, API-05, API-06, CLOSING-10, FULLAPP-11, FULLAPP-13, INTERVIEW-05, PRIVACY-02, PRIVACY-04, QA-REGRESSION-09, SESSIONS-03 | 200, 403 |
| `/catalog` | GET | public | API-01, API-10 | 200 |

## billing

| Endpoint | Method | Sign-in | Cases | Answers seen |
|---|---|---|---|---|
| `/employer/plan` | GET | user | access cases only | 200, 401, 403 |
| `/employer/plan/checkout` | POST | user | QA-ACCESS-07, QA-HAPPY-05 | 200, 400, 401, 403 |
| `/candidate/boost` | GET | user | CLOSING-11 | 200, 400, 401, 403 |
| `/candidate/boost/checkout` | POST | user | QA-HAPPY-05 | 200, 400, 401, 403 |
| `/paymob/callback` | POST/GET | public | QA-ACCESS-08, QA-REGRESSION-08 | 200, 303, 403 |

## candidate

| Endpoint | Method | Sign-in | Cases | Answers seen |
|---|---|---|---|---|
| `/candidate/profile` | GET | user | API-01, API-02, API-03, API-04, QA-ACCESS-13, QA-BACKOFFICE-06, QA-REGRESSION-04, RICHER-09 | 200, 401, 403 |
| `/candidate/profile` | PUT/POST | user | API-01, API-02, API-03, API-04, QA-ACCESS-13, QA-BACKOFFICE-06, QA-REGRESSION-04, RICHER-09 | 200, 400, 401, 403 |
| `/candidate/prefill` | GET | user | RICHER-09 | 200, 400, 401, 403 |
| `/candidate/videos` | GET | user | API-01, QA-ACCESS-05, QA-BACKOFFICE-10, QA-REGRESSION-03, RICHER-09, SCREENING-02, SCREENING-06, SCREENING-07, SCREENING-08, SCRIPT-VOICE-08 | 200, 401, 403 |
| `/candidate/videos` | POST | user | API-01, QA-ACCESS-05, QA-BACKOFFICE-10, QA-REGRESSION-03, RICHER-09, SCREENING-02, SCREENING-06, SCREENING-07, SCREENING-08, SCRIPT-VOICE-08 | 200, 400, 401, 403, 404 |
| `/candidate/videos/<int:video_id>/complete` | POST | user | API-01, QA-BACKOFFICE-10, QA-REGRESSION-01, RICHER-09 | 200, 400, 401, 403, 404 |
| `/candidate/videos/<int:video_id>/publish` | POST | user | API-01, PRIVACY-03, QA-REGRESSION-01, RICHER-09 | 200, 400, 401, 403, 404 |
| `/candidate/videos/<int:video_id>/delete` | POST | user | QA-REGRESSION-01 | 200, 401, 403, 404 |
| `/candidate/script/tidy` | POST | user | SCRIPT-VOICE-09 | 200, 400, 401, 403, 429 |
| `/candidate/script/dictate` | GET/POST | user | SCRIPT-VOICE-06, SCRIPT-VOICE-07 | 200, 400, 401, 403, 503 |
| `/candidate/apply` | POST | user | CV-INVITE-06, RICHER-09, SCREENING-02, SCREENING-03, SCREENING-04, SCREENING-06, SCREENING-10, TINDER-04 | 200, 400, 401, 403, 404 |
| `/candidate/applications` | GET | user | API-01, QA-REGRESSION-10, SESSIONS-04 | 200, 401, 403 |
| `/candidate/applications/<int:app_id>` | GET | user | CLOSING-11, QA-REGRESSION-10 | 200, 401, 403, 404 |
| `/candidate/applications/<int:app_id>/withdraw` | POST | user | RICHER-09 | 200, 400, 401, 403, 404 |
| `/candidate/following` | GET | user | RICHER-09 | 200, 401, 403 |
| `/candidate/follow/<int:org_id>` | POST | user | RICHER-09 | 200, 401, 403 |
| `/candidate/applications/<int:app_id>/submit` | POST | user | access cases only | 200, 400, 401, 403, 404 |
| `/candidate/applications/<int:app_id>/book` | POST | user | QA-HAPPY-01 | 200, 400, 401, 403, 404 |
| `/candidate/notifications` | GET | user | access cases only | 200, 401, 403 |

## candidate_extra

| Endpoint | Method | Sign-in | Cases | Answers seen |
|---|---|---|---|---|
| `/candidate/home` | GET | user | QA-ACCESS-02, QA-REGRESSION-10, QA-REGRESSION-13 | 200, 401, 403 |
| `/candidate/videos/<int:video_id>/main` | POST | user | QA-HAPPY-03 | 200, 400, 401, 403 |
| `/candidate/portfolio` | POST | user | QA-HAPPY-03, QA-REGRESSION-04 | 200, 400, 401, 403 |
| `/candidate/portfolio/<int:item_id>/delete` | POST | user | access cases only | 200, 401, 403 |
| `/public/portfolio/<int:item_id>/image` | GET | public | access cases only | 200 |
| `/candidate/saved` | GET | user | QA-HAPPY-03 | 200, 401, 403 |
| `/candidate/saved` | POST | user | QA-HAPPY-03 | 200, 400, 401, 403, 404 |
| `/candidate/alerts` | GET | user | access cases only | 200, 401, 403 |
| `/candidate/alerts` | POST | user | access cases only | 200, 400, 401, 403 |
| `/candidate/alerts/<int:alert_id>/delete` | POST | user | access cases only | 200, 401, 403 |

## chat

| Endpoint | Method | Sign-in | Cases | Answers seen |
|---|---|---|---|---|
| `/chats` | GET | user | QA-ACCESS-09, QA-BACKOFFICE-16, QA-REGRESSION-10, QA-REGRESSION-13 | 200, 401 |
| `/chats/<int:app_id>` | GET | user | QA-BACKOFFICE-11 | 200, 400, 401, 404 |
| `/chats/<int:app_id>` | POST | user | QA-BACKOFFICE-11 | 200, 400, 401, 403, 404 |
| `/chats/<int:app_id>/block` | POST | user | access cases only | 200, 401, 403, 404 |
| `/chats/<int:app_id>/report` | POST | user | QA-HAPPY-02 | 200, 400, 401, 403, 404 |
| `/employer/calendar` | GET | user | QA-PAYWALL-03 | 200, 400, 401, 403 |
| `/slots/<int:slot_id>/ics` | GET | user | access cases only | 200, 401, 404 |

## closing

| Endpoint | Method | Sign-in | Cases | Answers seen |
|---|---|---|---|---|
| `/employer/applicants/<int:app_id>/offer` | POST | user | CLOSING-10 | 200, 400, 401, 403, 404 |
| `/candidate/applications/<int:app_id>/offer` | POST | user | CLOSING-11 | 200, 400, 401, 403, 404 |
| `/candidate/applications/<int:app_id>/reschedule` | POST | user | CLOSING-11 | 200, 400, 401, 403, 404 |
| `/employer/question-sets` | GET | user | CLOSING-10 | 200, 401, 403 |
| `/employer/question-sets` | POST | user | CLOSING-10 | 200, 400, 401, 403, 404 |
| `/employer/question-sets/<int:set_id>/delete` | POST | user | access cases only | 200, 401, 403, 404 |
| `/employer/jobs/<int:job_id>/question-sets/<int:set_id>/apply` | POST | user | QA-ACCESS-05 | 200, 401, 403, 404 |
| `/employer/jobs/<int:job_id>/export` | GET | user | CLOSING-10 | 200, 401, 404 |
| `/employer/odoo` | GET | user | CLOSING-10, QA-ACCESS-07 | 200, 401, 403 |
| `/employer/odoo` | POST | user | CLOSING-10, QA-ACCESS-07 | 200, 400, 401, 403 |
| `/employer/odoo/test` | POST | user | access cases only | 200, 401, 403 |
| `/employer/applicants/<int:app_id>/odoo-push` | POST | user | access cases only | 200, 401, 403, 404 |
| `/candidate/viewers` | GET | user | CLOSING-11, QA-REGRESSION-10 | 200, 401, 403 |
| `/candidate/boost/free` | POST | user | CLOSING-11 | 200, 400, 401, 403 |
| `/account/email` | GET | user | CLOSING-10, QA-REGRESSION-09 | 200, 401 |
| `/account/email` | POST | user | CLOSING-10, QA-REGRESSION-09 | 200, 400, 401, 403 |
| `/account/email/confirm` | POST | user | CLOSING-10, QA-REGRESSION-09 | 200, 401, 403 |
| `/account/email/alerts` | POST | user | access cases only | 200, 401, 403 |
| `/auth/email/request` | POST | public | CLOSING-10, QA-REGRESSION-09 | 200, 400, 403 |
| `/auth/email/verify` | POST | public | CLOSING-10, QA-REGRESSION-09 | 200, 400, 403 |
| `/employer/payments/<string:ref>/email` | POST | user | QA-HAPPY-05 | 200, 401, 403, 404 |

## cv_invite

| Endpoint | Method | Sign-in | Cases | Answers seen |
|---|---|---|---|---|
| `/employer/jobs/<int:job_id>/cv` | GET | user | access cases only | 200, 401, 403, 404 |
| `/employer/jobs/<int:job_id>/cv` | POST | user | access cases only | 200, 400, 401, 403, 404 |
| `/employer/jobs/<int:job_id>/cv/<int:invite_id>` | PUT | user | access cases only | 200, 400, 401, 403, 404 |
| `/employer/jobs/<int:job_id>/cv/<int:invite_id>/delete` | POST | user | QA-HAPPY-04 | 200, 401, 403, 404 |
| `/employer/jobs/<int:job_id>/cv/send` | POST | user | access cases only | 200, 400, 401, 403, 404 |
| `/public/cv-invite/<string:token>/stop` | POST | public | access cases only | 200, 403 |
| `/public/cv-invite/<string:token>/unsubscribe` | POST | public | QA-ACCESS-08 | 200 |

## employer

| Endpoint | Method | Sign-in | Cases | Answers seen |
|---|---|---|---|---|
| `/employer/jobs` | GET | user | API-03, QA-BACKOFFICE-16 | 200, 401, 403 |
| `/employer/jobs/chat` | POST | user | API-01, JOB-SLIDES-01 | 200, 400, 401, 403 |
| `/employer/jobs/<int:job_id>` | GET | user | API-01, QA-ACCESS-05, QA-REGRESSION-19, RICHER-10, SCREENING-09 | 200, 401, 403, 404 |
| `/employer/jobs/<int:job_id>` | PUT/POST | user | API-01, QA-ACCESS-05, QA-REGRESSION-19, RICHER-10, SCREENING-09 | 200, 400, 401, 403, 404 |
| `/employer/jobs/<int:job_id>/write` | POST | user | access cases only | 200, 401, 403, 404, 503 |
| `/employer/dictate` | GET/POST | user | JOB-SLIDES-09 | 200, 401, 403, 503 |
| `/employer/jobs/<int:job_id>/description` | POST | user | access cases only | 200, 401, 403, 404 |
| `/employer/jobs/<int:job_id>/duplicate` | POST | user | RICHER-10 | 200, 401, 403, 404 |
| `/employer/jobs/<int:job_id>/video` | POST | user | QA-HAPPY-04, QA-REGRESSION-03 | 200, 400, 401, 403, 404 |
| `/employer/jobs/<int:job_id>/video/<int:video_id>/complete` | POST | user | QA-HAPPY-04 | 200, 401, 403, 404 |
| `/employer/jobs/<int:job_id>/video/delete` | POST | user | access cases only | 200, 401, 403, 404 |
| `/employer/jobs/<int:job_id>/publish` | POST | user | API-01, QA-REGRESSION-02, RICHER-10 | 200, 400, 401, 403, 404 |
| `/employer/jobs/<int:job_id>/close` | POST | user | access cases only | 200, 401, 403, 404 |
| `/employer/jobs/<int:job_id>/deck` | POST | user | API-01, FULLAPP-11, QA-BACKOFFICE-16, QA-REGRESSION-15, SCREENING-01, SCREENING-04, TINDER-04 | 200, 400, 401, 403, 404 |
| `/employer/jobs/<int:job_id>/swipe` | POST | user | API-01, QA-HAPPY-01, QA-HAPPY-04, QA-PAYWALL-01, QA-PAYWALL-05, QA-PAYWALL-06, QA-PAYWALL-07, QA-PAYWALL-09, QA-PAYWALL-10, QA-REGRESSION-15, SCREENING-01, SCREENING-04, TINDER-04 | 200, 400, 401, 402, 403, 404 |
| `/employer/jobs/<int:job_id>/undo` | POST | user | QA-PAYWALL-08, QA-PAYWALL-09, QA-PAYWALL-10 | 200, 400, 401, 403, 404 |
| `/employer/jobs/<int:job_id>/applicants` | GET | user | API-01, QA-BACKOFFICE-16, QA-PAYWALL-02, QA-REGRESSION-13, RICHER-09, RICHER-10 | 200, 400, 401, 403, 404 |
| `/employer/applicants/<int:app_id>/scorecard` | POST | user | RICHER-10 | 200, 400, 401, 403, 404 |
| `/employer/labels` | GET | user | QA-REGRESSION-17, RICHER-10 | 200, 401, 403 |
| `/employer/labels` | POST | user | QA-REGRESSION-17, RICHER-10 | 200, 400, 401, 403 |
| `/employer/labels/<int:label_id>/delete` | POST | user | access cases only | 200, 401, 403 |
| `/employer/applicants/<int:app_id>/labels` | POST | user | RICHER-10 | 200, 400, 401, 403, 404 |
| `/employer/jobs/<int:job_id>/questions/send` | POST | user | API-01, QA-PAYWALL-01 | 200, 400, 401, 403, 404 |
| `/employer/applicants/<int:app_id>/rate` | POST | user | access cases only | 200, 400, 401, 403, 404 |
| `/employer/jobs/<int:job_id>/slots` | POST | user | QA-BACKOFFICE-12, QA-REGRESSION-18 | 200, 400, 401, 403, 404 |
| `/employer/jobs/<int:job_id>/slots/<int:slot_id>/delete` | POST | user | access cases only | 200, 401, 403, 404 |
| `/employer/jobs/<int:job_id>/round2` | POST | user | QA-HAPPY-01 | 200, 400, 401, 403, 404 |
| `/employer/applicants/<int:app_id>/decide` | POST | user | API-01, QA-HAPPY-01, QA-HAPPY-02, RICHER-10 | 200, 400, 401, 403, 404 |
| `/employer/bulk/reject` | POST | user | QA-ACCESS-05 | 200, 400, 401, 403, 404 |
| `/employer/jobs/<int:job_id>/finish` | POST | user | access cases only | 200, 401, 403, 404 |
| `/employer/applicants/<int:app_id>/bring-back` | POST | user | QA-HAPPY-02 | 200, 400, 401, 403, 404 |

## employer_extra

| Endpoint | Method | Sign-in | Cases | Answers seen |
|---|---|---|---|---|
| `/employer/dashboard` | GET | user | FULLAPP-11, QA-BACKOFFICE-16, QA-REGRESSION-13, SCREENING-04, TINDER-04 | 200, 401, 403 |
| `/employer/jobs/<int:job_id>/pipeline` | GET | user | FULLAPP-11, QA-REGRESSION-13, SCREENING-09 | 200, 400, 401, 403, 404 |
| `/employer/applicants/<int:app_id>/move` | POST | user | FULLAPP-11, QA-PAYWALL-02, QA-PAYWALL-10 | 200, 400, 401, 403, 404 |
| `/employer/company` | GET | user | FULLAPP-11, QA-BACKOFFICE-07, QA-BACKOFFICE-08 | 200, 401, 403 |
| `/employer/verification` | POST | user | QA-ACCESS-07, RICHER-10 | 200, 400, 401, 403 |
| `/employer/company` | POST | user | FULLAPP-11, QA-BACKOFFICE-07, QA-BACKOFFICE-08 | 200, 400, 401, 403 |
| `/employer/company/photos` | POST | user | QA-HAPPY-04, QA-REGRESSION-04 | 200, 400, 401, 403 |
| `/employer/company/photos/<int:photo_id>/delete` | POST | user | access cases only | 200, 401, 403 |
| `/public/company/<string:slug>` | GET | public | FULLAPP-11 | 200, 404 |
| `/public/company-photo/<int:photo_id>` | GET | public | QA-REGRESSION-04 | 200 |
| `/employer/team` | GET | user | access cases only | 200, 401, 403 |
| `/employer/team/invite` | POST | user | API-05, FULLAPP-11, QA-ACCESS-07, QA-BACKOFFICE-13, QA-REGRESSION-16 | 200, 400, 401, 402, 403 |
| `/employer/team/invites/<int:invite_id>/cancel` | POST | user | access cases only | 200, 401, 403 |
| `/employer/team/<int:partner_id>` | POST | user | QA-ACCESS-07 | 200, 401, 403, 404 |

## growth

| Endpoint | Method | Sign-in | Cases | Answers seen |
|---|---|---|---|---|
| `/employer/jobs/<int:job_id>/recommended` | GET | user | access cases only | 200, 401, 403, 404 |
| `/employer/jobs/<int:job_id>/invite` | POST | user | QA-HAPPY-01, QA-REGRESSION-15 | 200, 400, 401, 403, 404 |
| `/referral` | GET | user | FULLAPP-13, VIRAL-08 | 200, 401 |
| `/candidate/applications/<int:app_id>/review` | POST | user | QA-HAPPY-01 | 200, 400, 401, 403, 404 |

## inbox

| Endpoint | Method | Sign-in | Cases | Answers seen |
|---|---|---|---|---|
| `/inbox` | GET | user | QA-ACCESS-10, QA-REGRESSION-13 | 200, 400, 401 |
| `/inbox/unread` | GET | user | access cases only | 200, 401 |
| `/inbox/read` | POST | user | access cases only | 200, 401, 403 |

## interview

| Endpoint | Method | Sign-in | Cases | Answers seen |
|---|---|---|---|---|
| `/employer/applicants/<int:app_id>/interview` | POST | user | INTERVIEW-05, INTERVIEW-06, QA-HAPPY-04 | 200, 401, 403, 404 |
| `/employer/applicants/<int:app_id>/interviews` | GET | user | access cases only | 200, 401, 403, 404 |
| `/employer/interviews/<int:itv_id>` | GET | user | INTERVIEW-05, INTERVIEW-06, QA-HAPPY-04 | 200, 401, 403, 404 |
| `/employer/interviews/<int:itv_id>/send-link` | POST | user | QA-HAPPY-04 | 200, 400, 401, 403, 404 |
| `/employer/interviews/<int:itv_id>/questions/generate` | POST | user | INTERVIEW-05 | 200, 401, 403, 404 |
| `/employer/interviews/<int:itv_id>/questions` | POST | user | access cases only | 200, 400, 401, 403, 404 |
| `/employer/interviews/<int:itv_id>/notes` | POST | user | access cases only | 200, 400, 401, 403, 404 |
| `/employer/interviews/<int:itv_id>/start` | POST | user | INTERVIEW-05 | 200, 400, 401, 403, 404 |
| `/employer/interviews/<int:itv_id>/end` | POST | user | INTERVIEW-05 | 200, 401, 403, 404 |
| `/employer/interviews/<int:itv_id>/ice` | GET | user | QA-HAPPY-04 | 200, 401, 403, 404 |
| `/employer/interviews/<int:itv_id>/signals` | GET/POST | user | INTERVIEW-05 | 200, 400, 401, 403, 404 |
| `/employer/interviews/<int:itv_id>/speech` | POST | user | INTERVIEW-05 | 200, 400, 401, 403, 404 |
| `/employer/interviews/<int:itv_id>/live` | POST | user | access cases only | 200, 401, 403, 404 |
| `/employer/interviews/<int:itv_id>/recording` | POST | user | INTERVIEW-05 | 200, 401, 403, 404 |
| `/employer/interviews/<int:itv_id>/recording/done` | POST | user | INTERVIEW-05 | 200, 401, 403, 404 |
| `/employer/interviews/<int:itv_id>/report` | POST | user | INTERVIEW-05 | 200, 400, 401, 403, 404 |
| `/employer/interviews/<int:itv_id>/share` | POST | user | INTERVIEW-05 | 200, 400, 401, 403, 404 |
| `/public/interview/<string:token>` | GET | public | INTERVIEW-05 | 200, 404 |
| `/public/interview/<string:token>/join` | POST | public | INTERVIEW-05 | 200, 403, 404, 410 |
| `/public/interview/<string:token>/ice` | GET | public | INTERVIEW-05 | 200, 404, 410 |
| `/public/interview/<string:token>/signals` | GET/POST | public | INTERVIEW-05 | 200, 403, 404 |
| `/public/interview-report/<string:token>` | GET | public | INTERVIEW-05 | 200, 404 |

## privacy

| Endpoint | Method | Sign-in | Cases | Answers seen |
|---|---|---|---|---|
| `/privacy/consents` | GET | user | PRIVACY-02, PRIVACY-03 | 200, 401 |
| `/privacy/consents` | POST | user | PRIVACY-02, PRIVACY-03 | 200, 400, 401, 403 |
| `/privacy/export` | GET | user | PRIVACY-04, QA-REGRESSION-10 | 200, 401 |
| `/privacy/request` | POST | user | PRIVACY-04 | 200, 400, 401, 403 |

## public

| Endpoint | Method | Sign-in | Cases | Answers seen |
|---|---|---|---|---|
| `/public/photo/<int:partner_id>` | GET | public | QA-REGRESSION-04, QA-REGRESSION-14 | 200, 404 |
| `/client-error` | POST | public | QA-ACCESS-10, QA-ACCESS-11 | 200, 403 |
| `/public/jobs` | GET | public | API-02, QA-BACKOFFICE-16, QA-REGRESSION-10, RICHER-09 | 200, 400 |
| `/public/jobs/<string:token>` | GET | public | CV-INVITE-06, QA-REGRESSION-10, RICHER-10, SCREENING-01, SCREENING-02, SCREENING-07, TINDER-04 | 200, 404 |
| `/public/card/<string:slug>` | GET | public | access cases only | 200, 404 |
| `/track` | POST | public | API-11, QA-ACCESS-10, QA-ACCESS-11 | 200, 400, 403 |
| `/report` | POST | public | QA-ACCESS-10, QA-ACCESS-11, QA-HAPPY-03 | 200, 400, 403, 404 |
| `/videos/<int:video_id>/upload` | POST/PUT | user | QA-REGRESSION-03 | 200, 401, 403, 404 |
| `/videos/<int:video_id>/thumb` | GET | public | QA-HAPPY-03 | 200, 404 |
| `/videos/<int:video_id>/link` | GET | public | API-01 | 200, 404 |
| `/videos/<int:video_id>/stream` | GET | public | QA-REGRESSION-03 | 200, 404 |

## push

| Endpoint | Method | Sign-in | Cases | Answers seen |
|---|---|---|---|---|
| `/push/register` | POST | user | API-09 | 200, 400, 401, 403 |
| `/push/unregister` | POST | user | API-09 | 200, 400, 401, 403 |

## talent

| Endpoint | Method | Sign-in | Cases | Answers seen |
|---|---|---|---|---|
| `/employer/talent` | GET | user | FULLAPP-12, QA-BACKOFFICE-16, QA-REGRESSION-13, SCREENING-04, SCREENING-05 | 200, 400, 401, 403, 404 |
| `/employer/talent/swipe` | POST | user | FULLAPP-12, QA-HAPPY-04, QA-PAYWALL-12, QA-REGRESSION-15 | 200, 400, 401, 402, 403, 404 |
| `/employer/talent/undo` | POST | user | QA-HAPPY-04 | 200, 400, 401, 403 |
| `/employer/talent/saved` | GET | user | FULLAPP-12 | 200, 401, 403 |
| `/employer/talent/saved/<int:cand_id>/remove` | POST | user | access cases only | 200, 401, 403 |
| `/public/top-employers` | GET | public | access cases only | 200 |

## tinder

| Endpoint | Method | Sign-in | Cases | Answers seen |
|---|---|---|---|---|
| `/candidate/interested` | GET | user | TINDER-04 | 200, 401, 403 |
| `/candidate/invites/<int:invite_id>/answer` | POST | user | QA-HAPPY-01 | 200, 401, 403, 404 |
| `/candidate/matches` | GET | user | QA-REGRESSION-10, TINDER-04 | 200, 401, 403 |
| `/candidate/matches/seen` | POST | user | TINDER-04 | 200, 400, 401, 403 |
| `/candidate/super` | GET | user | access cases only | 200, 401, 403 |
| `/candidate/applications/<int:app_id>/undo` | POST | user | access cases only | 200, 400, 401, 403, 404 |

## viral

| Endpoint | Method | Sign-in | Cases | Answers seen |
|---|---|---|---|---|
| `/candidate/videos/<int:video_id>/share-video` | GET | user | QA-HAPPY-03, VIRAL-08 | 200, 401, 403, 404 |
| `/candidate/videos/<int:video_id>/share-video` | POST | user | QA-HAPPY-03, VIRAL-08 | 200, 401, 403, 404 |
| `/videos/<int:video_id>/share.mp4` | GET | user | QA-HAPPY-03 | 200, 401, 404 |
| `/candidate/applications/<int:app_id>/hired-card` | GET | user | VIRAL-08 | 200, 400, 401, 403, 404 |

## Automated cases

| ID | What is checked | Result |
|---|---|---|
| ANALYTICS-01 | numbers per day | PASS |
| API-01 | signup and flow | PASS |
| API-02 | browse jobs | PASS |
| API-03 | A phone number is an employer or a candidate, never both. | PASS |
| API-04 | From before the rule: the account stays an employer, and the candidate side is closed. | PASS |
| API-05 | team invite needs an employer number | PASS |
| API-06 | Every employer endpoint refuses a candidate, and every candidate endpoint refuses an employer. | PASS |
| API-07 | code by sms instead | PASS |
| API-08 | csrf header required | PASS |
| API-09 | app language | PASS |
| API-10 | catalogue in arabic | PASS |
| API-11 | track events | PASS |
| API-12 | delete account | PASS |
| API-13 | delete employer account | PASS |
| API-14 | failed deletion keeps the person signed in | PASS |
| BILLING-01 | hmac matches paymob example | PASS |
| BILLING-02 | free plan limits | PASS |
| BILLING-03 | checkout and callback | PASS |
| BILLING-04 | boost checkout and callback | PASS |
| BILLING-05 | callback needs valid hmac | PASS |
| CATALOG-MESSAGING-01 | fifteen templates with prompts | PASS |
| CATALOG-MESSAGING-02 | chat picks most specific role | PASS |
| CATALOG-MESSAGING-03 | log stub is default | PASS |
| CATALOG-MESSAGING-04 | otp code never stored | PASS |
| CATALOG-MESSAGING-05 | messages follow app language | PASS |
| CATALOG-MESSAGING-06 | otp limits and countries | PASS |
| CATALOG-MESSAGING-07 | webhook gateway | PASS |
| CATALOG-MESSAGING-08 | twilio whatsapp request | PASS |
| CATALOG-MESSAGING-09 | wapilot gateway | PASS |
| CATALOG-MESSAGING-10 | meta otp uses authentication template | PASS |
| CATALOG-MESSAGING-11 | smsmisr gateway | PASS |
| CATALOG-MESSAGING-12 | failure falls back to sms and retry | PASS |
| CATALOG-MESSAGING-13 | code shown only for listed phones | PASS |
| CLOSING-01 | offer accept hires | PASS |
| CLOSING-02 | offer decline closes | PASS |
| CLOSING-03 | video slot gets link and reschedule | PASS |
| CLOSING-04 | question set | PASS |
| CLOSING-05 | views one per day | PASS |
| CLOSING-06 | odoo push on hire | PASS |
| CLOSING-07 | odoo push failure is reported | PASS |
| CLOSING-08 | email alert and receipt | PASS |
| CLOSING-09 | free boost | PASS |
| CLOSING-10 | employer flow export and email login | PASS |
| CLOSING-11 | candidate offer reschedule viewers boost | PASS |
| CV-INVITE-01 | emails | PASS |
| CV-INVITE-02 | names | PASS |
| CV-INVITE-03 | files | PASS |
| CV-INVITE-04 | bad files | PASS |
| CV-INVITE-05 | photo and scan | PASS |
| CV-INVITE-06 | upload check send answer | PASS |
| CV-INVITE-07 | other company | PASS |
| CV-INVITE-08 | no mail server | PASS |
| CV-INVITE-09 | mail refused | PASS |
| CV-INVITE-10 | day limit | PASS |
| CV-INVITE-11 | stop | PASS |
| CV-INVITE-12 | message and mail | PASS |
| CV-INVITE-13 | retention | PASS |
| DESCRIPTION-01 | publish writes one | PASS |
| DESCRIPTION-02 | arabic | PASS |
| DESCRIPTION-03 | own text is kept | PASS |
| DESCRIPTION-04 | text from chat is escaped | PASS |
| DESCRIPTION-05 | message link | PASS |
| FLOW-01 | 01 job chat builds card | PASS |
| FLOW-02 | 02 full flow | PASS |
| FLOW-03 | 03 left swipe on applicant and undo | PASS |
| FLOW-04 | 04 casting guardrail | PASS |
| FLOW-05 | 05 delete video | PASS |
| FLOW-06 | 06 otp | PASS |
| FULLAPP-01 | team invite and roles | PASS |
| FULLAPP-02 | inbox and new applicant | PASS |
| FULLAPP-03 | chat only after shortlist | PASS |
| FULLAPP-04 | block and report chat | PASS |
| FULLAPP-05 | screening deadline and timeline | PASS |
| FULLAPP-06 | saved jobs alerts completeness | PASS |
| FULLAPP-07 | reviews need interview and three to show | PASS |
| FULLAPP-08 | job invite once | PASS |
| FULLAPP-09 | featured first and talent marks | PASS |
| FULLAPP-10 | broadcast and verify | PASS |
| FULLAPP-11 | employer screens and roles | PASS |
| FULLAPP-12 | talent swipe sends questions | PASS |
| FULLAPP-13 | referral signup | PASS |
| INTERVIEW-01 | video slot opens jabjob room | PASS |
| INTERVIEW-02 | rule questions live notes and summary | PASS |
| INTERVIEW-03 | unknown signal and guest api has no ai | PASS |
| INTERVIEW-04 | ice servers | PASS |
| INTERVIEW-05 | full interview | PASS |
| INTERVIEW-06 | other company cannot open room | PASS |
| JOB-CHAT-01 | typos and short forms | PASS |
| JOB-CHAT-02 | typo in a sentence | PASS |
| JOB-CHAT-03 | real words are not corrected | PASS |
| JOB-CHAT-04 | title outside the catalogue | PASS |
| JOB-CHAT-05 | no question twice | PASS |
| JOB-CHAT-06 | role named later refreshes suggestions | PASS |
| JOB-CHAT-07 | edited title is kept | PASS |
| JOB-CHAT-08 | currency | PASS |
| JOB-CHAT-09 | currency words | PASS |
| JOB-CHAT-10 | thousands | PASS |
| JOB-SLIDES-01 | own description is kept | PASS |
| JOB-SLIDES-02 | title comes from the first line | PASS |
| JOB-SLIDES-03 | short message still gives a description | PASS |
| JOB-SLIDES-04 | rewrite is not saved | PASS |
| JOB-SLIDES-05 | rewrite without the assistant says so | PASS |
| JOB-SLIDES-06 | question without the assistant | PASS |
| JOB-SLIDES-07 | question from the assistant | PASS |
| JOB-SLIDES-08 | a job the catalogue does not know can be published | PASS |
| JOB-SLIDES-09 | dictate | PASS |
| MEDIA-01 | The first moments are landscape, the rest portrait: the video is portrait, not stretched wide. | PASS |
| MEDIA-02 | compress local video | PASS |
| MEDIA-03 | uneven phone frames become 30 a second | PASS |
| MEDIA-04 | old video without state is compressed | PASS |
| MEDIA-05 | broken video keeps original | PASS |
| MEDIA-06 | replaced originals deleted after an hour | PASS |
| PRIVACY-01 | signup records consents | PASS |
| PRIVACY-02 | old app signup and update gate | PASS |
| PRIVACY-03 | withdraw video consent unpublishes | PASS |
| PRIVACY-04 | export and requests | PASS |
| PRIVACY-05 | working days | PASS |
| PRIVACY-06 | marketing broadcast only to opt ins | PASS |
| PRIVACY-07 | retention | PASS |
| PUSH-01 | android via firebase | PASS |
| PUSH-02 | iphone via apple and dead tokens | PASS |
| PUSH-03 | register moves phone between accounts | PASS |
| PUSH-04 | notification also pushes | PASS |
| QA-ACCESS-01 | Private endpoints refuse a visitor without a session; public ones never fail. | PASS |
| QA-ACCESS-02 | expired session | PASS |
| QA-ACCESS-03 | A candidate gets nothing from /employer, an employer nothing from /candidate. | PASS |
| QA-ACCESS-04 | IDOR: company B and candidate B use the ids of company A and candidate A. | PASS |
| QA-ACCESS-05 | IDOR through the request body instead of the address. | PASS |
| QA-ACCESS-06 | team viewer changes nothing | PASS |
| QA-ACCESS-07 | recruiter is not owner | PASS |
| QA-ACCESS-08 | missing csrf header | PASS |
| QA-ACCESS-09 | broken input employer | PASS |
| QA-ACCESS-10 | broken input candidate | PASS |
| QA-ACCESS-11 | broken input signed out | PASS |
| QA-ACCESS-12 | Bad values in the address, on every list. | PASS |
| QA-ACCESS-13 | not json | PASS |
| QA-BACKOFFICE-01 | Every menu of the back office loads its views and its records for a manager. | PASS |
| QA-BACKOFFICE-02 | A field called "read" had replaced the ORM's read(): these lists crashed for staff. | PASS |
| QA-BACKOFFICE-03 | Who may do what in the back office; a portal person reaches no model at all. | PASS |
| QA-BACKOFFICE-04 | adm report hide and bring back | PASS |
| QA-BACKOFFICE-05 | A report that came in after the content was already hidden is as good as the others. | PASS |
| QA-BACKOFFICE-06 | Blocking an account ends its session, keeps the phone out and takes everything it posted down. | PASS |
| QA-BACKOFFICE-07 | adm verification | PASS |
| QA-BACKOFFICE-08 | The tick says "we checked this company": the name it was given for can't be swapped afterwards. | PASS |
| QA-BACKOFFICE-09 | adm broadcast only to people who agreed | PASS |
| QA-BACKOFFICE-10 | qa 34 video that was never uploaded | PASS |
| QA-BACKOFFICE-11 | A job posted without the company's name must not give the recruiter's own name away in the chat. | PASS |
| QA-BACKOFFICE-12 | qa 39 interview length makes sense | PASS |
| QA-BACKOFFICE-13 | qa 40 team invites have a daily limit | PASS |
| QA-BACKOFFICE-14 | cron all run | PASS |
| QA-BACKOFFICE-15 | Both sides delete their account: no candidate, video file, open job or live session is left. | PASS |
| QA-BACKOFFICE-16 | 10 more applicants and 10 more jobs may not multiply the queries of the busiest screens. | PASS |
| QA-HAPPY-01 | Employer invites, worker accepts, answers are skipped, round 2, booking, contact, hired, review. | PASS |
| QA-HAPPY-02 | turn down bring back and report chat | PASS |
| QA-HAPPY-03 | worker screens | PASS |
| QA-HAPPY-04 | employer screens | PASS |
| QA-HAPPY-05 | Paymob itself is replaced: no live gateway in tests. | PASS |
| QA-PAYWALL-01 | New, shortlisted, answering and answered: nothing in any response, for the whole team. | PASS |
| QA-PAYWALL-02 | contact only for the company that unlocked | PASS |
| QA-PAYWALL-03 | A candidate who pulls out takes the phone number along, also from the calendar. | PASS |
| QA-PAYWALL-04 | Inbox, push and message log of the company never carry the candidate's number. | PASS |
| QA-PAYWALL-05 | unlock charges once | PASS |
| QA-PAYWALL-06 | own applicants are free and failed swipe costs nothing | PASS |
| QA-PAYWALL-07 | limit is enforced | PASS |
| QA-PAYWALL-08 | undo gives the unlock back once | PASS |
| QA-PAYWALL-09 | QA-21: after a double tap one Undo takes the decision back. | PASS |
| QA-PAYWALL-10 | QA-16: once the phone number was shown, the unlock cannot be undone for a free one. | PASS |
| QA-PAYWALL-11 | QA-05: an undone swipe returns the extra shortlist it used, and a shortlist paid with an | PASS |
| QA-PAYWALL-12 | QA-15: reaching the limit in talent search opens the plans screen, like on the deck. | PASS |
| QA-REGRESSION-01 | A video hidden by moderation cannot be put back by its owner. | PASS |
| QA-REGRESSION-02 | A job taken down by moderation cannot be opened again by the employer. | PASS |
| QA-REGRESSION-03 | A "video" with a web page type would run as a page on the app's own address. | PASS |
| QA-REGRESSION-04 | SVG can carry scripts: it is never stored or sent back as a picture. | PASS |
| QA-REGRESSION-05 | A repeated "paid" message after the refund does not switch the plan on again. | PASS |
| QA-REGRESSION-06 | qa 06b wrong currency | PASS |
| QA-REGRESSION-07 | Renewals line up one after another; none of them overlaps another. | PASS |
| QA-REGRESSION-08 | Paymob repeats callbacks: one payment gives one plan. A wrong signature changes nothing. | PASS |
| QA-REGRESSION-09 | A phone code does not prove that an email address is yours. | PASS |
| QA-REGRESSION-10 | Nothing a candidate can read says who is behind a confidential job. | PASS |
| QA-REGRESSION-11 | Names are written as text, never as formulas, and any job title gives a file. | PASS |
| QA-REGRESSION-12 | The employer's Odoo address must be a public one, not our own network. | PASS |
| QA-REGRESSION-13 | After "delete my account" the person cannot be recognised anywhere. | PASS |
| QA-REGRESSION-14 | Counting up ids without signing in does not give candidates' faces. | PASS |
| QA-REGRESSION-15 | People who are not looking, have no Vesume or left JabJob are not shown and not charged for. | PASS |
| QA-REGRESSION-16 | The plan says how many people can use it (only where limits are on). | PASS |
| QA-REGRESSION-17 | Something that exists already is an ordinary message, not a server error. | PASS |
| QA-REGRESSION-18 | A time sent with an offset is stored as the same moment. | PASS |
| QA-REGRESSION-19 | stranger b | PASS |
| REPORT-01 | three people hide until reviewed | PASS |
| REPORT-02 | hide tells the candidate and block | PASS |
| REPORT-03 | job reports and limits | PASS |
| RICHER-01 | categories loaded and roles linked | PASS |
| RICHER-02 | rule prefill | PASS |
| RICHER-03 | talent filters | PASS |
| RICHER-04 | withdraw reason and scorecards | PASS |
| RICHER-05 | follow notifies on new job | PASS |
| RICHER-06 | verification gate | PASS |
| RICHER-07 | close expired and job card | PASS |
| RICHER-08 | publish with category only | PASS |
| RICHER-09 | candidate profile clip prefill and jobs | PASS |
| RICHER-10 | employer job card scorecards labels verification | PASS |
| SCREENING-01 | one sitting | PASS |
| SCREENING-02 | The guided flow is the same from the public link: Vesume, then the questions. | PASS |
| SCREENING-03 | public link without questions | PASS |
| SCREENING-04 | The answers are enough: someone without a Vesume applies, and the employer reviews and shortlists. | PASS |
| SCREENING-05 | Another employer finds the Vesume in Talent search, but not the answers or the application. | PASS |
| SCREENING-06 | employer cannot answer | PASS |
| SCREENING-07 | one tap apply then questions | PASS |
| SCREENING-08 | Question 1, "introduce yourself": the job gives the role; a job without one works too. | PASS |
| SCREENING-09 | employer sees link and unfinished | PASS |
| SCREENING-10 | closed job | PASS |
| SCRIPT-VOICE-01 | bounds follow pace | PASS |
| SCRIPT-VOICE-02 | basic polish removes fillers and fits | PASS |
| SCRIPT-VOICE-03 | claude clean up is kept when it stays natural | PASS |
| SCRIPT-VOICE-04 | claude output that inflates is dropped | PASS |
| SCRIPT-VOICE-05 | fit words arabic sentence end | PASS |
| SCRIPT-VOICE-06 | dictate off without key | PASS |
| SCRIPT-VOICE-07 | dictate returns text | PASS |
| SCRIPT-VOICE-08 | employer sees ai tidied script | PASS |
| SCRIPT-VOICE-09 | polish endpoint and limit | PASS |
| SESSIONS-01 | lifetime is 90 days | PASS |
| SESSIONS-02 | same session renewed after hours and weeks | PASS |
| SESSIONS-03 | sign out still ends the session | PASS |
| SESSIONS-04 | signed out is json not a login page | PASS |
| SESSIONS-05 | staff keep seven days | PASS |
| SESSIONS-06 | wrong codes are counted | PASS |
| SESSIONS-07 | first code works after send again | PASS |
| STORAGE-01 | presign matches aws reference | PASS |
| STORAGE-02 | presign reference signature | PASS |
| STORAGE-03 | media link signed and stable | PASS |
| STORAGE-04 | share links use the live app | PASS |
| STORAGE-05 | hints from script | PASS |
| STORAGE-06 | fillers and flags | PASS |
| STORAGE-07 | vtt | PASS |
| TINDER-01 | invite then apply is a match | PASS |
| TINDER-02 | invite undo and decline | PASS |
| TINDER-03 | star on applicant shortlists | PASS |
| TINDER-04 | super apply undo match and interested | PASS |
| TITLES-01 | all industries loaded with arabic | PASS |
| TITLES-02 | loader is idempotent | PASS |
| TITLES-03 | generic prompt and questions | PASS |
| VIRAL-01 | candidate brings candidate | PASS |
| VIRAL-02 | featured days stack | PASS |
| VIRAL-03 | employer brings employer and bonus unlocks | PASS |
| VIRAL-04 | colleague is not a referral | PASS |
| VIRAL-05 | first payment gives free month | PASS |
| VIRAL-06 | monthly cap | PASS |
| VIRAL-07 | vertical mp4 with end card | PASS |
| VIRAL-08 | share and hired card and referral | PASS |
| WORKFLOW-01 | publish without company papers waits instead of failing | PASS |
| WORKFLOW-02 | everyone who applied is in the deck | PASS |
| WORKFLOW-03 | editing questions keeps recorded answers | PASS |
| WORKFLOW-04 | steps do not go backwards | PASS |
| WORKFLOW-05 | left swipe message waits for undo | PASS |
| WORKFLOW-06 | undo is refused once the candidate moved on | PASS |
| WORKFLOW-07 | bring back | PASS |
| WORKFLOW-08 | withdraw then apply again | PASS |
| WORKFLOW-09 | turning down frees the interview | PASS |
| WORKFLOW-10 | deadline reminder then word to the employer | PASS |
| WORKFLOW-11 | full team closes the job and nobody is left waiting | PASS |
| WORKFLOW-12 | closed job can still be reviewed | PASS |
| WORKFLOW-13 | interview times run out | PASS |
| WORKFLOW-14 | confidential company stays hidden until the interview | PASS |

## Browser and race scripts

| ID | What is checked | Seen | Result |
|---|---|---|---|
| E2E-CAMERA | scripts/e2e-camera | OK | PASS |
| E2E-CV-INVITES | scripts/e2e-cv-invites | OK | PASS |
| E2E-LAUNCH | scripts/e2e-launch | All good | PASS |
| E2E-PLAYBACK | scripts/e2e-playback | screenshots in /tmp/e2e2/e2e-playback | PASS |
| E2E-SCREENING | scripts/e2e-screening | OK | PASS |
| E2E-SERVER-DOWN | scripts/e2e-server-down | All good | PASS |
| E2E-SIGNED-IN | scripts/e2e-signed-in | OK | PASS |
| E2E-SLIDES | scripts/e2e-slides | OK | PASS |
| E2E-WORKFLOW | scripts/e2e-workflow | OK | PASS |
| E2E | scripts/e2e | errors: [] | PASS |
| RACE-01 | 8 taps on one unlock charge once | usage=1 applications=1 statuses=[200, 200, 200, 200, 200, 200, 200, 200] | PASS |
| RACE-02 | 7 different unlocks at once stay within the plan (3) | usage=3 statuses=[200, 200, 200, 402, 402, 402, 402] | PASS |
| RACE-03 | one undo per unlock | usage=0 statuses=[200, 400, 400, 400, 400, 400] | PASS |
| RACE-04 | 8 taps on apply make one application | applications=1 statuses=[200, 200, 200, 200, 200, 200, 200, 200] | PASS |
| RACE-05 | one interview time, one candidate | slot holder=63 told booked={63} statuses=[200, 200, 200, 400, 400, 400] | PASS |
| RACE-06 | double sign-up makes one account | people=1 statuses=[200, 409, 409, 409, 409] | PASS |
| RACE-07 | 6 copies of one payment give one plan | plans=1 statuses=[200, 200, 200, 200, 200, 200] | PASS |
| NET-10 | no framing, no sniffing, compressed files | SAMEORIGIN gzip | PASS |
| NET-03 | offline: the screen says so | http://localhost:8080/me/applications | PASS |
| NET-04 | back online: it goes on without signing in again | http://localhost:8080/me/applications | PASS |
| NET-01 | jobs are on screen within 15 s on slow 3G, first visit | 8.4 s | PASS |
| NET-02 | and within 6 s on the next visit | 1.6 s | PASS |
| NET-08 | recording goes on after a call or another app | still recording=1 | PASS |
| NET-09 | a slow upload shows its progress and arrives | steps seen=68 state=uploaded | PASS |
| NET-05 | a broken upload is explained and the recording is still there |  | PASS |
| NET-06 | sending again works without recording again | published,draft | PASS |
| NET-07 | Back after publishing shows a working page | http://localhost:8080/me/vesume/new?role=1 | PASS |
| QA_PRESS-AR-CANDIDATE | scripts/qa_press-ar-candidate | OK | PASS |
| QA_PRESS-AR-EMPLOYER1 | scripts/qa_press-ar-employer1 | OK | PASS |
| QA_PRESS-AR-EMPLOYER2 | scripts/qa_press-ar-employer2 | OK | PASS |
| QA_PRESS-AR-VISITOR | scripts/qa_press-ar-visitor | OK | PASS |
| QA_PRESS-EN-CANDIDATE | scripts/qa_press-en-candidate | OK | PASS |
| QA_PRESS-EN-EMPLOYER | scripts/qa_press-en-employer | OK | PASS |
| QA_PRESS-EN-VISITOR | scripts/qa_press-en-visitor | OK | PASS |
| QA_SCREENS-CANDIDATE | scripts/qa_screens-candidate | OK | PASS |
| QA_SCREENS-EMPLOYER | scripts/qa_screens-employer | OK | PASS |
| QA_SCREENS-VISITOR | scripts/qa_screens-visitor | OK | PASS |
| SCREENS | scripts/qa_screens: every screen, two languages, three sizes, every control | 10 runs | PASS |
