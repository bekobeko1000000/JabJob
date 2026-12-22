// The places where the hiring workflow used to stop, on a phone screen: a new employer without company
// papers, an applicant who does not match the job's filters, a change of mind, not enough interview times,
// a full team with people still waiting, and a link for the other role.
// NODE_PATH=$(npm root -g) node scripts/e2e-workflow.js   (same stack and variables as e2e.js)
const { chromium, devices } = require('playwright');
const SHOTS = process.env.SHOTS || '/tmp/shots-workflow';
const BASE = process.env.BASE_URL || 'http://localhost:8080';
const AR = !!process.env.AR; // screenshots in Arabic (the clicks use the API or neutral selectors)
const sfx = String(Date.now()).slice(-6);

(async () => {
  const browser = await chromium.launch();
  const errors = [];
  const mk = async () => {
    const ctx = await browser.newContext(devices['Pixel 7']);
    const p = await ctx.newPage();
    p.setDefaultTimeout(15000);
    p.on('pageerror', (e) => errors.push('pageerror ' + e.message));
    p.on('dialog', (d) => d.accept());
    return p;
  };
  const shot = async (p, n) => {
    await p.waitForTimeout(500);
    if (await p.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1)) errors.push('overflow on ' + n);
    await p.screenshot({ path: `${SHOTS}/${AR ? 'ar-' : ''}${n}.png` });
  };
  const call = (p, path, data, method) => p.evaluate(async ([path, data, method]) => {
    const r = await fetch('/api/jabjob' + path, { method: method || (data ? 'POST' : 'GET'), credentials: 'include',
      headers: { 'Content-Type': 'application/json', 'X-JabJob': '1' }, body: data ? JSON.stringify(data) : undefined });
    const out = await r.json();
    if (!r.ok) throw new Error(path + ' ' + r.status + ' ' + JSON.stringify(out));
    return out;
  }, [path, data, method]);
  const signup = async (p, role, phone, name, company) => {
    await p.goto(`${BASE}/login?as=${role}`);
    await p.fill('input[type=tel]', phone);
    await p.click('button:has-text("Send code")');
    await p.waitForSelector('text=Create account');
    await p.fill('label:has-text("Your name") input', name);
    if (company) await p.fill('label:has-text("Company name") input', company);
    for (const box of await p.locator('.consent-check input[required]').all()) await box.check();
    await p.click('button:has-text("Create account")');
    await p.waitForURL(/\/(me|employer)/);
    if (AR) await p.evaluate(() => localStorage.setItem('jj_lang', 'ar'));
  };
  let emp;
  const cands = [];
  try {
    emp = await mk();
    await signup(emp, 'employer', '+97156' + sfx + '7', 'Rana Test', 'Workflow Hotel');
    const { job } = await call(emp, '/employer/jobs/chat', { message: 'I need 1 receptionist in Dubai Marina, fluent English, full time, 9000 to 11000 AED a month' });
    const J = `/employer/jobs/${job.id}`;

    // Publish sits right under the chat
    await emp.goto(`${BASE}${J}/chat`);
    await emp.waitForSelector('.chat .btn.block.big');
    await emp.locator('.chat .btn.block.big').scrollIntoViewIfNeeded();
    await shot(emp, '01-publish-under-chat');
    await emp.click('.chat .btn.block.big');
    await emp.waitForURL(new RegExp(J + '$'));
    if (process.env.VERIFY) { // the stack runs with company verification on: the job waits, and says what is missing
      await emp.waitForSelector('.warn-card a[href*="#verify"]');
      await shot(emp, '02-last-step-company-papers');
      await emp.goto(`${BASE}/employer`);
      await emp.waitForSelector('.todo-card[href*="#verify"]');
      await shot(emp, '02b-home-says-what-is-missing');
      console.log('OK (verification part)');
      return;
    }

    // Two people apply; neither has English on the profile, so the job's filters would have hidden them
    const token = (await call(emp, J)).job.share_token;
    const ids = [];
    for (const [i, name] of ['Huda Test', 'Karim Test'].entries()) {
      const p = await mk();
      cands.push(p);
      await signup(p, 'candidate', '+97155' + sfx + String(i + 5), name);
      const made = await call(p, '/candidate/videos', { kind: 'vesume', role_id: job.role.id, language_code: 'en', mime_type: 'video/webm' });
      await p.evaluate(async (u) => {
        const r = await fetch(u.url, { method: u.method || 'PUT', headers: u.headers || {}, body: new Blob(['x'.repeat(2000)], { type: 'video/webm' }) });
        if (!r.ok) throw new Error('upload ' + r.status);
      }, made.upload);
      await call(p, `/candidate/videos/${made.video.id}/complete`, { duration: 40 });
      await call(p, `/candidate/videos/${made.video.id}/publish`, {});
      ids.push((await call(p, '/candidate/apply', { share_token: token })).application.id);
    }
    await emp.goto(`${BASE}${J}/deck`);
    await emp.click('.deck-help .btn.primary');
    await emp.waitForSelector('.swipe-card.top');
    const first = await emp.textContent('.swipe-card.top .card-name');
    if (!/Huda|Karim/.test(first)) throw new Error('an applicant should be first in the deck, not ' + first);

    // Wrong swipe, last card or not: Undo brings the person back
    await emp.click('.round.no');
    await emp.waitForTimeout(500);
    await emp.click('.round.undo, .deck-empty .btn');
    await emp.waitForSelector(`.swipe-card.top:has-text("${first}")`);

    // Turned down, then brought back from the board
    await call(emp, `/employer/applicants/${ids[1]}/move`, { to: 'not_selected', reason: 'pay' });
    await emp.goto(`${BASE}${J}/pipeline`);
    await emp.click('.pipe-tabs .chip:last-child');
    await emp.locator('.board-col.shown select').selectOption('shortlisted');
    await emp.waitForSelector('.board-col.shown .board-empty');
    await call(emp, `/employer/applicants/${ids[0]}/move`, { to: 'shortlisted' });

    // One interview time for two people
    const start = new Date(Date.now() + 2 * 864e5).toISOString().replace('T', ' ').slice(0, 19);
    await call(emp, `${J}/slots`, { slots: [{ start, mode: 'video' }] });
    await call(emp, `${J}/round2`, { applicant_ids: ids });
    await emp.goto(`${BASE}${J}/shortlist?tab=round2`);
    await emp.waitForSelector('.warn-card a[href$="#slots"]');
    await shot(emp, '03-not-enough-interview-times');
    await cands[0].goto(`${BASE}/me/applications`);
    await cands[0].click('.slots button');
    await cands[0].waitForSelector('.booked-line');
    await cands[1].goto(`${BASE}/me/applications`);
    await shot(cands[1], '04-candidate-waits-for-times');

    // An offer shows first on the candidate's home; hiring fills the job and asks about the others
    await call(emp, `/employer/applicants/${ids[0]}/offer`, { pay: 10000, pay_period: 'month' });
    await cands[0].goto(`${BASE}/me`);
    const seen = cands[0].locator('.match-screen button').last();
    if (await cands[0].waitForSelector('.match-screen', { timeout: 3000 }).catch(() => null)) await seen.click();
    await cands[0].waitForSelector(`.todo-card[href$="/${ids[0]}"]`);
    await shot(cands[0], '05-candidate-home-offer-first');
    await emp.goto(`${BASE}${J}/shortlist?tab=offer`);
    await emp.click('.applicant .btn.primary');
    await emp.waitForSelector(`.warn-card a[href="${J}"]`);
    await emp.goto(`${BASE}/employer`);
    await emp.waitForSelector(`.todo-card[href="${J}"]`);
    await shot(emp, '06-home-position-filled');
    await emp.goto(BASE + J);
    await emp.waitForSelector('.warn-card .btn.primary');
    await shot(emp, '07-position-filled');
    await emp.click('.warn-card .btn.primary');
    await emp.waitForSelector('.warn-card .btn.primary', { state: 'detached' });
    await cands[1].goto(`${BASE}/me/applications/${ids[1]}`);
    await cands[1].waitForSelector('.s-not_selected');
    await shot(cands[1], '08-candidate-position-filled');
    await cands[1].goto(`${BASE}/me/applications/${ids[1]}/answer`); // an old link must not break
    await cands[1].waitForURL(new RegExp(`/me/applications/${ids[1]}$`));
    await emp.click('.warn-card .btn');
    await emp.waitForSelector('.warn-card', { state: 'detached' });

    // A link for the other role asks for what is missing instead of dropping the person on their home page
    await cands[1].goto(`${BASE}/employer/jobs/new`);
    await cands[1].waitForURL(/\/switch\?to=employer/);
    await cands[1].fill('form input', 'Karim Cafe');
    await cands[1].click('form .btn.primary');
    await cands[1].waitForURL(/\/employer\/jobs\/new$/);
    await cands[1].goto(`${BASE}/me/applications`);
    await cands[1].waitForSelector('.app-card, .segmented');
  } catch (e) {
    errors.push(e.message);
    for (const [i, p] of [emp, ...cands].entries()) if (p) await p.screenshot({ path: `${SHOTS}/fail-${i}.png` });
  } finally {
    await browser.close();
    console.log(errors.length ? 'FAILED\n' + errors.join('\n') : 'OK');
    process.exitCode = errors.length ? 1 : 0;
  }
})();
