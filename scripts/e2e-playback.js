// A new recording must play straight away, and a video the phone can't play must start by itself
// once the server's MP4 copy is ready. Runs as an iPhone-sized screen that says it is Safari.
//   node scripts/e2e-playback.js   (stack from docker-compose.yml; needs ffmpeg)
// The test browser has no H.264, so the server's MP4 copy is replaced by a small WebM file.
const { chromium, devices } = require('playwright');
const { execFileSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
const BASE = process.env.BASE_URL || 'http://localhost:8080';
const SHOTS = process.env.SHOTS || fs.mkdtempSync(path.join(os.tmpdir(), 'playback-'));
const check = (ok, what) => { if (!ok) throw new Error('FAILED: ' + what); console.log('ok  ' + what); };

(async () => {
  const sample = path.join(SHOTS, 'sample.webm');
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=s=180x320:d=20', '-c:v', 'libvpx', sample]);
  const browser = await chromium.launch({ args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'] });
  const ctx = await browser.newContext({ ...devices['iPhone 15 Pro'], permissions: ['camera', 'microphone'] });
  await ctx.addInitScript(() => Object.defineProperty(navigator, 'vendor', { get: () => 'Apple Computer, Inc.' }));
  const p = await ctx.newPage();
  let convertedReady = false;
  const mimes = [];
  await p.route('**/jabjob-videos/**', async (r) => {
    if (r.request().method() !== 'GET') return r.continue();
    if (/\.jpg\?/.test(r.request().url())) return r.continue();
    return convertedReady ? r.fulfill({ path: sample, contentType: 'video/webm' }) : r.fulfill({ status: 200, contentType: 'video/mp4', body: 'not a video' });
  });
  await p.route('**/videos/*/link**', async (r) => {
    const res = await r.fetch();
    const data = await res.json();
    if (!convertedReady) data.processing = 'pending';
    return r.fulfill({ response: res, json: data });
  });
  p.on('request', (r) => r.method() === 'POST' && /candidate\/videos\?/.test(r.url()) && mimes.push(r.postDataJSON().mime_type));

  await p.goto(`${BASE}/login?as=candidate`);
  await p.fill('input[type=tel]', '+97155' + String(Date.now()).slice(-7));
  await p.click('button:has-text("Send code")');
  await p.waitForSelector('text=Create account');
  await p.fill('label:has-text("Your name") input', 'Play Test');
  for (const box of await p.locator('.consent-check input[required]').all()) await box.check();
  await p.click('button:has-text("Create account")');
  await p.waitForURL(/\/me/);

  await p.goto(`${BASE}/me/vesume/new?role=1`);
  await p.click('button:has-text("Record without")');
  await p.click('button.shutter:not([disabled])');
  await p.waitForSelector('.shutter.on');
  await p.waitForTimeout(6000);
  await p.click('button.shutter.on');
  await p.waitForSelector('.cam-review-actions');
  const state = (sel) => p.$eval(sel, (v) => ({ paused: v.paused, time: v.currentTime, err: v.error?.code || 0 }));
  const moving = async (sel) => { const a = await state(sel); await p.waitForTimeout(700); const b = await state(sel); return b.time > a.time && !b.err; };
  check(await moving('video.preview'), 'the take plays by itself on the review screen');
  await p.click('.camfull .tap-play');
  check((await state('video.preview')).paused, 'a tap pauses it');
  await p.screenshot({ path: `${SHOTS}/1-take-review.png` });
  await p.click('.camfull .tap-play');
  check(await moving('video.preview'), 'the play button starts it again');

  await p.click('button:has-text("Use this take")');
  await p.waitForSelector('button:has-text("Publish Vesume")', { timeout: 30000 });
  check(mimes[0] === 'video/mp4', 'an iPhone records MP4');
  await p.$eval('.player video', (v) => { v.muted = true; return v.play(); });
  check(await moving('.player video'), 'after the upload it plays at once, before the server has converted it');
  await p.screenshot({ path: `${SHOTS}/2-after-upload.png` });

  await p.click('button:has-text("Publish Vesume")');
  await p.waitForURL(/\/me\/vesumes/);
  await p.waitForSelector('.video-empty:has-text("being prepared")');
  check(true, 'a file the phone cannot play says it is being prepared');
  await p.screenshot({ path: `${SHOTS}/3-being-prepared.png` });
  convertedReady = true;
  await p.waitForSelector('.player video', { timeout: 20000 });
  await p.$eval('.player video', (v) => { v.muted = true; return v.play(); });
  check(await moving('.player video'), 'it appears and plays by itself once the MP4 copy is ready');
  console.log('screenshots in ' + SHOTS);
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
