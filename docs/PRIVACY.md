# Privacy (Egypt PDPL) in JabJob

Egypt's Personal Data Protection Law 151/2020 applies in full since the grace period of its executive
regulations (Decision 81 of 2025) ended on 31 Oct 2026. This is what the app does about it, and what staff do.

## Consent records (`jabjob.consent`)
- Sign-up asks for: Terms + Privacy (18+), video processing (candidates), processing by providers outside
  Egypt, and optional marketing. Each tick is one row with the exact words shown (EN or AR), policy
  version, time, IP and user agent. Rows cannot be edited or deleted by anyone (the retention job removes
  them 5 years after an account ends).
- `POLICY_VERSION` in `addons/jabjob/models/privacy.py`: bump it when the policy or a consent text changes
  materially. Everyone is then asked again (the app shows "Please review our privacy terms" before anything
  else). Accounts created before this change are asked on their next visit.
- Words live twice: `CONSENT_TEXTS` (server, the proof) and `consent_*` in `web/src/i18n.tsx` (screen).
  Keep them identical.
- Withdrawing video consent unpublishes the person's videos and blocks new recordings. Required consents
  cannot be withdrawn on their own: the person deletes the account instead.
- Broadcasts marked "Marketing message" (the default) go only to people who agreed to marketing.

## Rights in the app (Account, Privacy and your data)
- Download my data: one JSON file of everything held about the person (`GET /privacy/export`).
- Change consents; send a request (correct, stop/limit, complaint) that lands in Odoo.
- Delete account (existing flow), now also logged.

## Staff: Recruitment > JabJob > Privacy (PDPL) (Recruitment managers only)
- **Personal data requests**: every request, from the app or logged by hand when it comes by email or
  WhatsApp. Due date = received + `jabjob.privacy.response_days` working days (default 6, Fri/Sat off,
  public holidays not counted). Red rows are overdue. Mark done and write what was done in Notes.
- **Consent records**: read-only proof.

## Retention (daily cron "delete personal data past its retention period")
System parameters `jabjob.retention.<key>` (days) override the defaults:

| key | default | what |
|---|---|---|
| inactive_account_days | 730 | account unused this long is deleted; warned by WhatsApp/SMS 30 days before |
| reply_video_days | 365 | video answers deleted this long after the job closed |
| otp_days | 7 | sign-in codes and requesting IP |
| cv_invite_days | 90 | name and email of people invited from an employer's CVs (7 days when never sent) |
| message_log_days | 180 | copies of WhatsApp/SMS messages |
| event_days | 400 | analytics events |
| consent_after_account_days | 1825 | consent and request records after the account ends |

In-app notifications are already cleaned after 6 months. "Last used" (`jabjob_last_active`) is updated
at most once a day when the app loads; existing accounts start counting from the upgrade.

## Breach (72 hours)
1. Contain (rotate keys in deploy/.env, block the account or IP), note the time you learned of it.
2. Within 72 hours: notify the Personal Data Protection Center (what happened, data and people affected,
   measures taken). 3. Within 3 working days: tell the affected people (broadcast with "Marketing message"
   unticked, plus WhatsApp). 4. Log everything in Personal data requests as kind Complaint/other with notes.
