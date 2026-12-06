// Store screenshots with clean demo data: seeds candidates with illustrated fake cameras, runs the
// main e2e flow with friendly names, then takes Arabic versions of the key screens.
const { chromium, devices } = require('playwright');
const { execFileSync } = require('child_process');
const fs = require('fs');
const BASE = process.env.BASE_URL || 'http://localhost:8080';
const IPHONE = { ...devices['iPhone 15 Pro Max'], viewport: { width: 430, height: 932 }, deviceScaleFactor: 3 };
const OUT = process.env.SHOTS || '/tmp/store-raw';
const CAM = process.env.CAM_DIR || '/tmp/ss'; // the .y4m files from store/tools/people.py
fs.mkdirSync(OUT, { recursive: true });
const sfx = String(Date.now()).slice(-5);
const SCRIPT_EN = 'Hello, my name is Sara. I have worked at the front desk of a Dubai Marina hotel for three years. I handle check-in, reservations and guest requests with a smile. I speak fluent English and Arabic.';

async function open(cam) {
  const browser = await chromium.launch({ args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', `--use-file-for-fake-video-capture=${CAM}/${cam}.y4m`] });
  const ctx = await browser.newContext({ ...IPHONE, permissions: ['camera', 'microphone'] });
  const p = await ctx.newPage();
  return { browser, p };
}
async function login(p, role, phone, name, company) {
  await p.goto(`${BASE}/login?as=${role}`);
  await p.fill('input[type=tel]', phone);
  await p.click('button:has-text("Send code")');
  await p.waitForSelector('text=Create account');
  await p.fill('label:has-text("Your name") input', name);
  if (company) await p.fill('label:has-text("Company name") input', company); else await p.check('label.check input');
  await p.click('button:has-text("Create account")');
}
const setLang = async (p, l) => { await p.evaluate((x) => localStorage.setItem('jj_lang', x), l); await p.reload(); await p.waitForTimeout(1200); };
const shot = (p, n) => p.screenshot({ path: `${OUT}/${n}.png` });

async function candidate(cam, name, script, i, shots) {
  const { browser, p } = await open(cam);
  await login(p, 'candidate', `+97155${sfx}${i}0`, name);
  await p.waitForURL(/\/me\/profile/);
  await p.click('.chip:text-is("Front desk receptionist")');
  await p.click('.chip:text-is("Front desk")');
  await p.locator('.lang-row', { hasText: 'English' }).locator('.chip:has-text("Fluent")').click();
  await p.locator('label:has-text("Area") select').selectOption({ label: 'Dubai Marina, Dubai' });
  await p.locator('label:has-text("Availability") select').selectOption('full_time');
  await p.click('button:has-text("Next")');
  await p.waitForURL(/vesume\/new/);
  if (shots) await setLang(p, 'ar');
  await p.fill('textarea', script);
  if (shots) await shot(p, 'ar-script');
  await p.click('button.btn.primary.block');
  await p.waitForSelector('.cam-prompt');
  await p.waitForTimeout(1500);
  await p.click('button.shutter:not([disabled])');
  await p.waitForSelector('.shutter.on');
  await p.waitForTimeout(3500);
  if (shots) await shot(p, 'ar-camera');
  await p.waitForTimeout(2000);
  await p.click('button.shutter.on');
  await p.click('.btn.lime');
  await p.waitForSelector('.btn.primary:not([disabled]) >> nth=-1', { timeout: 30000 });
  await p.waitForTimeout(500);
  await p.locator('button.btn.primary').last().click();
  await p.waitForURL(`${BASE}/me/vesumes`, { timeout: 30000 });
  if (shots) {
    await p.goto(`${BASE}/me`); await p.waitForSelector('.bento'); await p.waitForTimeout(1500); await shot(p, 'ar-home');
    await p.goto(`${BASE}/jobs`); await p.waitForTimeout(1000);
    await p.click('.segmented button >> nth=0'); await p.waitForSelector('.job-swipe-card'); await p.waitForTimeout(1200); await shot(p, 'ar-jobs-swipe');
  }
  await browser.close();
}

(async () => {
  const stage = process.env.STAGE || 'all';
  if (stage === 'all' || stage === 'seed') {
    const people = [['omar', 'Omar Khaled', 'Hi, I am Omar. Four years in hotel reception in Cairo and Dubai. I am calm under pressure and I speak English, Arabic and some French.'],
      ['mariam', 'Mariam Youssef', 'Hello, I am Mariam. I worked two years as a guest relations officer. I love helping guests and I speak fluent English and Arabic.'],
      ['ahmed', 'Ahmed Samir', 'Hi, I am Ahmed. I was a front office agent for three years. I know Opera, night audit and how to calm an upset guest.']];
    for (const [i, [cam, name, script]] of people.entries()) await candidate(cam, name, script, i + 1, false);
  }
  if (stage === 'all' || stage === 'e2e') {
    // the main flow with friendly names (EN screens)
    let src = fs.readFileSync(process.env.E2E || require('path').join(__dirname, '../../scripts/e2e.js'), 'utf8');
    src = src.replaceAll('Sara Test', 'Sara Ahmed').replaceAll('Rana Test', 'Rana Hassan').replaceAll('Marina Hotel Test', 'Marina Bay Hotel')
      .replace("'--use-fake-ui-for-media-stream',", `'--use-fake-ui-for-media-stream', '--use-file-for-fake-video-capture=${CAM}/sara.y4m',`)
      .replace(/I have worked at the front desk[^']*'/, SCRIPT_EN.split('Sara. ')[1] + "'");
    fs.writeFileSync('/tmp/ss/e2e-store.js', src);
    execFileSync('node', ['/tmp/ss/e2e-store.js'], { stdio: 'inherit', env: { ...process.env, MOBILE: 'iphone', SHOTS: OUT + '/en', NODE_PATH: process.env.NODE_PATH || '' } });
  }
  if (stage === 'all' || stage === 'ar') {
    // Arabic candidate screens (Nour), then an Arabic employer with a fresh deck
    if (!process.env.SKIP_NOUR) await candidate('nour', 'Nour Hassan', 'أهلًا، أنا نور. اشتغلت ثلاث سنين في استقبال فندق في دبي مارينا. بعمل تسجيل الدخول والحجوزات وبحل مشاكل الضيوف بابتسامة. بتكلم عربي وإنجليزي بطلاقة.', 5, true);
    const { browser, p } = await open('sara');
    await login(p, 'employer', `+97156${sfx}92`, 'Karim Adel', 'Nile Grand Hotel');
    await p.waitForURL(`${BASE}/employer`);
    await p.click('main a:has-text("New job")');
    await p.fill('.composer textarea', 'I need 2 receptionists for our Dubai Marina hotel, fluent English, start next month');
    await p.click('.composer button'); await p.waitForSelector('.msg.typing', { state: 'detached' });
    await p.fill('.composer textarea', 'Full time shifts, 9,000 to 11,000 AED per month');
    await p.click('.composer button'); await p.waitForSelector('.msg.typing', { state: 'detached' });
    await p.waitForSelector('button:has-text("Publish job")'); await p.waitForTimeout(800);
    await shot(p, 'en-job-chat');
    await p.click('button:has-text("Publish job")');
    await p.waitForSelector('text=Share kit');
    await p.click('a:has-text("Review candidates")');
    await p.waitForTimeout(4000); await shot(p, 'en-deck-fresh');
    await setLang(p, 'ar'); await p.waitForSelector('.swipe-card.top'); await p.waitForTimeout(1500);
    await shot(p, 'ar-deck');
    await p.goto(`${BASE}/employer`); await p.waitForTimeout(1500); await shot(p, 'ar-employer-dashboard');
    await browser.close();
    // English job swipe from a fresh candidate (no toasts on screen)
    const c = await open('sara');
    await login(c.p, 'candidate', `+97157${sfx}93`, 'Youssef Nabil');
    await c.p.waitForURL(/\/me\/profile/);
    await c.p.goto(`${BASE}/jobs`); await c.p.click('.segmented button:has-text("Swipe")');
    await c.p.waitForSelector('.job-swipe-card'); await c.p.waitForTimeout(1500);
    await shot(c.p, 'en-jobs-swipe'); await c.browser.close();
  }
  console.log('STORE SHOTS OK', OUT);
})().catch((e) => { console.error('FAILED', e.message.slice(0, 400)); process.exit(1); });
