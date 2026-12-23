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
  await page.click('button:has-text("Use this take")');
}

(async () => {
  // FAKE_VIDEO=/path/file.mjpeg shows that picture in the camera instead of Chrome's green test pattern
  const browser = await chromium.launch({ args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream',
    ...(process.env.FAKE_VIDEO ? [`--use-file-for-fake-video-capture=${process.env.FAKE_VIDEO}`] : [])] });
  const errors = [];
  const mk = async (opts = {}) => {
    const ctx = await browser.newContext({ ...devices['Pixel 7'], permissions: ['camera', 'microphone'], ...opts });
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
    for (const text of ['I need 3 receptionists for our Dubai Marina hotel, fluent English, start next month', 'Full time shifts, 9,000 to 11,000 AED per month']) {
      await emp.fill('.composer textarea', text);
      await emp.click('.composer button');
      await emp.waitForSelector('.msg.typing', { state: 'detached' });
    }
    await emp.evaluate(() => window.scrollTo(0, 0));
    await shot(emp, '00a-employer-describes-job');
    await emp.locator('.job-summary .job-desc').scrollIntoViewIfNeeded();   // the chat wrote the description
    await shot(emp, '00b-employer-job-description');
    await emp.click('button:has-text("Publish job")');
    await emp.waitForSelector('.screening-link');
    await emp.locator('.screening-link').scrollIntoViewIfNeeded();
    await shot(emp, '01-employer-screening-link');
    const token = new URL(await emp.inputValue('.screening-link input')).pathname;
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
    await cand.waitForSelector('.cam-question:has-text("Question 1 of 4")');
    await cand.waitForSelector('.think-ring');
    await shot(cand, '03-question-1-introduce-yourself');
    await take(cand, 3);
    await cand.waitForURL(/\/answer$/);
    await cand.waitForSelector('.cam-question:has-text("Question 2 of 4")');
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
      await take(cand, 2);
      await cand.waitForFunction((old) => document.querySelector('.cam-question')?.textContent !== old, q);
      await cand.waitForTimeout(300);
    }
    await shot(cand, '06-candidate-sends');
    await cand.click('button:has-text("Send answers")');
    await cand.waitForSelector('.s-sent');
    await shot(cand, '06b-candidate-sent');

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

    // The employer tries both links on their own phone: one tap each, no dead ends
    await emp.goto(BASE + jobPath);
    await emp.click('.segmented button:has-text("Share kit")');
    const publicLink = new URL(await emp.inputValue('.share-kit input')).pathname;
    await emp.goto(BASE + publicLink);
    await emp.click('button:has-text("Apply with a video")');
    await emp.check('input[type=checkbox]');
    await emp.click('form button.primary');
    await emp.waitForURL(/\/me\/vesume\/new/);
    await emp.goto(BASE + token);
    await emp.click('button:has-text("Start the video interview")');
    await emp.waitForSelector('.cam-question:has-text("Question 1 of 4")');

    // Someone who already applied with the public link: the screening link goes straight to the questions
    const old = await mk();
    await old.goto(BASE + publicLink);
    await old.click('button:has-text("Apply with a video")');
    await login(old, '+97155' + sfx + '5', 'Omar Before');
    await old.waitForURL(/\/me\/vesume\/new/);
    await old.click('button:has-text("Next")');
    await take(old, 3);
    await old.click('button:has-text("Apply with a video")');
    await old.waitForURL(/\/me\/applications$/);
    await old.goto(BASE + token);
    await old.click('button:has-text("Start the video interview")');
    await old.waitForURL(/\/answer$/);
    await old.waitForSelector('.cam-question');
  } catch (e) {
    errors.push(e.message);
    if (cand) await cand.screenshot({ path: `${SHOTS}/fail-cand.png` });
    if (emp) await emp.screenshot({ path: `${SHOTS}/fail-emp.png` });
  }
  await browser.close();
  console.log(errors.length ? 'FAILED\n' + errors.join('\n') : 'OK');
  process.exit(errors.length ? 1 : 0);
})();
