# JabJob inventory (from the code)

Endpoints, screens and workflows with their test cases are in [TRACEABILITY.md](TRACEABILITY.md).

## Modules

| Module | Code | What it does |
|---|---|---|
| Sign-in and accounts | `controllers/auth.py`, `models/otp.py`, `models/ir_http.py`, `models/res_users.py` | Phone code, sessions, language, account deletion |
| Worker | `controllers/candidate*.py`, `models/candidate*.py` | Profile, applications, saved jobs, alerts, portfolio |
| Video | `models/video.py`, `services/{storage,media,share_video}.py`, `cdn/` | Recording, upload, compression, playback links, share videos |
| Public | `controllers/public.py`, `web/site` | Job search, job links, skill card, company page, photos |
| Employer | `controllers/employer*.py`, `models/{hr_job,hr_applicant,swipe,slot,team}.py` | Jobs, deck, pipeline, interview times, team, company page |
| Talent | `controllers/{talent,tinder}.py` | Talent search, invitations, matches, super apply |
| Billing | `controllers/billing.py`, `models/billing.py`, `services/paymob.py` | Plans, limits, checkout, callback, receipts, boost |
| Interviews | `controllers/interview.py`, `services/interview_ai.py` | Live video room, questions, notes, report |
| CV invitations | `controllers/cv_invite.py`, `services/cv.py` | Read CVs, email the video interview |
| Messages | `controllers/{chat,inbox,push}.py`, `services/{messaging,email,push,texts}.py` | Chat, bell, WhatsApp, SMS, email, push |
| Growth | `controllers/{growth,viral}.py` | Referrals, reviews, broadcast |
| Privacy | `controllers/privacy.py`, `models/privacy.py` | Consents, data export, requests, retention |
| Closing | `controllers/closing.py` | Offers, question sets, Excel export, Odoo push, email sign-in |
| Moderation | `models/report.py` | Reports, hiding, blocking |
| Back office | `views/` | Odoo screens for JabJob staff |
| Web app | `web/src` | 46 screens, English and Arabic |
| Phone apps | `web/ios`, `web/android` | Shell around the web app |

Integrations: Paymob, WaPilot, Meta, Twilio, SMS Misr, Firebase, Apple push, SMTP, S3 or R2 storage, Claude API,
speech to text, customers' Odoo servers, Jitsi links. All were replaced by local stand-ins in the tests.

Scheduled jobs (13): retry messages, compress videos, make share videos, count KPIs, clean the bell, question deadlines,
interview reminders, end stale interviews, job alerts, broadcasts, close expired jobs, retention, CV invitations.

## Roles

| | Visitor | Worker | Viewer | Recruiter | Owner | Staff |
|---|---|---|---|---|---|---|
| Browse jobs, company pages, shared skill cards | yes | yes | yes | yes | yes | yes |
| Apply, record, chat as a worker | no | own only | no | no | no | no |
| See applicants and answers of the company | no | no | yes | yes | yes | yes |
| Post jobs, swipe, invite, decide | no | no | no | yes | yes | yes |
| Team, plan, payments | no | no | no | no | yes | yes |
| Worker's phone number | no | own | from round 2 | from round 2 | from round 2 | yes |
| Moderate, verify companies, broadcast | no | no | no | no | no | yes |
| Change a payment, see consents | no | no | no | no | no | managers only |

## Lifecycles

- **Job**: draft, pending (company not verified yet), published, closed. Closed can be published again unless staff took
  it down. Published closes by hand, at its closing date, when the team is full, or after reports. There is no pause.
- **Application**: sent, shortlisted, answer questions, answers sent, round 2, offer, hired. Side exits: not this time (can be
  brought back), declined the offer, withdrawn (can apply again).
- **Video**: draft, uploaded, published, hidden (moderation), deleted. Compression beside it: pending, done, failed, skipped.
- **Unlock** (a swipe to the right on someone who did not apply): made, or undone until round 2. Counted for 30 days.
- **Payment**: pending, paid, failed, refunded. A refund ends the plan it paid for.
- **Plan**: one period after another; another plan starts at once and ends the current one.
- **Company verification**: none, pending, verified or rejected. Staff can take it back.
- **Interview room**: ready, live, ended, cancelled. **CV invitation**: to check, sending, sent, not sent, stopped.
- **Report**: to review, content hidden, dismissed. **Job invitation**: waiting, applied, declined.
