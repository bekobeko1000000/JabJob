// Staying signed in and opening the app from a link, on phone-sized screens.
//   JABJOB_URL=http://localhost:8080 node scripts/e2e-signed-in.js
// Local stack only: it ages session files inside the Odoo container (ODOO_CONTAINER).
const { chromium, devices } = require('playwright');
const { execFileSync } = require('child_process');

const BASE = process.env.JABJOB_URL || 'http://localhost:8080';
const ODOO = process.env.ODOO_CONTAINER || 'jabjob-odoo-1';
const failures = [];
const check = (name, ok, info = '') => {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}${ok ? '' : ' ' + info}`);
  if (!ok) failures.push(name);
};
/** Edit the session file(s) of a cookie; ``code`` changes the dict d. */
const session = (sid, code) => execFileSync('docker', ['exec', '-i', ODOO, 'python3', '-'], { input: `
import glob, json
for path in glob.glob('/var/lib/odoo/sessions/*/${sid.slice(0, 42)}*'):
    d = json.load(open(path))
    ${code}
    json.dump(d, open(path, 'w'))
` });

(async () => {
  const browser = await chromium.launch();
  let n = 0;
  const phone = () => '+2010' + String(Date.now()).slice(-6) + String(10 + n++);
  const context = (device = 'Pixel 7') => browser.newContext({ ...devices[device] });
  const signIn = async (device, extra = {}) => {
    const c = await context(device);
    const post = (path, data) => c.request.post(BASE + '/api/jabjob' + path, { data, headers: { 'X-JabJob': '1' } });
    const number = phone();
    const { debug_code: code } = await (await post('/auth/otp/request', { phone: number })).json();
    await post('/auth/otp/verify', {
      phone: number, code, role: 'candidate', name: 'Mona Test', consents: { terms: true, video: true, transfer: true }, ...extra,
    });
    const page = await c.newPage();
    const cookie = async () => (await c.cookies()).find((x) => x.name === 'session_id');
    return { c, page, cookie, post };
  };
  const signedIn = async (page) => {
    await page.waitForSelector('.tabbar', { timeout: 15000 }).catch(() => {});
    return !page.url().includes('/login') && (await page.locator('.tabbar').count()) === 1;
  };

  await Promise.all([
    (async () => {
      const { page } = await signIn();
      let down = true;
      await page.route('**/api/jabjob/**', (r) => (down ? r.fulfill({ status: 502, body: 'bad gateway' }) : r.continue()));
      await page.goto(BASE + '/me/applications');
      await page.waitForSelector('.offline-bar', { timeout: 15000 }).catch(() => {});
      check('server down: says so, no sign-in page', (await page.locator('.offline-bar').count()) === 1 && !page.url().includes('/login'), page.url());
      down = false;
      check('server back: signed in without doing anything', await signedIn(page), page.url());
    })(),
    (async () => {
      const { page } = await signIn('iPhone 14');
      let first = true;
      await page.route('**/api/jabjob/{me,catalog}?*', (r) => {
        if (first && r.request().url().includes('/catalog')) { first = false; return r.abort(); }
        return r.continue();
      });
      await page.goto(BASE + '/me/applications');
      check('one lost request does not sign out', await signedIn(page), page.url());
    })(),
    (async () => {
      const { page, cookie } = await signIn('iPhone 14');
      const before = await cookie();
      check('sign-in lasts 90 days', Math.round((before.expires - Date.now() / 1000) / 86400) === 90, String(before.expires));
      session(before.value, "d['create_time'] -= 4 * 3600");
      // the answer to this call never reaches the phone
      await fetch(BASE + '/api/jabjob/me', { headers: { cookie: 'session_id=' + before.value } });
      session(before.value, "d['deletion_time'] = 1 if 'deletion_time' in d else 0; d['deletion_time'] or d.pop('deletion_time')");
      await page.goto(BASE + '/me/applications');
      check('away for hours, one answer lost: still signed in', await signedIn(page), page.url());
    })(),
    (async () => {
      const { page, cookie } = await signIn();
      const errors = [];
      page.on('pageerror', (e) => errors.push(e.message));
      await page.goto(BASE + '/me');
      await signedIn(page);
      session((await cookie()).value, 'd.update(uid=None, session_token=None, login=None)');
      await page.click('.tabbar a[href="/me/applications"]');
      await page.waitForURL(/\/login/, { timeout: 8000 }).catch(() => {});
      check('session really gone: sign-in page that comes back here',
        page.url().includes('/login') && page.url().includes(encodeURIComponent('/me/applications')), page.url());
      const crashes = errors.filter((e) => /null|undefined/.test(e));
      check('session really gone: no crash', !crashes.length, crashes.join('; '));
    })(),
    (async () => {
      // Reading the code in WhatsApp while the phone drops the page, or closes the app
      const c = await context('iPhone 14');
      const page = await c.newPage();
      let code = '';
      const hide = (p) => p.route('**/auth/otp/request*', async (r) => {
        const x = await r.fetch();
        const { debug_code, ...rest } = await x.json();
        code = debug_code;
        return r.fulfill({ json: rest });
      });
      await hide(page);
      await page.goto(BASE + '/login?as=candidate&next=' + encodeURIComponent('/me/applications'));
      await page.fill('input[type=tel]', phone());
      await page.click('.btn.whatsapp');
      const box = 'input[autocomplete=one-time-code]';
      await page.waitForSelector(box);
      await page.reload();
      // iPhone: the box and any error must be on screen without scrolling
      check('code box is on screen', await page.locator(box).boundingBox().then((b) => b.y + b.height < 450));
      check('code box still there after a reload', await page.waitForSelector(box, { timeout: 5000 }).then(() => true, () => false));
      await page.close();
      const again = await c.newPage(); // app closed and opened: starts on the first page
      await again.goto(BASE + '/');
      check('code box comes back when the app is reopened', await again.waitForSelector(box, { timeout: 5000 }).then(() => true, () => false), again.url());
      await again.fill(box, code);
      await again.click('form .btn.primary');
      await again.waitForSelector('input:not([type]):not([inputmode])', { timeout: 8000 }).catch(() => {});
      check('and the code still works', (await again.locator('.studio-login form').innerText()).match(/name/i));
    })(),
    (async () => {
      // Several taps at the same moment make one application
      const boss = await signIn('Pixel 7', { role: 'employer', company_name: 'Nile Hotel' });
      let job;
      for (const message of ['I need 3 receptionists for our Dubai Marina hotel, fluent English, start next month',
        'Full time shifts, 9,000 to 11,000 AED per month']) {
        ({ job } = await (await boss.post('/employer/jobs/chat', { message, job_id: job?.id })).json());
      }
      await boss.post(`/employer/jobs/${job.id}/publish`, {});
      ({ job } = await (await boss.c.request.get(`${BASE}/api/jabjob/employer/jobs/${job.id}`)).json());
      const { post, c } = await signIn();
      await Promise.all([1, 2, 3].map(() => post('/candidate/apply', { share_token: job.share_token, interview: true })));
      const { applications } = await (await c.request.get(BASE + '/api/jabjob/candidate/applications')).json();
      check('three taps at once: one application', applications.length === 1, String(applications.length));
    })(),
    (async () => {
      const html = async (path) => (await fetch(BASE + path)).text();
      const banner = (h) => h.match(/app-argument=([^"]*)"/)?.[1];
      const link = '/j/AbC-1_x?inv=t0k&src=whatsapp';
      check('iPhone banner opens the same link', banner(await html(link)) === BASE + link, banner(await html(link)));
      check('iPhone banner ignores odd addresses', banner(await html("/j/x?a='%22%3Cb%3E;,")) === BASE + '/');
    })(),
  ]);
  await browser.close();
  console.log(failures.length ? `FAILED: ${failures.length}` : 'OK');
  process.exit(failures.length ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
