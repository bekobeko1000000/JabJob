// The employer posts a job as slides: their own description in, change slides, add a question, publish, edit the live job.
// AR=1 runs it in Arabic, DESKTOP=1 on a wide screen. The assistant's rewrite is faked (no Claude key needed);
// everything else goes to the server.
const { chromium, devices } = require('playwright');
const BASE = process.env.BASE_URL || 'http://localhost:4173';
const SHOTS = process.env.SHOTS || '/tmp/shots';
const AR = !!process.env.AR;
const sfx = String(Date.now()).slice(-6);
const JD = AR
  ? 'محتاجين مسؤول عمليات لمخزننا في المعادي، دوام كامل، من 12,000 لـ 15,000 جنيه في الشهر.\n- تشغيل الشيفت الصباحي ومراجعة كل توريد\n- تدريب الموظفين الجداد وعمل جدول الأسبوع مع مدير الفرع\n- تقرير بالنواقص كل يوم خميس\nالشغل ستة أيام في الأسبوع والمدير المباشر هو مدير العمليات في الشركة، والبداية الشهر الجاي إن شاء الله.'
  : 'Operations executive for our warehouse in Maadi, full time, 12,000 to 15,000 EGP a month.\n- Run the morning shift and check every delivery against the order\n- Train new staff and plan the weekly rota with the branch manager\n- Report missing stock every Thursday\nSix days a week, reporting to the operations manager.';

