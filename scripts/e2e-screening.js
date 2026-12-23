// The screening link end to end, on a phone screen: someone found on another website signs up,
// records a Vesume, answers the job's questions and sends once; the employer then reviews both.
// NODE_PATH=$(npm root -g) node scripts/e2e-screening.js   (same stack and variables as e2e.js)
const { chromium, devices } = require('playwright');
const SHOTS = process.env.SHOTS || '/tmp/shots-screening';
const BASE = process.env.BASE_URL || 'http://localhost:8080';
const sfx = String(Date.now()).slice(-6);

async function login(page, phone, name, company) {
  await page.fill('input[type=tel]', phone);
  await page.click('button:has-text("Send code")');
  await page.waitForSelector('text=Create account');
  await page.fill('label:has-text("Your name") input', name);
  if (company) await page.fill('label:has-text("Company name") input', company);
  for (const box of await page.locator('.consent-check input[required]').all()) await box.check();
  await page.click('button:has-text("Create account")');
}
async function take(page, seconds) {
  await page.click('button.shutter:not([disabled])');
  await page.waitForSelector('.shutter.on');
  await page.waitForTimeout(seconds * 1000);
  await page.click('button.shutter.on');
  await page.click('.cam-review-actions button:has-text("Next")');
}
// The same, going on with a swipe instead of the button
async function takeAndSwipe(page, seconds, before) {
  await page.click('button.shutter:not([disabled])');
  await page.waitForSelector('.shutter.on');
  await page.waitForTimeout(seconds * 1000);
  await page.click('button.shutter.on');
  await page.waitForSelector('.cam-review-actions');
  if (before) await before();
  const { width } = page.viewportSize();
  const rtl = await page.evaluate(() => document.documentElement.dir === 'rtl');
  const cdp = await page.context().newCDPSession(page);
  const at = (x) => [{ x: rtl ? width - x : x, y: 350 }];
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: at(width * 0.8) });
  for (const f of [0.6, 0.4, 0.2]) await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: at(width * f) });
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
}

