# Live video interviews

Round 2 video slots (and the "Video interview" button on any shortlisted, answered or round 2
candidate) open a JabJob interview room instead of an outside Jitsi link.

## How it works

| Step | Interviewer | Candidate |
|---|---|---|
| Before | AI writes 8 questions from the job, the profile, the Vesume and video answers. Edit, delete, add your own. Send the link by WhatsApp or share it. | Gets a link (`/i/<token>`) by WhatsApp and in the app. No account, no install. Camera check and a recording notice they must agree to. |
| During | Peer-to-peer call, recorded on the interviewer's side only (both people, one file). Live transcript, AI notes, follow-up questions and "worth checking" flags. Tick questions, rate each answer, quick notes. | A plain call. No AI, no notes, nothing saved on the phone. |
| After | AI summary: evaluation on communication, skills, experience and fit with quotes as evidence, strengths, things to check, answers, next steps. The interviewer gives their own scorecard. | "Thank you" page. |
| Manager | "Send to manager": team members (bell, push, email) or any email. One private link (`/r/interview/<token>`, 30 days, printable as PDF) with the profile instead of a CV, Vesume, recording, transcript, summary and team scores. | |

AI rules (same as the rest of JabJob): only what was said, against the job. No faces, emotions,
accents as origin, age, gender, religion or looks. Hints with evidence, never a decision.

## Security and privacy

* Video and sound go straight between the two browsers, encrypted by WebRTC (DTLS-SRTP). The
  server only relays connection messages. A TURN relay forwards still-encrypted packets when a
  direct path is blocked.
* The join link is a random 24-character token; it closes when the interview ends.
* The candidate's agreement to the recording is stored with time and IP (`consent_at`).
* Recordings follow the reply-video retention rule (deleted a year after the job closed) and
  interviews are in the candidate's "Download my data" export.

## Server settings (deploy/.env)

* `JABJOB_TURN_CF_KEY_ID` + `JABJOB_TURN_CF_KEY_TOKEN`: Cloudflare TURN key (dashboard >
  Realtime > TURN Server > Create). Strongly recommended: without TURN some mobile networks
  cannot connect. Or own coturn: `JABJOB_TURN_URLS` + `JABJOB_TURN_SECRET`.
* `JABJOB_STT=elevenlabs` + `JABJOB_STT_API_KEY`: live transcript. Without it the summary is made
  from the interviewer's ticks, ratings and notes only.
* `ANTHROPIC_API_KEY`: AI questions, live notes and summary. Without it simple built-in rules.
* `JABJOB_INTERVIEW_ROOMS=0`: go back to Jitsi links.
