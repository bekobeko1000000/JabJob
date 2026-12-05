# JabJob MVP — "No CV" hiring

Candidates record short skill videos ("Vesumes") instead of sending a CV. Employers
describe a job in a chat, share a link, swipe through candidates (right to shortlist,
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

Front-end development without Docker for the web part:

```bash
cd web && npm install && npm run dev   # http://localhost:5173, proxies /api to ODOO_URL (default localhost:8069)
```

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

## Odoo side

Module `jabjob` depends on `hr_recruitment`, `portal` and `calendar`.

- Catalogue: `jabjob.role` (15 launch roles with prompts and default questions),
  `jabjob.skill`, `jabjob.language`, `jabjob.area` (Cairo and Dubai areas with coordinates).
- People: `jabjob.candidate` (portal user, tags, languages, area, availability, pay,
  casting attributes). Employers are companies with portal users.
- `jabjob.video` (Vesume or reply; storage key, transcript, captions, hints).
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
| Employer | `employer/jobs`, `employer/jobs/chat`, `employer/jobs/<id>` (+ `publish`, `close`, `deck`, `swipe`, `undo`, `applicants`, `questions/send`, `slots`, `round2`, `bulk/reject`), `employer/applicants/<id>/rate`, `.../decide` |
| Public | `public/jobs/<token>`, `public/card/<slug>` |

## Settings

Environment variables (see `docker-compose.yml` and `.env.example`):

| Variable | Meaning |
|---|---|
| `ANTHROPIC_API_KEY` | Turns on the Claude job-chat assistant and script tidy. Without it a rule-based assistant is used. |
| `JABJOB_CLAUDE_MODEL` | Default `claude-opus-5-5`. |
| `JABJOB_STT`, `JABJOB_STT_API_KEY` | Speech to text: `none`, `elevenlabs` or `openai`. Without it, captions come from the teleprompter script. |
| `JABJOB_STORAGE` | `s3` or `local` (Odoo attachments, for development). |
| `JABJOB_S3_ENDPOINT`, `JABJOB_S3_PUBLIC_URL`, `JABJOB_S3_BUCKET`, `JABJOB_S3_REGION`, `JABJOB_S3_ACCESS_KEY`, `JABJOB_S3_SECRET_KEY` | Object storage. Browsers upload and play directly with presigned URLs. |
| `JABJOB_OTP_DEBUG` | `1` shows sign-in codes on screen. Never in production. |

## AI scope

AI is used only for communication: transcripts, captions, skill-tag suggestions,
spoken-language and delivery hints, job-card drafting and script tidy. It never
judges faces, emotions, personality or appearance, and it never rejects anyone.
Gender, age and appearance filters exist only for jobs flagged as casting or
modelling, and only after a JabJob staff member approves the job.

## Tests

```bash
scripts/runtests.sh                      # Odoo unit, flow and HTTP tests (13)
python3 scripts/smoke.py 1234567         # S3 upload/playback smoke test against a running stack
NODE_PATH=$(npm root -g) node scripts/e2e.js   # full browser flow with Playwright and a fake camera
```

`e2e.js` writes screenshots to `/tmp/shots`. `BASE_URL` changes the web address.

### Building behind a TLS-intercepting proxy

If `pip` or `npm` fail with certificate errors during `docker build`, pass your CA as a
BuildKit secret: `docker build --secret id=ca,src=/path/to/ca.crt ...`. Both Dockerfiles use it when present.

## Not done yet

- Real SMS or WhatsApp gateway for sign-in codes and notifications (an outbox and a `log` gateway exist).
- Live speech to text and the Claude assistant were not tested against the real APIs (no keys in the build environment); offline fallbacks are tested.
- Video transcoding and thumbnails (videos play as recorded, WebM or MP4).
- Payments and plans; connector to employers' own Odoo; mobile apps.
- The 15 launch role templates and the area list need business review.