(async () => {
  const errors = [];
  const check = (ok, what) => { if (!ok) errors.push(what); };
  const browser = await chromium.launch({ args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'] });
  const size = process.env.DESKTOP ? { viewport: { width: 1280, height: 860 } } : { ...devices['iPhone 15 Pro'], viewport: { width: 393, height: 852 } };
  const ctx = await browser.newContext({ ...size, serviceWorkers: 'block' });
  if (AR) await ctx.addInitScript(() => localStorage.setItem('jj_lang', 'ar'));
  if (process.env.DARK) await ctx.addInitScript(() => localStorage.setItem('jj-theme', 'dark'));
  const p = await ctx.newPage();
  p.setDefaultTimeout(8000);
  p.on('pageerror', (e) => errors.push('pageerror ' + e.message));
  const cdp = process.env.DESKTOP ? null : await ctx.newCDPSession(p);
  await cdp?.send('Emulation.setSafeAreaInsetsOverride', { insets: { top: 59, bottom: 34 } });
  const shot = async (n) => {
    await p.waitForTimeout(700);
    const m = await p.evaluate(() => ({ wide: document.documentElement.scrollWidth - document.documentElement.clientWidth, tall: document.documentElement.scrollHeight - innerHeight }));
    if (m.wide > 1) errors.push('overflow on ' + n);
    if (/slide/.test(n) && m.tall > 1) errors.push(`${n} is ${m.tall}px taller than the screen`);
    await p.screenshot({ path: `${SHOTS}/${n}.png` });
  };
  const open = async (i) => { await p.locator('.slide-dots button').nth(i).click(); await p.waitForSelector(`.slide:nth-child(${i + 1}):not([inert])`); };
  const settled = () => p.waitForFunction(() => /^(Saved|اتحفظ)$/.test(document.querySelector('.slide-head [role=status]')?.textContent || ''));
  const job = () => p.evaluate(async (id) => (await (await fetch(`/api/jabjob/employer/jobs/${id}`, { headers: { 'X-JabJob': '1' } })).json()).job, p.url().match(/jobs\/(\d+)/)[1]);
  try {
    await p.goto(`${BASE}/login?as=employer`);
    await p.fill('input[type=tel]', '+97156' + sfx + '4');
    await p.click('form button.whatsapp');
    await p.waitForSelector('.consent-check');
    const text = p.locator('form input:not([type=checkbox]):not([type=tel])');
    await text.nth(0).fill('Rana Test');
    await text.nth(1).fill('Slides Hotel');
    for (const box of await p.locator('.consent-check input[required]').all()) await box.check();
    await p.locator('button.btn.primary').last().click();
    await p.waitForSelector('.dashboard');

    await p.goto(`${BASE}/employer/jobs/new`);
    await p.waitForSelector('.slides-page.start textarea');
    await shot('slide-00-start');
    await p.fill('.slides-page.start textarea', JD);
    await p.locator('.slides-page.start .btn.big').click();
    await p.waitForSelector('.slide-track');
    await shot('slide-01-job');
    await open(1);
    const jd = await p.inputValue('.slide:not([inert]) textarea');
    check(jd.includes(AR ? 'النواقص' : 'missing stock'), 'their own description was not kept: ' + jd);
    await shot('slide-02-description');

    // change by saying it, undo, change again
    let asked = null;
    await p.route(/\/write(\?|$)/, async (r) => {
      asked = r.request().postDataJSON();
      if (asked.part === 'description') return r.fulfill({ json: { text: asked.text + (AR ? '\n- الجمعة إجازة' : '\n- Fridays are off') } });
      if (process.env.REAL_QUESTION) return r.continue();
      return r.fulfill({ json: { text: AR ? 'لو توريد وصل ناقص قبل الشيفت بنص ساعة، هتعمل إيه خطوة بخطوة؟' : 'A delivery arrives with items missing half an hour before the shift. What do you do, step by step?' } });
    });
    const change = p.locator('.slide:not([inert]) .slide-change');
    await change.locator('input').fill(AR ? 'زوّد إن الجمعة إجازة' : 'add that Fridays are off');
    await change.locator('button:not(.icon-only)').last().click();
    await p.waitForSelector('.slide-changed');
    await shot('slide-03-description-changed');
    await p.click('.slide-changed .link');
    check(await p.inputValue('.slide:not([inert]) textarea') === jd, 'undo did not bring the text back');
    await p.locator('.slide:not([inert]) textarea').fill(jd + '\n- Extra line');
    await settled();
    check((await job()).description.includes('Extra line'), 'typed change not saved');

    await open(2);
    await p.locator('.slide:not([inert]) textarea').first().fill(AR ? 'خبرة سنتين في المخازن\nإكسل كويس' : '2 years in a warehouse\nGood Excel');
    await shot('slide-04-requirements');
    await p.click('.slide-nav .btn.primary');                       // Next
    await p.waitForSelector('.slide:nth-child(4):not([inert])');
    await shot('slide-05-question');

    // new question slide: it opens in the same place, ready to amend
    const n = (await job()).questions.length;
    await open(3 + n);
    await p.locator('.slide:not([inert]) textarea').fill(AR ? 'توريد ناقص' : 'missing delivery');
    await shot('slide-06-new-question');
    await p.locator('.slide:not([inert]) .btn.primary').click();
    await p.waitForFunction((c) => document.querySelectorAll('.slide').length === c, n + 6);
    await shot('slide-07-question-written');
    check(asked.part === 'question' && asked.others.length === n, 'question request was wrong ' + JSON.stringify(asked));
    const q = p.locator('.slide:not([inert]) textarea');
    await q.fill((await q.inputValue()) + ' (amended)');
    await settled();
    let j = await job();
    check(j.questions.length === n + 1 && j.questions[n].text.endsWith('(amended)'), 'question not saved: ' + JSON.stringify(j.questions));
    check(j.requirements.length === 2, 'requirements not saved');
    // delete the first question
    await open(3);
    await p.click('.slide-head .icon-btn');
    await settled();
    check((await job()).questions.length === n, 'question not deleted');

    // a finger swipe goes to the next slide, like the button
    if (cdp) {
      await p.waitForTimeout(600);
      const touch = (type, x) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: x === undefined ? [] : [{ x: AR ? 393 - x : x, y: 400 }] });
      await touch('touchStart', 320);
      for (let x = 300; x >= 60; x -= 20) { await touch('touchMove', x); await p.waitForTimeout(16); }
      await touch('touchEnd');
      await p.waitForSelector('.slide:nth-child(5):not([inert])');
    }
    const off = () => p.evaluate(() => { const t = document.querySelector('.slide-track'); return Math.abs(t.scrollLeft) % t.clientWidth; });
    await p.waitForTimeout(700);
    check(await off() < 1, 'a slide rests off its place by ' + await off());

    await p.locator('.slide-dots button').last().click();
    await p.waitForSelector('.slide:not([inert]) .slide-list, .slide:not([inert]) > .slide-list');
    await shot('slide-08-check');
    await p.click('.slide-nav .btn.primary');
    await p.waitForURL(/\/employer\/jobs\/\d+$/);
    j = await job();
    check(j.state === 'published', 'not published: ' + j.state);

    // live job: nothing changes until it is saved
    await p.goto(p.url() + '/chat');
    await p.waitForSelector('.slide-track');
    await p.locator('.slide:not([inert]) input').first().fill('Night operations lead');
    await shot('slide-09-live-job');
    check((await job()).title !== 'Night operations lead', 'a live job changed before saving');
    await p.locator('.slide-nav .btn:not(.primary):not(.icon-only)').click();
    await p.waitForURL(/\/employer\/jobs\/\d+$/);
    check((await job()).title === 'Night operations lead', 'live change not saved');
  } catch (e) {
    errors.push(e.message);
    await p.screenshot({ path: `${SHOTS}/failed.png` });
  }
  await browser.close();
  console.log(errors.length ? 'PROBLEMS\n' + errors.join('\n') : 'OK');
  process.exit(errors.length ? 1 : 0);
})();
