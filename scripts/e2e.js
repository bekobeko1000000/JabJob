const { chromium, devices } = require('playwright');
// MOBILE=1 runs every page as a phone (Pixel 7: 412x915, touch, mobile user agent).
// MOBILE=iphone uses a 6.7-inch iPhone screen (430x932 at 3x = 1290x2796, the App Store screenshot size).
const IPHONE = { ...devices['iPhone 15 Pro Max'], viewport: { width: 430, height: 932 }, deviceScaleFactor: 3 };
const PHONE = process.env.MOBILE ? (process.env.MOBILE === 'iphone' ? IPHONE : devices['Pixel 7']) : null;
const SHOTS = process.env.SHOTS || '/tmp/shots';
const BASE = process.env.BASE_URL || 'http://localhost:8080';
const sfx = String(Date.now()).slice(-6);
const shot = async (p, n) => {
  // Report anything wider than the screen: on a phone that zooms the whole page out.
  const wide = await p.evaluate(() => {
    const w = Math.min(document.documentElement.clientWidth, screen.width);
    if (document.documentElement.scrollWidth <= w + 1) return null;
    const out = (e) => { const r = e.getBoundingClientRect(); return r.right > w + 1 || r.left < -1; };
    const leaves = [...document.querySelectorAll('body *')].filter((e) => out(e) && ![...e.children].some(out));
    if (leaves.length) return leaves.slice(0, 5).map((e) => `${e.tagName}.${e.className} ${(e.textContent || '').slice(0, 30)} ${Math.round(e.getBoundingClientRect().left)}..${Math.round(e.getBoundingClientRect().right)}px`);
    return [...document.querySelectorAll('body *')].filter((e) => e.getBoundingClientRect().right > w + 1)
      .filter((e) => ![...e.children].some((c) => c.getBoundingClientRect().right > w + 1)).slice(0, 5).map((e) => `${e.tagName}.${e.className} ${(e.textContent || '').slice(0, 30)} ${Math.round(e.getBoundingClientRect().right)}px`);
  });
  if (wide) (global.__errs || []).push(`overflow on ${n}: ${wide.join(', ')}`);
  if (process.env.DEBUG_SIZES) console.log(n, await p.evaluate(() => [innerWidth, document.documentElement.clientWidth, document.documentElement.scrollWidth, screen.width, visualViewport.scale]));
  return p.screenshot({ path: `${SHOTS}/${n}.png` });
};

async function login(page, role, phone, name, company) {
  await page.goto(`${BASE}/login?as=${role}`);
  await page.fill('input[type=tel]', phone);
  await page.click('button:has-text("Send code")');
  // The server shows codes for test numbers (JABJOB_OTP_DEBUG / _TEST_PHONES): the app then
  // signs in without the code screen.
  await page.waitForSelector('text=Create account');
  await page.fill('label:has-text("Your name") input', name);
  if (company) await page.fill('label:has-text("Company name") input', company);
  // PDPL consents: tick every required box (the optional marketing one stays off)
  for (const box of await page.locator('.consent-check input[required]').all()) await box.check();
  await page.click('button:has-text("Create account")');
}

async function record(page, seconds) {
  await page.click('button.shutter:not([disabled])');
  await page.waitForSelector('.shutter.on', { timeout: 10000 });
  await page.waitForTimeout(seconds * 1000);
  await page.click('button.shutter.on');
  await page.waitForSelector('.cam-review-actions .btn.lime');
}