(async () => {
  // FAKE_VIDEO=/path/file.mjpeg shows that picture in the camera instead of Chrome's green test pattern
  const browser = await chromium.launch({ args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream',
    ...(process.env.FAKE_VIDEO ? [`--use-file-for-fake-video-capture=${process.env.FAKE_VIDEO}`] : [])] });
  const errors = [];
  const mk = async (opts = {}) => {
    const ctx = await browser.newContext({ ...devices[process.env.DEVICE || 'Pixel 7'], permissions: ['camera', 'microphone'], ...opts });
    const p = await ctx.newPage();
    p.setDefaultTimeout(30000);
    p.on('pageerror', (e) => errors.push('pageerror ' + e.message));
    return p;
  };
  const shot = async (p, n) => {
    await p.waitForTimeout(400);
    if (await p.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1)) errors.push('overflow on ' + n);
    await p.screenshot({ path: `${SHOTS}/${n}.png` });
  };
  let emp, cand;
  try {
    emp = await mk();
    await emp.goto(`${BASE}/login?as=employer`);
    await login(emp, '+97156' + sfx + '3', 'Rana Test', 'Screening Hotel');
    await emp.waitForSelector('.dashboard .week-strip');
    await emp.click('main a.job-tile.add');
    await emp.fill('.slides-page.start textarea', 'I need 3 receptionists for our Dubai Marina hotel, fluent English, start next month. Full time shifts, 9,000 to 11,000 AED per month');
    await emp.click('button:has-text("Make my slides")');
    await emp.waitForSelector('.slide-track');
    await shot(emp, '00a-employer-describes-job');
    await emp.click('.slide-dots button >> nth=1');   // the description is written already
    await emp.waitForSelector('.slide:not([inert])[aria-label="Job description"]');
    await shot(emp, '00b-employer-job-description');
    await emp.locator('.slide-dots button').last().click();
    await emp.click('button:has-text("Publish job")');
    await emp.waitForSelector('.screening-link');
    await emp.locator('.screening-link').scrollIntoViewIfNeeded();
    await shot(emp, '01-employer-screening-link');
    const token = new URL(await emp.inputValue('.screening-link input')).pathname;
    const publicLink = new URL(await emp.inputValue('.share-kit input')).pathname;
    const jobPath = new URL(emp.url()).pathname;

    const ar = await mk({ locale: 'ar-EG' });
    await ar.goto(BASE + token);
    await ar.evaluate(() => Object.keys(localStorage).forEach((k) => localStorage.getItem(k) === 'en' && localStorage.setItem(k, 'ar')));
    await ar.reload();
    await ar.waitForSelector('.job-link .soft-card');
    await ar.locator('.job-link .btn.primary').scrollIntoViewIfNeeded();
    await shot(ar, '02b-candidate-opens-link-ar');

    cand = await mk();
    await cand.goto(BASE + token);
    await cand.waitForSelector('.job-desc:has-text("daily work")');
    await shot(cand, '02a-candidate-job-page');
    await cand.locator('button:has-text("Start the video interview")').scrollIntoViewIfNeeded();
    await shot(cand, '02-candidate-opens-link');
    await cand.click('button:has-text("Start the video interview")');
    await login(cand, '+97155' + sfx + '4', 'Mona Outside');
    // one tap was enough: after signing in the camera opens with the first question on top
    await cand.waitForSelector('.camfull:has-text("1/4") .cam-question:has-text("Question from Screening Hotel")');
    await cand.waitForSelector('.think-ring');
    await shot(cand, '03-question-1');
    // The connection drops while sending: the video is kept and "Send again" works
    await cand.route('**/candidate/videos?*', (r) => (r.request().method() === 'POST' ? r.abort() : r.continue()));
    await take(cand, 3);
    await cand.waitForSelector('.cam-review-actions:has-text("Your video is safe")');
    await shot(cand, '03b-send-again');
    await cand.unroute('**/candidate/videos?*');
    await cand.click('button:has-text("Send again")');
    await cand.waitForSelector('.camfull:has-text("2/4")');
    await shot(cand, '04-part-2-question');

    // Stops halfway: the employer sees "not finished", and the link goes on from there
    await emp.goto(BASE + jobPath);
    await emp.click('.segmented button:has-text("Share kit")');
    await emp.waitForSelector('.screening-link:has-text("Started but not finished: 1")');
    await emp.goto(`${BASE}${jobPath}/pipeline`);
    await emp.waitForSelector('.board-card:has-text("Mona Outside"):has-text("Not finished")');
    await shot(emp, '05-employer-not-finished');
    await cand.goto(BASE + token);
    await cand.click('button:has-text("Continue: answer the questions")');
    while (true) {
      await cand.waitForSelector('.cam-question, button:has-text("Send answers")');
      if (!(await cand.locator('.cam-question').count())) break;
      const q = await cand.textContent('.cam-question');
      await takeAndSwipe(cand, 2, () => shot(cand, '04b-swipe-or-next'));
      await cand.waitForFunction((old) => document.querySelector('.cam-question')?.textContent !== old, q);
      await cand.waitForTimeout(300);
    }
    await shot(cand, '06-candidate-sends');
    await cand.click('button:has-text("Send answers")');
    await cand.waitForSelector('text=You are done');
    await shot(cand, '06b-candidate-sent');
    await cand.click('a:has-text("My applications")');
    await cand.waitForSelector('.s-sent');

    await emp.goto(`${BASE}${jobPath}/deck`);
    await emp.click('.deck-help button:has-text("Got it")');
    await emp.waitForSelector('.swipe-card.top:has-text("Mona Outside")');
    await emp.waitForTimeout(600);
    const box = await emp.locator('.swipe-card.top').boundingBox();
    await shot(emp, '07-employer-deck');
    await emp.mouse.click(box.x + box.width * 0.9, box.y + box.height * 0.3);
    await emp.waitForSelector('.swipe-card.top:has-text("Answer")');
    await shot(emp, '08-employer-deck-answer');
    await emp.click('.round.yes');
    await emp.waitForSelector('.match-screen');
    await shot(emp, '08b-employer-shortlisted');
    await emp.click('.match-screen button:has-text("Compare answers")');   // they already answered: nothing to send
    await emp.waitForSelector('.answers .answer');
    await shot(emp, '09-employer-compare');

    // Talent search shows every answer too, with its question, and the job they applied for
    await emp.goto(BASE + '/employer/talent');
    await emp.waitForSelector('.swipe-card.top .card-kicker:has-text("Applied for")');
    const asked = new Set();
    for (let i = 0; i < 3; i++) {
      asked.add(await emp.textContent('.swipe-card.top .story-question'));
      if (!i) await shot(emp, '09b-talent-all-videos');
      await emp.click('.swipe-card.top .next-video');
    }
    if (asked.size !== 3) throw new Error('Talent shows ' + asked.size + ' of 3 answers');

    // The employer opens the link: no answering as an employer. A candidate needs another number.
    await emp.goto(BASE + token);
    await emp.click('button:has-text("Start the video interview")');
    await emp.waitForSelector('.other-side:has-text("This is for candidates")');
    await shot(emp, '10-employer-stopped');
    await emp.click('button:has-text("Sign in as a candidate")');
    await emp.waitForURL(/\/login\?as=candidate/);
    await emp.fill('input[type=tel]', '+97156' + sfx + '3');
    await emp.click('button:has-text("Send code")');
    await emp.waitForSelector('.other-number:has-text("belongs to an employer account")');
    await shot(emp, '11-employer-number');
    if (await emp.locator('button:has-text("Register this number")').count()) throw new Error('an employer number can register as a candidate');
    await emp.click('button:has-text("Use another number")');
    await login(emp, '+97158' + sfx + '7', 'Hany Candidate');
    await emp.waitForSelector('.camfull:has-text("1/4")');
    await emp.goto(BASE + jobPath);   // now a candidate session: the job's own pages are closed
    await emp.waitForSelector('.other-side:has-text("This is for employers")');

    // The public link is the same flow. An old address goes there too.
    await emp.goto(BASE + token);
    const old = await mk();
    await old.goto(BASE + publicLink);
    await old.click('button:has-text("Start the video interview")');
    await login(old, '+97155' + sfx + '5', 'Omar Public');
    await old.waitForSelector('.camfull:has-text("1/4")');
    await old.goto(`${BASE}/me/vesume/new?role=&job=${publicLink.split('/').pop()}`);
    await old.waitForSelector('.camfull:has-text("1/4")');
    await take(old, 2);
    await old.waitForSelector('.camfull:has-text("2/4")');
    await old.evaluate(() => localStorage.setItem('jj_lang', 'ar'));   // Arabic: forward is a swipe to the right
    await old.reload();
    await old.waitForSelector('.camfull[dir=rtl]:has-text("2/4")');
    await shot(old, '12-question-ar');
    await takeAndSwipe(old, 2);
    await old.waitForSelector('.camfull:has-text("3/4")');

    // No camera: a clear message with two ways on, not a dead button
    const blocked = await mk({ permissions: [] });
    await blocked.addInitScript(() => { navigator.mediaDevices.getUserMedia = () => Promise.reject(new Error('NotAllowedError')); });
    await blocked.goto(BASE + publicLink);
    await blocked.click('button:has-text("Start the video interview")');
    await login(blocked, '+97155' + sfx + '6', 'Nour Blocked');
    await blocked.waitForSelector('.cam-error:has-text("Use the phone\'s camera")');
    await shot(blocked, '13-camera-blocked');
  } catch (e) {
    errors.push(e.message);
    if (cand) await cand.screenshot({ path: `${SHOTS}/fail-cand.png` });
    if (emp) await emp.screenshot({ path: `${SHOTS}/fail-emp.png` });
  }
  await browser.close();
  console.log(errors.length ? 'FAILED\n' + errors.join('\n') : 'OK');
  process.exit(errors.length ? 1 : 0);
})();
