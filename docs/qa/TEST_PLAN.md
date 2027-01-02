# Test plan

Each workflow, endpoint and screen is tied to its cases in [TRACEABILITY.md](TRACEABILITY.md), which
`scripts/qa_matrix.py` builds from the code and the run logs.

| Group | Type | Priority | What it proves | Where |
|---|---|---|---|---|
| QA-ACCESS | API, every endpoint | P1 | Signed out, expired session, wrong side, other company's ids, viewer, recruiter, missing header, 11 kinds of broken values, not JSON | `tests/test_qa_access.py` |
| QA-PAYWALL | API, raw answers | P1 | No phone or email in any answer before round 2; one charge per unlock; limits; undo; other companies | `tests/test_qa_paywall.py` |
| RACE | Live server, simultaneous requests | P1 | One charge, limits hold, one booking, one account, one plan per payment | `scripts/qa_concurrency.py` |
| QA-HAPPY | API | P1 | The full loop both ways, and success on endpoints no other case covers | `tests/test_qa_happy.py` |
| QA-REGRESSION | API and model | P1 | One case per server defect | `tests/test_qa_regression.py` |
| QA-BACKOFFICE | Model and API | P1 | Staff screens, rights, moderation, scheduled jobs, orphans, query counts | `tests/test_qa_backoffice.py` |
| Other groups | API and model | P1 to P3 | The product's own tests | `tests/test_*.py` |
| E2E | Browser, phone size | P1 | 10 journeys with a fake camera | `scripts/e2e*.js` |
| SCREENS | Browser | P1 | Every screen, English and Arabic, 320/360/1280 px: scripts running, sideways scroll, untranslated keys, unnamed controls, blank or endless loading, every control pressed | `scripts/qa_screens.js` |
| NET | Browser, throttled | P1 | Slow 3G, offline and back, broken and slow upload, background, double taps, Back | `scripts/qa_network.js` |
| Messages | Static | P2 | Every message the server shows has Arabic | `scripts/qa_messages.py` |

Broken values sent to every endpoint: text for a number, huge, negative, object, mixed list, null, 5,000 characters,
true, infinity, a NUL character, SQL.
