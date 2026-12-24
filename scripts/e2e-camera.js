// The camera does not open: each cause gets its own message and a way on, and the script is kept.
//   JABJOB_URL=http://127.0.0.1:8080 node scripts/e2e-camera.js   (not "localhost": see e2e-signed-in.js)
const { chromium, devices } = require('playwright');
const { execFileSync } = require('child_process');
const fs = require('fs');

const BASE = process.env.JABJOB_URL || 'http://127.0.0.1:8080';
const SHOTS = process.env.SHOTS || '/tmp/shots-camera';
fs.mkdirSync(SHOTS, { recursive: true });
const failures = [];
const check = (name, ok, info = '') => {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${name}${ok ? '' : ' ' + info}`);
  if (!ok) failures.push(name);
};
const SCRIPT = 'My name is Mona and I have worked at front desks for ten years.';

(async () => {
  const sample = `${SHOTS}/sample.webm`;
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=s=180x320:d=35', '-c:v', 'libvpx', sample]);
  const browser = await chromium.launch({ args: ['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'] });
  let n = 0;
  /** The recording screen; ``fail``: names of the errors the camera gives, one per try ('hang': no answer),
   *  after which it works. The last one repeats when ``always``. */
  const record = async ({ fail, always, app, device = 'iPhone 14', lang = 'en', userAgent = devices[device].userAgent }) => {
    const c = await browser.newContext({ ...devices[device], userAgent, permissions: ['camera', 'microphone'] });
    const post = (path, data) => c.request.post(BASE + '/api/jabjob' + path, { data, headers: { 'X-JabJob': '1' } });
    const phone = '+2010' + String(Date.now()).slice(-6) + String(10 + n++);
    const { debug_code: code } = await (await post('/auth/otp/request', { phone })).json();
    await post('/auth/otp/verify', { phone, code, role: 'candidate', name: 'Mona Test', consents: { terms: true, video: true, transfer: true } });
    const { roles } = await (await c.request.get(BASE + '/api/jabjob/catalog')).json();
    await c.addInitScript(({ fail, always, app, lang }) => {
      localStorage.setItem('jj_lang', lang);
      if (app === 'ios') window.webkit = { messageHandlers: { bridge: { postMessage() {} } } };
      if (app === 'shortcut') Object.defineProperty(navigator, 'standalone', { value: true });
      if (app === 'android') sessionStorage.setItem('jj-app-origin', 'https://localhost');
      if (fail === 'missing') return Object.defineProperty(navigator, 'mediaDevices', { value: undefined });
      const real = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
      window.asked = 0;
      window.allow = () => { fail = []; always = false; };
      navigator.mediaDevices.getUserMedia = (o) => {
        const name = always ? fail[0] : fail[window.asked];
        window.asked += 1;
        if (name === 'hang') return new Promise((r) => { window.answer = () => r(real(o)); });
        return name ? Promise.reject(new DOMException('test', name)) : real(o);
      };
    }, { fail, always, app, lang });
    const p = await c.newPage();
    const events = [];
    p.on('request', (r) => r.url().includes('/track') && events.push(r.postDataJSON()));
    await p.goto(`${BASE}/me/vesume/new?role=${roles[0].id}`);
    await p.fill('textarea', SCRIPT);
    await p.click('.narrow-page > .btn.primary');
    await p.waitForSelector('.recorder');
    return { p, c, events, name: `${app || 'web'}-${[].concat(fail)[0]}-${lang}` };
  };
  const ready = (p) => p.waitForSelector('.shutter:not([disabled])', { timeout: 8000 }).then(() => true, () => false);
  const box = async ({ p, name }) => {
    await p.waitForSelector('.cam-error', { timeout: 14000 });
    await p.screenshot({ path: `${SHOTS}/${name}.png` });
    return p.locator('.cam-error').innerText();
  };

  await Promise.all([
    (async () => {
      const s = await record({ fail: ['NotAllowedError'], always: true, app: 'ios' });
      const text = await box(s);
      check('iPhone app, refused: says where to allow it', /Open Settings/.test(text) && /NotAllowedError/.test(text), text);
      check('iPhone app, refused: Settings button', (await s.p.locator('.cam-error a').getAttribute('href')) === 'app-settings:');
      check('iPhone app, refused: no phone camera button, upload instead',
        (await s.p.locator('.cam-error input[capture]').count()) === 0 && (await s.p.locator('.cam-error input[type=file]').count()) === 1);
      check('the reason is reported', s.events.some((e) => e.name === 'camera_error' && e.source === 'app:NotAllowedError'), JSON.stringify(s.events));
      await s.p.evaluate(() => { window.allow(); document.dispatchEvent(new Event('visibilitychange')); });
      check('allowed in Settings and back: the camera opens by itself', (await ready(s.p)) && !(await s.p.locator('.cam-error').count()));
      await s.p.reload(); // iPhones close the app when the permission changes
      check('app closed meanwhile: the script is still there', (await s.p.inputValue('textarea')) === SCRIPT);
      const other = await s.c.newPage();
      await other.goto(BASE + '/me');
      await other.evaluate(() => { const d = JSON.parse(localStorage.getItem('jj-script')); localStorage.setItem('jj-script', JSON.stringify({ ...d, user: 1 })); });
      await other.goto(BASE + '/me/vesume/new');
      check("someone else's script is not shown", (await other.inputValue('textarea')) === '');
    })(),
    (async () => {
      const s = await record({ fail: ['NotAllowedError'], always: true, app: 'ios', lang: 'ar' });
      check('Arabic', /افتح الإعدادات/.test(await box(s)));
      await s.p.setInputFiles('.cam-error input[type=file]', sample);
      check('a video from the gallery goes on to review', await s.p.waitForSelector('.cam-review-actions .btn.lime', { timeout: 8000 }).then(() => true, () => false));
      check('and the message is gone', (await s.p.locator('.cam-error').count()) === 0);
    })(),
    (async () => {
      const text = await box(await record({ fail: ['NotAllowedError'], always: true, app: 'android', device: 'Pixel 7' }));
      check('Android app, refused: its own steps', /Permissions/.test(text), text);
    })(),
    (async () => {
      const s = await record({ fail: ['NotAllowedError'], always: true });
      const text = await box(s);
      check('browser, refused: website settings and the phone camera', /website settings/.test(text) && (await s.p.locator('.cam-error input[capture]').count()) === 1, text);
      await s.p.evaluate(() => window.allow());
      await s.p.click('.cam-error button');
      check('browser: Try again opens the camera', await ready(s.p));
    })(),
    (async () => {
      const text = await box(await record({ fail: ['NotAllowedError'], always: true, app: 'shortcut' }));
      check('Home Screen shortcut, refused: says so', /Home Screen shortcut/.test(text) && /NotAllowedError · shortcut/.test(text), text);
    })(),
    (async () => {
      const userAgent = devices['iPhone 14'].userAgent.replace(/ Version\/\S+| Safari\/\S+/g, '');
      const text = await box(await record({ fail: ['NotAllowedError'], always: true, app: 'other', userAgent }));
      check("inside another app, refused: says to use Safari", /Safari or Chrome/.test(text) && /· other app/.test(text), text);
    })(),
    (async () => {
      const s = await record({ fail: ['NotReadableError'] });
      check('camera still held a moment: opens on the second try', (await ready(s.p)) && !(await s.p.locator('.cam-error').count()));
    })(),
    (async () => {
      const s = await record({ fail: ['OverconstrainedError'] });
      check('camera can not give our size: opens with its own', await ready(s.p));
    })(),
    (async () => {
      const text = await box(await record({ fail: ['NotReadableError'], always: true, app: 'ios' }));
      check('camera busy: says to end the call', /End any call/.test(text), text);
    })(),
    (async () => {
      const text = await box(await record({ fail: 'missing' }));
      check('browser without a camera: says to use Safari or Chrome', /Safari or Chrome/.test(text), text);
    })(),
    (async () => {
      const s = await record({ fail: ['hang'] });
      const text = await box(s);
      check('no answer: says to tap Allow', /tap Allow/.test(text), text);
      await s.p.evaluate(() => window.answer());
      check('answered late: the camera opens', (await ready(s.p)) && !(await s.p.locator('.cam-error').count()));
    })(),
  ]);
  await browser.close();
  console.log(failures.length ? `FAILED: ${failures.length}` : 'OK');
  process.exit(failures.length ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
