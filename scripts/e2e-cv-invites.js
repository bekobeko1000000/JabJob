// Invite from CVs end to end: the employer uploads CVs, checks the list and sends; the person opens the
// email, records and answers; the employer sees it. Needs the local stack with a test mail server:
// JABJOB_SMTP_HOST pointing at Mailpit, whose web address is MAIL_URL (default http://localhost:8025).
// CVS holds the files to upload; one must be the CV of "Mona Ali".
// NODE_PATH=$(npm root -g) CVS=folder-with-cvs node scripts/e2e-cv-invites.js
const { chromium, devices } = require('playwright');
const fs = require('fs');
const path = require('path');
const SHOTS = process.env.SHOTS || '/tmp/shots-cv';
const BASE = process.env.BASE_URL || 'http://localhost:8080';
const MAIL = process.env.MAIL_URL || 'http://localhost:8025';
const CVS = process.env.CVS || '/tmp/cvs';
const sfx = String(Date.now()).slice(-6);
// a new address every run: this one asks not to be contacted at the end, and that is remembered
const PERSON = `mona.ali${sfx}@example.com`;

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
const mails = async () => (await (await fetch(`${MAIL}/api/v1/messages?limit=200`)).json()).messages;

(async () => {
  const browser = await chromium.launch({ args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'] });
  const errors = [];
  const mk = async (opts = {}) => {
    const ctx = await browser.newContext({ ...devices['Pixel 7'], permissions: ['camera', 'microphone'], ...opts });
    const p = await ctx.newPage();
    p.setDefaultTimeout(30000);
    p.on('pageerror', (e) => errors.push('pageerror ' + e.message));
    return p;
  };
  const shot = async (p, n, sel) => {
    if (sel) await p.locator(sel).first().evaluate((el) => window.scrollTo({ top: el.getBoundingClientRect().top + window.scrollY - 80, behavior: 'instant' }));
    await p.waitForTimeout(400);
    if (await p.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1)) errors.push('overflow on ' + n);
    await p.screenshot({ path: `${SHOTS}/${n}.png` });
  };
  let emp, cand;
  try {
    await fetch(`${MAIL}/api/v1/messages`, { method: 'DELETE' });
    emp = await mk();
    await emp.goto(`${BASE}/login?as=employer`);
    await login(emp, '+97156' + sfx + '3', 'Rana Test', 'Marina Test Hotel');
    await emp.waitForSelector('.dashboard .week-strip');
    await emp.click('main a.job-tile.add');
    for (const text of ['I need 3 receptionists for our Dubai Marina hotel, fluent English, start next month', 'Full time shifts, 9,000 to 11,000 AED per month']) {
      await emp.fill('.composer textarea', text);
      await emp.click('.composer button');
      await emp.waitForSelector('.msg.typing', { state: 'detached' });
    }
    await emp.click('button:has-text("Publish job")');
    await emp.waitForSelector('.cv-invites');
    await shot(emp, '01-employer-upload-cvs', '.screening-link');
    await emp.setInputFiles('.cv-invites input[type=file]', fs.readdirSync(CVS).sort().map((f) => path.join(CVS, f)));
    await emp.waitForSelector('.cv-list');
    await emp.waitForSelector('.cv-invites button:has-text("Reading")', { state: 'detached' });
    await shot(emp, '02-employer-check-list', '.cv-invites');
    const missing = emp.locator('.cv-list li:has-text("No email found") input[type=email]');
    if (await missing.count()) {
      await missing.first().fill('salma.nabil@example.com');
      await missing.first().blur().catch(() => {});
      await emp.keyboard.press('Tab');
      await emp.waitForTimeout(500);
    }
    const mona = emp.locator('.cv-list li').nth(await emp.locator('.cv-list li').evaluateAll((els) => els.findIndex((el) => el.querySelector('input').value === 'Mona Ali'))).locator('input[type=email]');
    await mona.fill(PERSON);
    await emp.keyboard.press('Tab');
    await emp.waitForTimeout(500);
    await emp.locator('.cv-invites .check input').check();
    await shot(emp, '03-employer-send', '.cv-invites .cv-lang');
    await emp.click('.cv-invites button:has-text("Email the invitation")');
    await emp.waitForSelector('.cv-list .tag:text-is("Sent")', { timeout: 90000 });
    await emp.waitForSelector('.cv-list .tag:text-is("Sending")', { state: 'detached', timeout: 60000 });
    await shot(emp, '04-employer-sent', '.cv-invites');
    const jobPath = new URL(emp.url()).pathname;

    const mail = (await mails()).find((m) => m.To[0].Address === PERSON);
    if (!mail) throw new Error('no email for ' + PERSON);
    const full = await (await fetch(`${MAIL}/api/v1/message/${mail.ID}`)).json();
    const page = await mk();
    await page.setContent(`<meta name=viewport content="width=device-width"><body style="margin:16px;font-family:Arial"><h3 style="margin:0">${full.Subject}</h3><p style="color:#666">${full.From.Name}</p>${full.HTML}`);
    await shot(page, '05-invitation-email');
    const link = full.HTML.match(/href="([^"]*\/j\/[^"]*)"/)[1].replace(/&amp;/g, '&');
    const stop = full.HTML.match(/href="([^"]*\/stop\/[^"]*)"/)[1];

    cand = await mk();
    await cand.goto(BASE + new URL(link).pathname + new URL(link).search);
    await cand.waitForSelector('.job-link .soft-card');
    await shot(cand, '06-candidate-opens-email-link');
    await cand.click('button:has-text("Start recording")');
    await login(cand, '+97155' + sfx + '4', 'Mona Ali');
    await cand.click('.job-link button:has-text("Start recording")');
    await cand.waitForSelector('text=Part 1 of 2');
    await cand.click('button:has-text("Next")');
    await take(cand, 3);
    await cand.click('button:has-text("Next: answer the questions")');
    await cand.waitForSelector('.cam-question');
    await shot(cand, '07-candidate-answers');
    while (true) {
      await cand.waitForSelector('.cam-question, button:has-text("Send answers")');
      if (!(await cand.locator('.cam-question').count())) break;
      const q = await cand.textContent('.cam-question');
      await take(cand, 2);
      await cand.waitForFunction((old) => document.querySelector('.cam-question')?.textContent !== old, q);
      await cand.waitForTimeout(300);
    }
    await cand.click('button:has-text("Send answers")');
    await cand.waitForSelector('.s-sent');
    await emp.goto(BASE + jobPath);
    await emp.click('.segmented button >> nth=0');   // Share kit
    await emp.waitForSelector('.cv-list li:has-text("Mona Ali") .tag:text-is("Answered")');
    await shot(emp, '08-employer-answered', '.cv-invites');

    await emp.evaluate(() => localStorage.setItem('jj_lang', 'ar'));
    await emp.reload();
    await emp.click('.segmented button >> nth=0');   // Share kit
    await emp.waitForSelector('.cv-invites');
    await shot(emp, '09-employer-ar', '.cv-invites');
    await emp.evaluate(() => localStorage.setItem('jj_lang', 'en'));

    await page.goto(BASE + new URL(stop).pathname);
    await shot(page, '10-stop-invitations');
    await page.click('button:has-text("Do not contact me again")');
    await page.waitForSelector('text=You will not get more');
    await emp.reload();
    await emp.click('.segmented button >> nth=0');   // Share kit
    await emp.waitForSelector('.cv-list .tag:text-is("Asked not to be contacted")');
  } catch (e) {
    errors.push(e.message);
    if (cand) await cand.screenshot({ path: `${SHOTS}/fail-cand.png` });
    if (emp) await emp.screenshot({ path: `${SHOTS}/fail-emp.png` });
  }
  await browser.close();
  console.log(errors.length ? 'FAILED\n' + errors.join('\n') : 'OK');
  process.exit(errors.length ? 1 : 0);
})();
