// What people see when the JabJob server is down, slow or answering with errors: a message and
// "Try again", never a frozen logo or a dead button. Needs no server; every answer is faked.
//   cd web && VITE_APP_SERVER_URL=https://app.jabjobs.com npx vite build --outDir /tmp/shell
//   npx vite build --outDir /tmp/web && cd ..
//   SHELL_DIR=/tmp/shell WEB_DIR=/tmp/web SHOTS=/tmp/shots node scripts/e2e-server-down.js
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
const never = () => new Promise(() => {}); // the request stays open, as with a server that is off

(async () => {
  const browser = await chromium.launch();
  /** answer(route, pathname) plays the server; it may change while the page is open. */
  const open = async (answer, { app, lang } = {}) => {
    const c = await browser.newContext({ ...devices['iPhone 14'] });
    const s = { answer };
    await c.addInitScript(([native, l]) => {
      if (native && location.hostname === 'localhost') window.androidBridge = { postMessage() {} };
      if (l) localStorage.setItem('jj_lang', l);
    }, [!!app, lang]);
    const page = await c.newPage();
    await c.route('http://localhost/**', (r) => file(SHELL, r));
    await c.route(APP + '/**', (r) => s.answer(r, new URL(r.request().url()).pathname));
    const start = Date.now();
    page.goto(app ? 'http://localhost/' : APP + '/login?as=candidate').catch(() => {});
    return { page, s, secs: () => Math.round((Date.now() - start) / 1000), shot: (n) => SHOTS && page.screenshot({ path: `${SHOTS}/${n}.png` }) };
  };
  const seen = (loc, ms) => loc.first().waitFor({ timeout: ms }).then(() => true, () => false);
  const healthy = (r, p) => {
    if (!p.startsWith('/api/')) return file(WEB, r);
    if (p.endsWith('/me')) return json(r, { user: null });
    if (p.endsWith('/otp/request')) return json(r, { phone: '+201001234567', sent: true, channel: 'whatsapp', resend_after: 30 });
    return json(r, {});
  };
  const only = (hang) => (r, p) => (hang(p) ? never() : healthy(r, p));
  const cantOpen = (page) => page.getByRole('heading', { name: "Can't open JabJob" });

  await Promise.all([
    (async () => {
      const { page, s, secs, shot } = await open(never, { app: true });
      check('app, server off: says so within 15 s', await seen(cantOpen(page), 15000), `${secs()} s`);
      await shot('app-server-off');
      s.answer = healthy;
      check('app, server back: opens by itself', await seen(page.getByRole('button', { name: 'Send code' }).or(page.getByRole('link', { name: 'Sign in' })), 25000), page.url());
    })(),
    (async () => {
      const { page, shot } = await open(never, { app: true, lang: 'ar' });
      check('app, server off, Arabic', await seen(page.getByRole('heading', { name: 'مش قادرين نفتح JabJob' }), 15000));
      await shot('app-server-off-ar');
    })(),
    (async () => {
      const { page, s } = await open((r) => r.fulfill({ status: 502, body: '' }), { app: true });
      check('app, server answers 502: says so', await seen(cantOpen(page), 8000));
      s.answer = healthy;
      await page.getByRole('button', { name: 'Try again' }).click();
      check('app, "Try again" opens it', await seen(page.getByRole('link', { name: 'Sign in' }), 6000), page.url());
    })(),
    (async () => {
      const { page, secs } = await open(only((p) => p === '/'), { app: true });
      // Playwright's own waiting stands still while a page is on its way, so look directly
      const cdp = await page.context().newCDPSession(page);
      let text = '';
      while (secs() < 30 && !text.includes("Can't open")) {
        await new Promise((r) => setTimeout(r, 1000));
        text = (await cdp.send('Runtime.evaluate', { expression: 'document.body.innerText' })).result.value || '';
      }
      check('app, page never opens: says so', text.includes("Can't open"), `${secs()} s ${text}`);
    })(),
    (async () => {
      const { page, secs } = await open(healthy, { app: true });
      check('app, server fine: opens in 6 s', await seen(page.getByRole('link', { name: 'Sign in' }), 6000), `${secs()} s ${page.url()}`);
    })(),
    (async () => {
      const { page, s, shot } = await open(only((p) => p.endsWith('/otp/request')));
      await page.getByLabel('Phone number').fill('01001234567');
      await page.getByRole('button', { name: 'Send code' }).click();
      check('sign in: button says it is sending', await seen(page.getByRole('button', { name: 'Sending the code…' }), 1000));
      check('sign in: says it takes long', await seen(page.getByText('Still trying…'), 8000));
      await shot('sign-in-slow');
      check('sign in: gives up with a message', await seen(page.getByRole('alert').filter({ hasText: "isn't answering" }), 22000));
      await shot('sign-in-failed');
      s.answer = healthy;
      await page.getByRole('button', { name: 'Send code' }).click();
      check('sign in: second try gets to the code', await seen(page.getByLabel('6-digit code'), 5000));
    })(),
    (async () => {
      const { page } = await open(only((p) => p.startsWith('/api/')));
      check('page open, server stops: bar within 10 s', await seen(page.locator('.offline-bar'), 10000));
    })(),
    (async () => {
      let hold = [];
      const { page, s, shot } = await open((r, p) => (p.startsWith('/assets/') ? new Promise((go) => hold.push(() => go(healthy(r, p)))) : healthy(r, p)));
      check("app's files never arrive: message, not a blank page", await seen(cantOpen(page), 15000));
      await shot('files-missing');
      s.answer = healthy;
      hold.forEach((f) => f());
      check('files arrive after all: the app shows, with its styles', await seen(page.getByRole('button', { name: 'Send code' }), 8000)
        && await page.evaluate(() => [...document.querySelectorAll('link[rel=stylesheet]')].every((l) => l.media !== 'print')));
    })(),
  ]);
  await browser.close();
  console.log(failures.length ? `${failures.length} FAILED` : 'All good');
  process.exit(failures.length ? 1 : 0);
})();