(async () => {
  // HOST_MAP="*.jabjobs.com 127.0.0.1" tests a production-style setup on this machine.
  const hostMap = process.env.HOST_MAP ? [`--host-resolver-rules=MAP ${process.env.HOST_MAP}`, '--no-proxy-server'] : [];
  const browser = await chromium.launch({ args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', ...hostMap] });
  const errors = []; global.__errs = errors;
  const mk = async () => {
    const base = { permissions: ['camera', 'microphone'], ignoreHTTPSErrors: !!process.env.INSECURE };
    const ctx = await browser.newContext(PHONE ? { ...PHONE, ...base } : { viewport: { width: 420, height: 860 }, ...base });
    const p = await ctx.newPage();
    (global.__pages = global.__pages || []).push(p);
    p.on('pageerror', (e) => errors.push('pageerror ' + e.message));
    p.on('console', (m) => m.type() === 'error' && errors.push('console ' + m.text()));
    return p;
  };

  // Candidate: sign up, tags, Vesume with teleprompter
  const cand = await mk();
  await login(cand, 'candidate', '+97155' + sfx + '1', 'Sara Test');
  await cand.waitForURL(/\/me\/profile/);
  await cand.click('.picker-field[data-name="roles"]');
  await cand.waitForSelector('.picker-search input');
  await cand.waitForTimeout(400);
  await shot(cand, '00a-title-picker');
  await cand.fill('.picker-search input', 'recep');
  await shot(cand, '00b-title-search');
  await cand.click('.picker-row:has-text("Front desk receptionist")');
  await cand.fill('.picker-search input', 'محاسب');
  await shot(cand, '00c-title-search-arabic');
  await cand.fill('.picker-search input', '');
  await cand.click('.picker-foot button');
  await cand.click('.chip:text-is("Front desk")');
  await cand.locator('.lang-row', { hasText: 'English' }).locator('.chip:has-text("Fluent")').click();
  await cand.locator('label:has-text("Area") select').selectOption({ label: 'Dubai Marina, Dubai' });
  await cand.locator('label:has-text("Availability") select').selectOption('full_time');
  await shot(cand, '01-candidate-tags');
  await cand.click('button:has-text("Next")');
  await cand.waitForURL(/vesume\/new/);
  await cand.fill('textarea', 'Hello, my name is Sara. I have worked at the front desk of a Dubai Marina hotel for three years. I handle check-in, reservations in Opera and guest complaints with a smile. I speak fluent English and Arabic.');
  await shot(cand, '02-vesume-script');
  await cand.click('button:has-text("Next")');
  await cand.waitForSelector('.cam-prompt');
  await shot(cand, '03a-vesume-camera');
  await cand.click('button.shutter:not([disabled])');
  await cand.waitForSelector('.shutter.on');
  await cand.waitForTimeout(2500);
  await shot(cand, '03-vesume-recording-teleprompter');
  await cand.waitForTimeout(1000);
  await cand.click('button.shutter.on');
  await cand.waitForSelector('button:has-text("Use this take")');
  await cand.click('button:has-text("Retake")');
  await record(cand, 4);
  await cand.click('button:has-text("Use this take")');
  await cand.waitForSelector('button:has-text("Publish Vesume")', { timeout: 30000 });
  await shot(cand, '04-vesume-review');
  await cand.click('button:has-text("Publish Vesume")');
  await cand.waitForURL(`${BASE}/me/vesumes`);
  await cand.waitForSelector('.tag.good');
  await cand.waitForSelector('.main-badge');
  await shot(cand, '05-candidate-vesumes');
  // Share the Vesume as a vertical video (TikTok, Reels, WhatsApp Status)
  await cand.click('.share-video-btn');
  await cand.waitForSelector('.share-caption');
  await shot(cand, '41a-share-video-making');
  await cand.waitForSelector('video.share-preview', { timeout: 180000 });
  await cand.waitForTimeout(800);
  await shot(cand, '41-share-video-sheet');
  if (!(await cand.textContent('.share-caption p')).includes('?ref=')) throw new Error('share caption has no referral link');
  await cand.click('.sheet-head .icon-btn');
  await cand.goto(`${BASE}/me`);
  await cand.waitForSelector('.home-rich .week-strip');
  await cand.screenshot({ path: `${SHOTS}/05a-candidate-home-full.png`, fullPage: true });
  await shot(cand, '05-candidate-home');
  // Job alert
  await cand.goto(`${BASE}/me/alerts`);
  await cand.fill('input[placeholder*="Keywords"]', 'reception');
  await cand.click('button:has-text("Create alert")');
  await cand.waitForSelector('.list-row:has-text("reception")');

  // Employer: describe the job, check its slides, publish, share kit, swipe
  const emp = await mk();
  if (!PHONE) await emp.setViewportSize({ width: 1200, height: 860 });
  await login(emp, 'employer', '+97156' + sfx + '2', 'Rana Test', 'Marina Hotel Test');
  await emp.waitForURL(`${BASE}/employer`);
  await emp.waitForSelector('.dashboard .week-strip');
  await emp.click('main a.job-tile.add');
  await emp.fill('.slides-page.start textarea', 'I need 3 receptionists for our Dubai Marina hotel, fluent English, start next month. Full time shifts, 9,000 to 11,000 AED per month');
  await emp.click('button:has-text("Make my slides")');
  await emp.waitForSelector('.slide-track');
  await shot(emp, '06-employer-job-slides');
  await emp.locator('.slide-dots button').last().click();
  await emp.click('button:has-text("Publish job")');
  await emp.waitForSelector('text=Share kit');
  await shot(emp, '07-employer-job-share-kit');
  const shareLink = await emp.inputValue('.share-kit input');

  // Candidate finds the job in the app's Jobs tab and applies with one tap
  await cand.goto(`${BASE}/jobs`);
  await cand.fill('input.search', 'Marina Hotel Test');
  await cand.waitForSelector('.job-card:has-text("Marina Hotel Test")');
  await cand.click('.job-card:has-text("Marina Hotel Test") .heart');
  await cand.waitForSelector('.job-card:has-text("Marina Hotel Test") .heart.on');
  await shot(cand, '05b-candidate-find-jobs');
  await cand.click('.segmented button:has-text("Swipe")');
  await cand.waitForSelector('.job-swipe-card');
  await shot(cand, '05c-candidate-jobs-swipe');
  await cand.click('.segmented button:has-text("Saved")');
  await cand.waitForSelector('.job-card:has-text("Marina Hotel Test")');
  await cand.click('.job-card:has-text("Marina Hotel Test")');
  await cand.waitForSelector('button:has-text("Start the video interview")');
  // A swipe in the app stays a one-tap apply: the employer sends the questions later
  await cand.goto(`${BASE}/jobs`);
  await cand.fill('input.search', 'Marina Hotel Test');
  await cand.waitForSelector('.job-card:has-text("Marina Hotel Test")');
  await cand.click('.segmented button:has-text("Swipe")');
  await cand.click('.job-swipe .round.yes');
  await cand.waitForSelector('.undo-bar');
  {
    // employer home with someone waiting: the next-up card stack
    const back = emp.url();
    await emp.goto(`${BASE}/employer`);
    await emp.waitForSelector('.next-stack');
    await emp.waitForTimeout(500);
    await shot(emp, '20a-employer-home-next-up');
    await emp.screenshot({ path: `${SHOTS}/20b-employer-home-full.png`, fullPage: true });
    await emp.goto(back);
  }
  await emp.click('a:has-text("Review candidates")');
  await emp.waitForSelector('.swipe-card.top');
  if (!PHONE) await emp.setViewportSize({ width: 480, height: 900 });
  await emp.waitForTimeout(800);
  // first visit: a one-time card explains the gestures
  await emp.waitForSelector('.deck-help');
  await shot(emp, '08a-employer-deck-help');
  await emp.click('.deck-help button:has-text("Got it")');
  await shot(emp, '08-employer-swipe-deck');
  await emp.click('button[aria-label="Filters"]');
  await emp.waitForSelector('.sheet .deck-filter-list');
  await emp.waitForTimeout(400);
  await shot(emp, '08b-employer-deck-filters');
  await emp.click('.sheet-foot .btn.primary');
  const topName = await emp.textContent('.swipe-card.top .card-info strong');
  // swipe until Sara is on top: left on others, right on Sara
  for (let i = 0; i < 20; i++) {
    const name = await emp.textContent('.swipe-card.top .card-info strong').catch(() => null);
    if (!name) break;
    if (name === 'Sara Test') { await emp.click('.round.yes'); break; }
    await emp.click('.round.no');
    await emp.waitForTimeout(400);
  }
  // Sara applied and the employer said yes: it's a match
  await emp.waitForSelector('.match-screen');
  await emp.waitForTimeout(500);
  await shot(emp, '08c-employer-its-a-match');
  await emp.click('.match-screen button:has-text("Send video questions")');
  await emp.waitForSelector('.applicant');
  await emp.click('button:has-text("Send video questions")');
  await emp.waitForSelector('text=Questions sent');

  // Candidate sees the match once on Home, then "Interested in you"
  await cand.goto(`${BASE}/me`);
  await cand.waitForSelector('.match-screen');
  await cand.waitForTimeout(500);
  await shot(cand, '08d-candidate-its-a-match');
  await cand.click('.match-screen button:has-text("Keep looking")');
  await cand.click('.interested-tile');
  await cand.waitForSelector('.interested .segmented');
  await cand.click('.interested .segmented button:has-text("Matches")');
  await cand.waitForSelector('.interested .list-row');
  await shot(cand, '08e-candidate-interested');

  // Candidate answers 3 questions with retakes
  await cand.goto(`${BASE}/me/applications`);
  await cand.click('a.btn:has-text("Answer questions")');
  for (let q = 0; q < 3; q++) {
    await cand.waitForSelector(`.camfull:has-text("${q + 1}/4") .cam-question`);
    if (q === 0) await shot(cand, '09-video-reply-question');
    await record(cand, 2);
    await cand.click('.cam-review-actions button:has-text("Next")');
  }
  await cand.waitForSelector('button:has-text("Send answers")', { timeout: 30000 });
  await cand.click('button:has-text("Send answers")');
  await cand.click('.interview-sent a.btn');
  await cand.waitForSelector('.s-answers_sent');

  // Employer: compare, rate, slot, round 2
  if (!PHONE) await emp.setViewportSize({ width: 1200, height: 900 });
  await emp.goto(emp.url().replace(/\/shortlist.*/, ''));
  const jobPathSaved = new URL(emp.url()).pathname;
  await emp.click('.segmented button:has-text("Interview times")');
  await emp.fill('.slot-form input[type=datetime-local]', new Date(Date.now() + 3 * 864e5).toISOString().slice(0, 16));
  await emp.fill('.slot-form input[placeholder]', 'Hotel lobby, Dubai Marina');
  await emp.click('button:has-text("Add slot")');
  await emp.waitForSelector('.card:has-text("Round 2 slots") .row.between');
  await emp.click('a:has-text("Shortlist")');
  await emp.click('.tab:has-text("Compare answers")');
  await emp.waitForSelector('.answers .answer');
  await emp.click('.stars button >> nth=4');
  await shot(emp, '10-employer-compare-answers');
  await emp.click('button:has-text("Invite to round 2")');
  await emp.waitForSelector('text=Invited to round 2');

  // Candidate books the slot
  await cand.goto(`${BASE}/me/applications`);
  await cand.click('.slots button');
  await cand.waitForSelector('text=Booked');
  await shot(cand, '11-candidate-round2-booked');

  // Chat: the employer writes from the shortlist, the candidate answers from Messages
  await emp.reload();
  await emp.click('.tab:has-text("Round 2")');
  await emp.click('.applicant a[aria-label="Message"]');
  await emp.waitForSelector('.chat-compose');
  await emp.click('.quick-replies .chip >> nth=1');
  await emp.waitForSelector('.bubble.mine:not(.pending)');
  await cand.goto(`${BASE}/messages`);
  await cand.waitForSelector('.chat-row.unread');
  await shot(cand, '16-candidate-messages');
  await cand.click('.chat-row');
  await cand.waitForSelector('.bubble.theirs');
  await cand.fill('.compose-row textarea', 'Next Sunday works for me. Thank you!');
  await cand.click('.send-btn');
  await cand.waitForSelector('.bubble.mine:not(.pending)');
  await shot(cand, '17-candidate-chat');
  await emp.waitForSelector('.bubble.theirs', { timeout: 15000 });
  await shot(emp, '18-employer-chat');
  // Store rule (Apple 1.2): either side can block a conversation and report the other person
  await cand.click('.chat-head button[aria-label="More"]');
  await cand.click('.chat-menu button:has-text("Block this conversation")');
  await cand.waitForSelector('.chat-closed:has-text("You blocked")');
  await shot(cand, '17b-candidate-chat-blocked');
  await cand.click('.chat-head button[aria-label="More"]');
  await cand.click('.chat-menu button:has-text("Unblock")');
  await cand.waitForSelector('.chat-compose');
  await emp.goto(`${BASE}/employer/calendar`);
  await emp.waitForSelector('.cal-row:has-text("Sara Test")');
  await shot(emp, '19-employer-calendar');
  const ics = await emp.evaluate(async () => (await fetch(document.querySelector('a[href*="/ics"]').href, { credentials: 'include' })).text());
  if (!ics.includes('BEGIN:VEVENT')) throw new Error('calendar file broken');
  await emp.goto(`${BASE}${jobPathSaved}/shortlist`);

  // Employer hires
  await emp.click('.tab:has-text("Round 2")');
  await emp.waitForSelector('.applicant:has-text("Hotel lobby")');
  // Employer sends a job offer; the candidate accepts it and is hired
  await emp.click('.applicant button.btn.primary:has-text("Make offer")');
  await emp.waitForSelector('.sheet:has-text("Offer to")');
  await emp.waitForTimeout(400);
  await emp.fill('.sheet input[type="number"]', '10500');
  await emp.fill('.sheet input[type="date"]', '2027-01-10');
  await emp.locator('.sheet label:has-text("Where") input').fill('Marina Hotel, staff entrance');
  await shot(emp, '11b-employer-offer-sheet');
  await emp.click('.sheet button:has-text("Send offer")');
  await emp.waitForSelector('.applicant:has-text("Waiting for their answer")');
  await shot(emp, '11c-employer-offer-sent');
  await cand.goto(`${BASE}/me/applications`);
  await cand.click('.app-card-head:has-text("Marina Hotel Test")');
  await cand.waitForSelector('.offer-card');
  await shot(cand, '11d-candidate-offer');
  await cand.click('.offer-card button:has-text("Accept offer")');
  await cand.waitForSelector('text=Congratulations');
  await cand.goto(`${BASE}/me/applications`);
  await cand.waitForSelector('.s-hired');
  await shot(cand, '12-candidate-hired');
  await cand.click('.app-card-head:has-text("Marina Hotel Test")');
  await cand.waitForSelector('.timeline .tl-done:has-text("Hired")');
  await cand.click('.big-stars button:nth-child(5)');
  await cand.fill('.rate-card textarea', 'Friendly team and a clear interview.');
  await cand.click('.rate-card button:has-text("Send rating")');
  await cand.waitForSelector('.rate-card button:has-text("Change my rating")');
  await shot(cand, '12b-candidate-timeline');
  await cand.waitForSelector('img.hired-preview');
  await cand.locator('.hired-share').scrollIntoViewIfNeeded();
  await shot(cand, '42-candidate-hired-card');
  await cand.screenshot({ path: `${SHOTS}/42a-hired-card-image.png`, clip: await cand.locator('img.hired-preview').boundingBox() });
  await cand.goto(`${BASE}/invite`);
  await cand.waitForSelector('.ref-card code');
  if (!(await cand.textContent('.ref-card code')).includes('?ref=')) throw new Error('referral link missing');
  await shot(cand, '12d-candidate-invite-friends');
  await cand.waitForSelector('.ref-rewards li');
  await cand.locator('.ref-rewards').scrollIntoViewIfNeeded();
  await shot(cand, '43-candidate-referral-rewards');
  // Profile with portfolio (link item)
  await cand.goto(`${BASE}/me/profile`);
  await cand.waitForSelector('.profile-card');
  await cand.fill('.headline-input', 'Fluent English receptionist');
  await cand.click('.portfolio-add button:has-text("Link")');
  await cand.fill('.portfolio-form input[placeholder*="My Instagram"]', 'My showreel');
  await cand.fill('.portfolio-form input[type="url"]', 'https://example.com/reel');
  await cand.click('.portfolio-form button.primary');
  await cand.waitForSelector('.portfolio-item:has-text("My showreel")');
  await shot(cand, '12c-candidate-profile');

  // Employer: dashboard, pipeline board, company page, public page, team invite
  await emp.goto(`${BASE}/employer`);
  await emp.waitForSelector('.dashboard .week-strip');
  // Sara is hired, so the interview time she had booked is free again
  if (await emp.locator('.list-row:has-text("Sara Test")').count()) throw new Error('hired, but the interview is still planned');
  await shot(emp, '20-employer-dashboard');
  await emp.goto(`${BASE}${jobPathSaved}/pipeline`);
  await emp.click('.pipe-tabs .chip:has-text("Hired")');
  await emp.waitForSelector('.board-col.shown .board-card');
  await shot(emp, '21-employer-pipeline');
  await emp.goto(`${BASE}/employer/company`);
  await emp.fill('textarea', 'A 5-star hotel in Dubai Marina. We train every new receptionist for two weeks.');
  await emp.fill('input[placeholder="e.g. Hotels"]', 'Hotels');
  await emp.click('.form-card button.primary');
  await emp.waitForSelector('.toast:has-text("Saved")');
  await shot(emp, '22-employer-company');
  await emp.click('a.list-row:has-text("View public page")');
  await emp.waitForSelector('.company-head:has-text("Marina Hotel Test")');
  await emp.waitForSelector('.company-page .job-card');
  await shot(emp, '23-public-company-page');
  await emp.goto(`${BASE}/employer/team`);
  await emp.fill('input[type="tel"]', '+97150' + sfx + '9');
  await emp.click('button:has-text("Send invite")');
  await emp.waitForSelector('.team-row.pending');
  await shot(emp, '24-employer-team');
  // Talent search: swipe through Vesumes, keep one, see it under Saved
  await emp.goto(`${BASE}/employer/talent`);
  await emp.waitForSelector('.swipe-card.top');
  await emp.waitForTimeout(800);
  await shot(emp, '25-employer-talent-swipe');
  await emp.click('.deck-actions .round.yes');
  await emp.waitForSelector('.toast:has-text("Saved")');
  await emp.click('.segmented button:has-text("Saved")');
  await emp.waitForSelector('.list-card .rec-row');
  await shot(emp, '26-employer-talent-saved');

  // VIDEO_CHECK=1: the server compressed the Vesume to MP4, the app shows its thumbnail and it plays.
  if (process.env.VIDEO_CHECK) {
    let ok = false;
    for (let i = 0; i < 24 && !ok; i++) {
      await cand.goto(`${BASE}/me/vesumes`);
      await cand.waitForSelector('.player video');
      ok = !!(await cand.getAttribute('.player video', 'poster'));
      if (!ok) await cand.waitForTimeout(5000);
    }
    if (!ok) throw new Error('Vesume was not compressed within 2 minutes (no thumbnail)');
    const info = await cand.evaluate(async () => {
      const v = document.querySelector('.player video');
      const img = new Image(); img.src = v.poster;
      await img.decode();
      await new Promise((r) => (v.readyState >= 1 ? r() : v.addEventListener('loadedmetadata', r, { once: true })));
      return { src: v.currentSrc, w: v.videoWidth, h: v.videoHeight, thumbW: img.naturalWidth };
    });
    if (!/\.mp4|\/stream/.test(info.src) || !info.h || info.h > 720 || !info.thumbW) throw new Error('bad video ' + JSON.stringify({ ...info, src: info.src.split('?')[0] }));
    await shot(cand, '14-candidate-home-thumbnail');
    console.log('video check:', JSON.stringify(info));
  }

  // Employer plan page: current plan, usage and the plans to buy
  await emp.goto(`${BASE}/employer/plan`);
  await emp.waitForSelector('.plans .plan:has-text("Basic")');
  await emp.click('.segmented button:nth-child(2)');
  await shot(emp, '15-employer-plan');

  // Account page and the privacy policy (store requirements)
  await cand.goto(`${BASE}/account`);
  await cand.waitForSelector('button:has-text("Delete account")');
  await cand.click('a:has-text("Privacy policy")');
  await cand.waitForSelector('h2:has-text("Privacy policy")');

  // An employer deletes the account: from the privacy page to the two buttons, no typing
  const leaver = await mk();
  const send = (path, data) => leaver.context().request.post(`${BASE}/api/jabjob${path}`, { data, headers: { 'X-JabJob': '1' } });
  const leaverPhone = '+2011' + String(Date.now()).slice(-8);
  const { debug_code: leaverCode } = await (await send('/auth/otp/request', { phone: leaverPhone })).json();
  await send('/auth/otp/verify', { phone: leaverPhone, code: leaverCode, role: 'employer', name: 'Leaver', company_name: 'Gone Co', consents: { terms: true, transfer: true } });
  await leaver.goto(`${BASE}/account/privacy`);
  await leaver.click('a.btn.danger');
  await leaver.waitForFunction(() => document.querySelector('#delete')?.getBoundingClientRect().bottom < innerHeight);
  await leaver.click('#delete .btn.danger');
  await leaver.click('#delete .btn.danger:has-text("Yes")');
  await leaver.waitForURL(`${BASE}/`);
  if ((await (await leaver.context().request.get(`${BASE}/api/jabjob/me`)).json()).user) throw new Error('still signed in after deleting the account');
  await leaver.context().close();

  // Public job link page
  const anon = await mk();
  await anon.goto(shareLink);
  await anon.waitForSelector('text=Start the video interview');
  await shot(anon, '13-public-job-link');
  // Reporting a job sends it to the moderation queue
  await anon.click('button.report-link');
  await anon.selectOption('.report-box select', 'fake');
  await anon.click('.report-box button.danger');
  await anon.waitForSelector('.report-done');

  // Richer data (Wuzzuf-level): career interests, work history, education, proof clip, filters,
  // job details, labels and scorecards, verification, following a company.
  const jobPathR = jobPathSaved.match(/\/employer\/jobs\/\d+/)?.[0];
  await cand.goto(`${BASE}/me/profile`);
  await cand.waitForSelector('#career');
  await cand.locator('#career .chip:text-is("Experienced")').click();
  await cand.fill('#career label:has-text("Years of experience") input', '3');
  await cand.locator('#career label:has-text("Education level") select').selectOption('bachelor');
  await cand.fill('.titles-input input', 'Receptionist');
  await cand.press('.titles-input input', 'Enter');
  await cand.click('#career .picker-field[data-name="categories"]');
  await cand.fill('.picker-search input', 'hotel');
  await cand.click('.picker-row:has-text("Hospitality / Hotels")');
  await cand.click('.picker-foot button');
  await cand.locator('#career .chip:text-is("Hybrid")').click();
  await cand.locator('#career').scrollIntoViewIfNeeded();
  await shot(cand, '27-candidate-career-interests');
  await cand.click('#experience button:has-text("Add a job")');
  await cand.fill('#experience label:has-text("Job title") input', 'Front desk agent');
  await cand.fill('#experience label:has-text("Company") input', 'Marina Grand Hotel');
  await cand.fill('#experience label:has-text("One line") input', 'Check-in, Opera PMS, VIP guests');
  await cand.click('#experience button:has-text("Done")');
  await cand.click('#education button:has-text("Add education")');
  await cand.fill('#education label:has-text("School") input', 'Cairo University');
  await cand.fill('#education label:has-text("Field of study") input', 'Tourism');
  await cand.click('#education button:has-text("Done")');
  await cand.fill('#personal label:has-text("Year of birth") input', '1998');
  await cand.click('button.sticky-save');
  await cand.waitForSelector('.toast');
  await cand.locator('#experience').scrollIntoViewIfNeeded();
  await shot(cand, '28-candidate-work-history');
  await cand.goto(`${BASE}/me/record`);
  await cand.waitForSelector('.list-row:has-text("Speak a language")');
  await shot(cand, '29-record-tab');
  await cand.goto(`${BASE}/me/clip?type=language`);
  await cand.click('.chips .chip:text-is("English")');
  await shot(cand, '30-proof-clip-setup');
  await cand.click('button:has-text("Record the clip")');
  await record(cand, 2);
  await cand.click('button:has-text("Use this take")');
  await cand.waitForURL(/\/me\/profile/, { timeout: 30000 });
  await cand.waitForSelector('#clips .clip-item');
  await cand.locator('#clips').scrollIntoViewIfNeeded();
  await shot(cand, '31-candidate-proof-clips');
  await cand.goto(`${BASE}/jobs`);
  await cand.waitForSelector('.quick-row');
  await cand.waitForSelector('.job-card');
  await shot(cand, '32-jobs-quick-filters');
  await cand.click('.quick-row .filter-btn');
  await cand.waitForSelector('.sheet');
  await cand.waitForTimeout(500);
  await shot(cand, '33-jobs-filter-sheet');
  await cand.click('.sheet-foot .btn.primary');
  // Employer: full job details, benefits, workplace
  if (jobPathR) {
    await emp.goto(`${BASE}${jobPathR}`);
    await emp.click('.segmented button:has-text("Job details")');
    await emp.click('button:has-text("Edit details")');
    await emp.locator('.job-details-form label:has-text("Workplace") select').selectOption('hybrid');
    await emp.locator('.job-details-form label:has-text("Career level") select').selectOption('entry');
    await emp.fill('.job-details-form label:has-text("Benefits") textarea', 'Medical insurance\nStaff meals\nTransport');
    await emp.fill('.job-details-form label:has-text("Requirements") textarea', 'Fluent English\nHotel experience');
    await shot(emp, '34-employer-job-details');
    await emp.click('.job-details-form button:has-text("Save")');
    await emp.waitForSelector('.job-summary:has-text("Medical insurance")');
    await cand.goto(BASE + new URL(shareLink).pathname);
    await cand.waitForSelector('.job-link:has-text("Medical insurance")');
    await shot(cand, '35-job-page-rich');
    // Labels and the team scorecard on the shortlist
    await emp.goto(`${BASE}${jobPathR}/shortlist`);
    await emp.click('.tab:has-text("Hired")');
    await emp.waitForSelector('.applicant');
    await emp.click('.applicant .label-picker button:has-text("Label")');
    await emp.fill('.applicant .label-input', 'Strong English');
    await emp.press('.applicant .label-input', 'Enter');
    await emp.waitForSelector('.applicant .label-chip.on:has-text("Strong English")');
    await emp.click('.applicant .scorecard button:has-text("Score")');
    await emp.locator('.scorecard-form .row').first().locator('button').nth(3).click();
    await emp.click('.scorecard-form .chip:text-is("Hire")');
    await emp.fill('.scorecard-form textarea', 'Warm, clear English, great with upset guests.');
    await emp.click('.scorecard-form button:has-text("Save")');
    await emp.waitForSelector('.scorecard:has-text("★ 4")');
    await shot(emp, '36-shortlist-labels-scorecard');
    await emp.click('button[aria-label="Filters"]');
    await emp.waitForSelector('.sheet');
    await emp.waitForTimeout(500);
    await shot(emp, '37-applicant-filters');
    await emp.click('.sheet-foot .btn.primary');
  }
  await emp.goto(`${BASE}/employer/talent`);
  await emp.click('.talent-page .page-head button:has-text("Filters")');
  await emp.waitForSelector('.sheet');
  await emp.waitForTimeout(500);
    await shot(emp, '38-talent-filters');
  await emp.click('.sheet-foot .btn.primary');
  await emp.goto(`${BASE}/employer/company`);
  await emp.fill('#verify label:has-text("Commercial register number") input', '123456');
  await emp.click('#verify button:has-text("Send for checking")');
  await emp.waitForSelector('#verify:has-text("checking your papers")');
  await shot(emp, '39-company-verification');
  const slug = await emp.evaluate(() => document.querySelector('a[href^="/c/"]')?.getAttribute('href'));
  if (slug) {
    await cand.goto(BASE + slug);
    await cand.click('.company-head button:has-text("Follow")');
    await cand.waitForSelector('.company-head button:has-text("Following")');
    await shot(cand, '40-company-follow');
  }

  // Arabic: the same screens right-to-left. Reports any English words left on a screen.
  const jobPath = jobPathSaved.match(/\/employer\/jobs\/\d+/)?.[0];
  const arTour = [
    [cand, '/me', 'ar-01-candidate-home'], [cand, '/me/profile', 'ar-02-candidate-profile'],
    [cand, '/me/applications', 'ar-03-candidate-applications'], [cand, '/jobs', 'ar-04-jobs'],
    [cand, '/account', 'ar-05-account'], [emp, '/employer', 'ar-06-employer-jobs'],
    ...(jobPath ? [[emp, jobPath, 'ar-07-job-overview'], [emp, jobPath + '/shortlist', 'ar-08-shortlist'], [emp, jobPath + '/deck', 'ar-09-deck']] : []),
    [emp, '/employer/plan', 'ar-10-plan'], [anon, new URL(shareLink).pathname, 'ar-11-job-link'],
  ];
  const allowed = /^(JabJob|Vesume|WhatsApp|QR|PNG|CV|DELETE|EGP|AED|UTC|Paymob|[A-Z]{2,3})$/;
  for (const [p, path, name] of arTour) {
    await p.evaluate(() => localStorage.setItem('jj_lang', 'ar'));
    await p.goto(BASE + path);
    await p.waitForLoadState('networkidle');
    await p.waitForTimeout(400);
    const dir = await p.evaluate(() => document.documentElement.dir);
    if (dir !== 'rtl') errors.push(`${name}: not right-to-left`);
    const english = await p.evaluate(() => {
      const out = new Set();
      const walk = document.createTreeWalker(document.querySelector('#root') || document.body, NodeFilter.SHOW_TEXT);
      for (let n = walk.nextNode(); n; n = walk.nextNode()) {
        const el = n.parentElement;
        if (!el || el.closest('[data-user-content], .card-info h3, video, script, style')) continue;
        const words = (n.textContent || '').match(/[A-Za-z]{3,}/g);
        if (words) out.add(n.textContent.trim().slice(0, 60));
      }
      return [...out];
    });
    const left = english.filter((t) => !t.split(/[^A-Za-z]+/).filter(Boolean).every((w) => allowed.test(w) || w.length < 3));
    if (left.length) console.log(`${name} English text:`, JSON.stringify(left.slice(0, 12)));
    await shot(p, name);
  }

  console.log('E2E OK. first deck card:', topName);
  console.log('errors:', errors.filter((e) => !/favicon|Failed to load resource/.test(e)));
  await browser.close();
})().catch(async (e) => { console.error('E2E FAILED', e.message.slice(0, 300)); for (const [i, p] of (global.__pages || []).entries()) await p.screenshot({ path: `${SHOTS}/fail-${i}.png` }).catch(() => {}); console.error(global.__errs); process.exit(1); });
