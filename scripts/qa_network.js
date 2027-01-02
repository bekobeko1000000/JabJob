// Bad networks and interruptions on a phone screen: slow 3G, going offline, an upload that breaks off,
// the app in the background while recording, double taps, the Back button.
//   NODE_PATH=$(npm root -g) node scripts/qa_network.js      (local stack)
const { chromium, devices } = require('playwright');
const BASE = process.env.BASE_URL || 'http://localhost:8080';
if (!/localhost|127\.0\.0\.1/.test(BASE)) throw new Error('local stacks only');
const failures = [];
const check = (id, name, ok, seen = '') => { console.log(`${ok ? 'PASS' : 'FAIL'} ${id} ${name} | ${seen}`); if (!ok) failures.push(id); };
const SLOW3G = { offline: false, latency: 400, downloadThroughput: 50 * 1024, uploadThroughput: 50 * 1024 }; // 400 kbit/s

(async () => {
  const browser = await chromium.launch({ args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'] });
  const person = async (n) => {
    const c = await browser.newContext({ ...devices['Galaxy S9+'], permissions: ['camera', 'microphone'] });
    await c.addInitScript(() => localStorage.setItem('jj_tour_done', '1'));
    const post = (path, data) => c.request.post(BASE + '/api/jabjob' + path, { data, headers: { 'X-JabJob': '1' } }).then((r) => r.json());
    const phone = '+2012' + String(Date.now()).slice(-6) + String(10 + n);
    const { debug_code: code } = await post('/auth/otp/request', { phone });
    await post('/auth/otp/verify', { phone, code, role: 'candidate', name: 'Net Test', consents: { terms: true, video: true, transfer: true } });
    const page = await c.newPage();
    page.setDefaultTimeout(25000);
    return { c, page, post, get: (p) => c.request.get(BASE + '/api/jabjob' + p, { headers: { 'X-JabJob': '1' } }).then((r) => r.json()) };
  };
  const net = async (page, conditions) => {
    const cdp = await page.context().newCDPSession(page);
    await cdp.send('Network.enable');
    await cdp.send('Network.emulateNetworkConditions', conditions);
    return cdp;
  };
  const record = async (page, seconds) => {
    await page.goto(BASE + '/me/vesume/new?role=1');
    await page.locator('button:has-text("Record without a script")').click();
    await page.click('button.shutter:not([disabled])');
    await page.waitForSelector('.shutter.on');
    await page.waitForTimeout(seconds * 1000);
  };

  await Promise.all([
    (async () => { // NET-01 slow 3G, first visit with nothing stored
      const c = await browser.newContext({ ...devices['Galaxy S9+'] });
      const page = await c.newPage();
      await net(page, SLOW3G);
      let bytes = 0;
      page.on('response', async (r) => { bytes += Number(r.headers()['content-length'] || 0); });
      const t = Date.now();
      await page.goto(BASE + '/jobs', { waitUntil: 'commit', timeout: 60000 });
      await page.waitForSelector('.job-item', { timeout: 60000 }).catch(() => {});
      const s = (Date.now() - t) / 1000;
      check('NET-01', 'jobs are on screen within 15 s on slow 3G, first visit', s < 15, `${s.toFixed(1)} s`);
      const t2 = Date.now();
      await page.reload({ waitUntil: 'commit' });
      await page.waitForSelector('.job-item', { timeout: 60000 }).catch(() => {});
      check('NET-02', 'and within 6 s on the next visit', Date.now() - t2 < 6000, `${((Date.now() - t2) / 1000).toFixed(1)} s`);
    })(),
    (async () => { // NET-10 what the browser is told to do with our pages and files
      const c = await browser.newContext();
      const h = (await c.request.get(BASE + '/')).headers();
      const js = (await (await c.request.get(BASE + '/')).text()).match(/\/assets\/[^"]+\.js/)[0];
      const a = (await c.request.get(BASE + js, { headers: { 'Accept-Encoding': 'gzip' } })).headers();
      check('NET-10', 'no framing, no sniffing, compressed files', h['x-frame-options'] === 'SAMEORIGIN' && h['x-content-type-options'] === 'nosniff'
        && a['content-encoding'] === 'gzip' && /immutable/.test(a['cache-control']), `${h['x-frame-options']} ${a['content-encoding']}`);
    })(),
    (async () => { // NET-03, 04 offline on a page, then back
      const { c, page } = await person(1);
      await page.goto(BASE + '/me');
      await page.waitForSelector('.tabbar');
      await c.setOffline(true);
      await page.click('.tabbar a[href="/me/applications"]');
      const said = await page.waitForSelector('.offline-bar', { timeout: 20000 }).then(() => true, () => false);
      check('NET-03', 'offline: the screen says so', said, page.url());
      await c.setOffline(false);
      // Nobody taps anything: the page has to come back by itself
      await page.waitForSelector('.offline-bar', { state: 'detached', timeout: 20000 }).catch(() => {});
      await page.waitForSelector('.page-skeleton', { state: 'detached', timeout: 10000 }).catch(() => {});
      const ok = (await page.locator('.offline-bar').count()) === 0 && (await page.locator('.page-skeleton').count()) === 0;
      check('NET-04', 'back online: it goes on without signing in again', ok && !page.url().includes('login'), page.url());
    })(),
    (async () => { // NET-05..07 the upload breaks off, the recording is kept and sent again
      const { page, get } = await person(2);
      let broken = 0;
      await page.route('**/jabjob-videos/**', (r) => (r.request().method() === 'PUT' && broken++ === 0 ? r.abort('connectionreset') : r.continue()));
      await record(page, 31);
      await page.click('button.shutter.on');
      const next = page.locator('.cam-review-actions button.lime');
      await next.click();
      const failed = await page.waitForSelector('text=/upload/i', { timeout: 20000 }).then(() => true, () => false);
      await page.waitForTimeout(1500);
      check('NET-05', 'a broken upload is explained and the recording is still there', failed && await next.isVisible(), await page.locator('.cam-error, .error').first().innerText().catch(() => ''));
      await next.dblclick();
      await page.waitForSelector('button:has-text("Publish")', { timeout: 30000 }).catch(() => {});
      await page.locator('button:has-text("Publish")').first().dblclick().catch(() => {});
      await page.waitForURL(/\/me\/vesumes/, { timeout: 20000 }).catch(() => {});
      const videos = (await get('/candidate/videos')).videos;
      check('NET-06', 'sending again works without recording again', videos.filter((v) => v.state === 'published').length === 1, videos.map((v) => v.state).join(','));
      await page.goBack();
      await page.waitForTimeout(1200);
      const text = await page.evaluate(() => document.body.innerText.trim().length);
      check('NET-07', 'Back after publishing shows a working page', text > 20, page.url());
    })(),
    (async () => { // NET-08 another app comes to the front while recording
      const { page } = await person(3);
      await record(page, 4);
      const hide = (h) => page.evaluate((x) => { Object.defineProperty(document, 'visibilityState', { get: () => (x ? 'hidden' : 'visible'), configurable: true }); document.dispatchEvent(new Event('visibilitychange')); }, h);
      await hide(true);
      await page.waitForTimeout(2500);
      await hide(false);
      await page.waitForTimeout(2500);
      const on = await page.locator('.shutter.on').count();
      check('NET-08', 'recording goes on after a call or another app', on === 1, `still recording=${on}`);
    })(),
    (async () => { // NET-09 slow 3G upload of a real recording shows progress and arrives
      const { page, get } = await person(4);
      await record(page, 31);
      await page.click('button.shutter.on');
      await page.waitForSelector('.cam-review-actions button.lime');
      await net(page, { ...SLOW3G, uploadThroughput: 400 * 1024 });
      await page.click('.cam-review-actions button.lime');
      const seen = new Set();
      const t = Date.now();
      while (Date.now() - t < 60000 && !(await page.locator('button:has-text("Publish")').count())) {
        const m = (await page.locator('.cam-review-actions').innerText({ timeout: 300 }).catch(() => '')).match(/(\d+)%/);
        if (m) seen.add(m[1]);
        await page.waitForTimeout(100);
      }
      const states = (await get('/candidate/videos')).videos.map((v) => v.state);
      check('NET-09', 'a slow upload shows its progress and arrives', states.includes('uploaded') && seen.size > 2, `steps seen=${seen.size} state=${states}`);
    })(),
  ]);
  await browser.close();
  console.log(failures.length ? 'FAILED ' + failures : 'OK');
  process.exit(failures.length ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(2); });
