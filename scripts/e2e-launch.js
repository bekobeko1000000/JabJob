// Opening the app: a signed-in person goes from the logo straight to their own screen and never
// sees the page for new visitors on the way. Needs no server; every answer is faked, slowly.
// Build SHELL_DIR and WEB_DIR as in e2e-server-down.js, then:
//   SHELL_DIR=/tmp/shell WEB_DIR=/tmp/web SHOTS=/tmp/shots node scripts/e2e-launch.js
// "Installed app" here is Chromium with the app's start page, not a real iPhone.
const { chromium, devices } = require('playwright');
const fs = require('fs');
const path = require('path');

const SHELL = process.env.SHELL_DIR, WEB = process.env.WEB_DIR, SHOTS = process.env.SHOTS;
const APP = 'https://app.jabjobs.com';
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.woff2': 'font/woff2', '.woff': 'font/woff' };
const failures = [];
const check = (name, ok, info = '') => {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}${ok ? '' : ' ' + info}`);
  if (!ok) failures.push(name);
};
const file = (dir, route) => {
  let f = path.join(dir, new URL(route.request().url()).pathname);
  if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) f = path.join(dir, 'index.html');
  return route.fulfill({ body: fs.readFileSync(f), contentType: TYPES[path.extname(f)] || 'application/octet-stream' });
};
const json = (route, body) => route.fulfill({ body: JSON.stringify(body), contentType: 'application/json' });
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const user = (role) => ({ id: 7, name: 'Mona Test', role, lang: 'en', phone: '+201001234567', unread: 0, unread_chats: 0, consents_ok: true });

(async () => {
  const browser = await chromium.launch();
  /** Opens the app and notes every signed-out page that was on screen, however briefly. */
  const open = async (me, { app = true, colorScheme = 'dark' } = {}) => {
    const c = await browser.newContext({ ...devices['iPhone 14'], colorScheme });
    const seen = [];
    await c.exposeFunction('noteSeen', (x) => { seen.push(x); });
    await c.addInitScript((native) => {
      if (native && location.hostname === 'localhost') window.androidBridge = { postMessage() {} };
      if (location.hostname === 'localhost') return;
      const look = () => {
        for (const s of ['.tour', '.landing', 'a[href="/login"]', '.launch', '.tabbar'])
          if (document.querySelector(s)) window.noteSeen(s);
      };
      new MutationObserver(look).observe(document, { childList: true, subtree: true });
    }, app);
    const page = await c.newPage();
    await c.route('http://localhost/**', (r) => file(SHELL, r));
    await c.route(APP + '/**', async (r) => {
      const p = new URL(r.request().url()).pathname;
      if (!p.startsWith('/api/')) return file(WEB, r);
      if (p.endsWith('/me')) { await wait(1500); return me(r); }
      if (p.endsWith('/catalog')) return json(r, {});
      return new Promise(() => {}); // the lists on the own screen: still loading is enough here
    });
    page.goto(app ? 'http://localhost/' : APP + '/').catch(() => {});
    return { page, seen, shot: (n) => SHOTS && page.screenshot({ path: `${SHOTS}/${n}.png` }) };
  };
  const shows = (page, s) => page.locator(s).first().waitFor({ timeout: 12000 }).then(() => true, () => false);
  const signedOut = (seen) => seen.filter((x) => x !== '.launch' && x !== '.tabbar');

  await Promise.all([
    ...['employer', 'candidate'].map(async (role) => {
      const { page, seen, shot } = await open((r) => json(r, { user: user(role) }));
      await page.waitForURL(APP + '/**', { timeout: 12000 });
      await wait(700);
      await shot(`launch-${role}-waiting`);
      check(`${role}: opens the own screen`, await shows(page, '.tabbar'), page.url());
      check(`${role}: no signed-out page on the way`, !signedOut(seen).length, [...new Set(signedOut(seen))].join(' '));
      check(`${role}: the logo stays meanwhile`, seen.includes('.launch'));
    }),
    (async () => {
      const { page } = await open((r) => json(r, { user: null }));
      check('signed out: gets the welcome page and Sign in', await shows(page, '.tour') && await shows(page, 'a[href="/login"]'), page.url());
    })(),
    (async () => {
      const { page, seen } = await open((r) => r.fulfill({ status: 502, body: '' }), { app: false });
      check('server down: says so', await shows(page, '.offline-bar'));
      check('server down: no signed-out page', !signedOut(seen).length, signedOut(seen).join(' '));
    })(),
    ...['dark', 'light'].map(async (colorScheme) => {
      // Before the app's own files arrive, the page must already have the right colour scheme
      const c = await browser.newContext({ colorScheme });
      const page = await c.newPage();
      await c.route(APP + '/**', (r) => (r.request().url().endsWith('.js') ? r.abort() : file(WEB, r)));
      await page.goto(APP + '/');
      check(`${colorScheme} phone: right colours before the app loads`, await page.evaluate(() => document.documentElement.dataset.theme) === colorScheme);
    }),
  ]);
  await browser.close();
  console.log(failures.length ? `${failures.length} FAILED` : 'All good');
  process.exit(failures.length ? 1 : 0);
})();
