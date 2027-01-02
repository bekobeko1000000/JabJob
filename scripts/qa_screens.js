// Opens every screen in App.tsx as a visitor, candidate and employer, in English and Arabic, on a small
// phone (320 x 568), a common Android phone (360 x 740) and a laptop, with one of everything in the data
// and awkward text (very long, mixed Arabic and English, HTML). On each it looks for: page errors, server
// errors, sideways scrolling, untranslated keys, English left in Arabic, controls without a name, scripts
// in text. With CLICK=1 it also presses every button and link on every screen.
//   NODE_PATH=$(npm root -g) OUT=/tmp/qa-screens node scripts/qa_screens.js     (local stack, JABJOB_BILLING=0)
const { chromium } = require('playwright');
const fs = require('fs');
const BASE = process.env.BASE_URL || 'http://localhost:8080';
const OUT = process.env.OUT || '/tmp/qa-screens';
const ONCE = '.match-screen .ghost, .deck-help .btn.primary';
const CLICK = process.env.CLICK === '1';
const ONLY = process.env.ONLY ? new RegExp(process.env.ONLY) : null;
if (!/localhost|127\.0\.0\.1/.test(BASE)) throw new Error('local stacks only');
fs.mkdirSync(OUT, { recursive: true });

const run = String(Date.now()).slice(-6);
const NASTY = '<img src=x onerror="window.__xss=1">';
const LONG = 'Mohamed-Abdelrahman El-Sayed محمد عبد الرحمن السيد';
const found = [];
const note = (kind, where, what) => { found.push({ kind, where, what }); };
const counts = { screens: 0, controls: 0 };

async function signUp(browser, n, role, name, company) {
  const c = await browser.newContext();
  const call = async (path, data) => {
    const url = BASE + '/api/jabjob' + path;
    const r = data === undefined ? await c.request.get(url, { headers: { 'X-JabJob': '1' } })
      : await c.request.post(url, { data, headers: { 'X-JabJob': '1' } });
    const body = await r.json().catch(() => ({}));
    if (!r.ok()) throw new Error(`${path} ${r.status()} ${JSON.stringify(body).slice(0, 200)}`);
    return body;
  };
  const phone = `+2011${run}${String(n).padStart(2, '0')}`;
  const { debug_code: code } = await call('/auth/otp/request', { phone });
  await call('/auth/otp/verify', { phone, code, role, name, company_name: company, consents: { terms: true, video: true, transfer: true } });
  return { c, call, phone };
}

async function upload(who, video, up, path) {
  const url = up.url.startsWith('http') ? up.url : BASE + up.url;
  await who.c.request.fetch(url, { method: up.method, headers: { ...up.headers, 'X-JabJob': '1' }, data: fs.readFileSync(process.env.VIDEO || '/tmp/qa.webm') });
  return who.call(path, { duration: 40 });
}

async function seed(browser) {
  const cat = await (await fetch(BASE + '/api/jabjob/catalog')).json();
  const role = cat.roles.find((r) => /receptionist/i.test(r.name)).id;
  const boss = await signUp(browser, 1, 'employer', LONG, `${NASTY} Grand International Hotels & Resorts فندق`);
  const jobs = [];
  for (const text of ['I need 2 receptionists in Dubai Marina, fluent English, full time, 9000 to 11000 AED per month',
    'I need 3 waiters in Cairo, full time, 6000 EGP per month']) {
    const { job } = await boss.call('/employer/jobs/chat', { message: text });
    await boss.call(`/employer/jobs/${job.id}/publish`, {});
    jobs.push((await boss.call(`/employer/jobs/${job.id}`)).job);
  }
  const people = [];
  for (const [i, name] of [LONG, `${NASTY} Sara`, 'Omar', 'Mona'].entries()) {
    const p = await signUp(browser, 10 + i, 'candidate', name);
    const { video, upload: up } = await p.call('/candidate/videos', { kind: 'vesume', role_id: role, script: `Hello ${NASTY} I am ready to work`, consent: true });
    await upload(p, video, up, `/candidate/videos/${video.id}/complete`);
    await p.call(`/candidate/videos/${video.id}/publish`, {});
    await p.call('/candidate/profile', { headline: `${NASTY} ${LONG} ${LONG}`.slice(0, 120) });
    people.push(p);
  }
  const token = jobs[0].share_url.split('/').pop();
  for (const p of people.slice(0, 3)) await p.call('/candidate/apply', { share_token: token });
  const apps = (await boss.call(`/employer/jobs/${jobs[0].id}/applicants`)).applicants;
  const day = new Date(Date.now() + 3 * 864e5).toISOString().slice(0, 10);
  await boss.call(`/employer/jobs/${jobs[0].id}/slots`, { slots: [{ start: `${day} 10:00:00` }, { start: `${day} 12:00:00` }] });
  const mine = {};
  for (const [i, p] of people.slice(0, 3).entries()) mine[i] = (await p.call('/candidate/applications')).applications[0].id;
  await boss.call(`/employer/applicants/${mine[0]}/move`, { to: 'shortlisted' });
  await boss.call(`/employer/applicants/${mine[0]}/move`, { to: 'round2' });
  await boss.call(`/employer/applicants/${mine[1]}/move`, { to: 'shortlisted' });
  await boss.call(`/employer/jobs/${jobs[0].id}/questions/send`, { applicant_ids: [mine[1]] }).catch((e) => note('seed', 'questions', e.message));
  await boss.call(`/chats/${mine[0]}`, { body: `${NASTY} ${LONG} see you at 10:00 مساءً` }).catch((e) => note('seed', 'chat', e.message));
  const itv = await boss.call(`/employer/applicants/${mine[0]}/interview`, {}).catch((e) => { note('seed', 'interview', e.message); return null; });
  await boss.call('/employer/company', { about: `${NASTY} ${LONG}` }).catch((e) => note('seed', 'company', e.message));
  const company = await boss.call('/employer/company').catch(() => null);
  const card = (await people[0].call('/candidate/profile'));
  const prof = card.profile || card;
  return { boss, people, jobs, token, mine, apps, itv, company, slug: prof.skill_card_slug };
}

const PROBE = () => {
  const out = { overflow: false, keys: [], english: [], noName: [], noLabel: [], noAlt: 0, small: [], xss: !!window.__xss, waiting: !!document.querySelector('.page-skeleton'), blank: (document.querySelector('main') || document.body).innerText.trim().length < 5 && !document.querySelector('video') };
  const d = document.documentElement;
  out.overflow = d.scrollWidth > d.clientWidth + 1;
  const visible = (e) => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const named = (e) => (e.getAttribute('aria-label') || e.title || e.innerText || (e.labels && [...e.labels].map((l) => l.innerText).join('')) || e.placeholder || [...e.querySelectorAll('img[alt],svg[aria-label]')].map((x) => x.alt || x.getAttribute('aria-label')).join('') || '').trim();
  for (const e of document.querySelectorAll('button,a[href],[role=button]')) if (visible(e) && !named(e)) out.noName.push(e.outerHTML.slice(0, 120));
  for (const e of document.querySelectorAll('input:not([type=hidden]),select,textarea')) if (visible(e) && !named(e) && !e.getAttribute('aria-labelledby')) out.noLabel.push(e.outerHTML.slice(0, 120));
  for (const e of document.querySelectorAll('img:not([alt])')) if (visible(e)) out.noAlt++;
  for (const e of document.querySelectorAll('button,a.btn,[role=button]')) { const r = e.getBoundingClientRect(); if (visible(e) && (r.width < 24 || r.height < 24)) out.small.push(`${Math.round(r.width)}x${Math.round(r.height)} ${named(e).slice(0, 30)}`); }
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) {
    const t = w.currentNode.textContent.trim(), p = w.currentNode.parentElement;
    if (!t || !p || !visible(p) || p.closest('script,style,.no-i18n')) continue;
    if (/^[a-z]+(_[a-z0-9]+)+$/.test(t) || /\{[a-z]+\}|\bundefined\b|\bNaN\b|Invalid Date|\[object/.test(t)) out.keys.push(t.slice(0, 80));
    if (d.lang === 'ar' && /[A-Za-z]{3,}/.test(t) && !/[\u0600-\u06FF]/.test(t)) out.english.push(t.slice(0, 60));
  }
  out.dir = d.dir; out.lang = d.lang;
  return out;
};

(async () => {
  const browser = await chromium.launch({ args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'] });
  const w = await seed(browser);
  const [j, j2] = w.jobs.map((x) => x.id);
  const itvId = w.itv?.interview?.id, itvToken = (w.itv?.interview?.join_url || w.itv?.interview?.link || '').split('/').pop();
  const slug = w.company?.company?.slug || w.company?.slug;
  const screens = {
    visitor: ['/', '/login?as=candidate', '/login?as=employer', '/jobs', '/privacy', '/terms', '/support', '/account', `/j/${w.token}`, `/card/${w.slug}`,
      slug && `/c/${slug}`, itvToken && `/i/${itvToken}`, '/stop/wrong', '/r/interview/wrong', '/j/wrong', '/card/wrong', '/c/wrong', '/i/wrong', '/no-such-page', '/me', '/employer'],
    candidate: ['/me', '/me/profile', '/me/vesume/new', '/me/applications', '/me/vesumes', '/me/alerts', '/me/record', '/me/clip', '/me/interested', '/me/viewers',
      '/me/boost', `/me/applications/${w.mine[0]}`, '/me/applications/999999', '/jobs', '/account', '/account/privacy', '/inbox', '/invite', '/messages', `/messages/${w.mine[0]}`,
      `/j/${w.token}`, `/j/${w.token}/interview`, '/employer'],
    answering: [`/me/applications/${w.mine[1]}`, `/me/applications/${w.mine[1]}/answer`],
    fresh: ['/me', '/me/profile', '/me/vesumes', '/me/applications', '/me/interested', '/inbox', '/messages', '/me/alerts'],
    employer: ['/employer', '/employer/jobs', '/employer/jobs/new', `/employer/jobs/${j}`, `/employer/jobs/${j}/chat`, `/employer/jobs/${j}/deck`, `/employer/jobs/${j}/pipeline`,
      `/employer/jobs/${j}/shortlist`, `/employer/jobs/${j2}/shortlist`, `/employer/jobs/${j2}/deck`, '/employer/jobs/999999', '/employer/company', '/employer/team', '/employer/talent', itvId && `/employer/interviews/${itvId}`,
      '/employer/calendar', '/employer/plan', '/account', '/account/privacy', '/inbox', '/invite', '/messages', `/messages/${w.mine[0]}`, '/me'],
    newEmployer: ['/employer', '/employer/jobs', '/employer/talent', '/employer/calendar', '/employer/company', '/messages', '/inbox', '/employer/plan'],
  };
  const people = { visitor: null, candidate: w.people[0], answering: w.people[1], employer: w.boss,
    fresh: await signUp(browser, 50, 'candidate', 'New Person'), newEmployer: await signUp(browser, 51, 'employer', 'New Boss', 'New Co') };
  const sizes = CLICK ? [['360', 360, 740]] : [['320', 320, 568], ['360', 360, 740], ['1280', 1280, 800]];
  const langs = CLICK ? [process.env.LANG2 || 'en'] : ['en', 'ar'];
  const jobs = [];
  for (const who of Object.keys(screens).filter((x) => !process.env.WHO || process.env.WHO.split(',').includes(x))) for (const lang of langs) for (const size of sizes) jobs.push({ who, lang, size });

  const work = async () => {
    for (let job = jobs.shift(); job; job = jobs.shift()) {
      const { who, lang, size: [label, width, height] } = job;
      const state = people[who] ? await people[who].c.storageState() : undefined;
      const ctx = await browser.newContext({ storageState: state, viewport: { width, height }, isMobile: width < 700, hasTouch: width < 700,
        locale: lang === 'ar' ? 'ar-EG' : 'en-US', timezoneId: 'Africa/Cairo', permissions: ['camera', 'microphone'] });
      await ctx.addInitScript((l) => { localStorage.setItem('jj_lang', l); localStorage.setItem('jj_tour_done', '1'); }, lang);
      const page = await ctx.newPage();
      let where = '';
      page.on('pageerror', (e) => note('page error', where, e.message.slice(0, 200)));
      page.on('console', (m) => m.type() === 'error' && !/Failed to load resource|ERR_BLOCKED|net::/.test(m.text()) && note('console error', where, m.text().slice(0, 250)));
      page.on('response', (r) => r.status() >= 500 && note('server error', where, `${r.status()} ${new URL(r.url()).pathname}`));
      page.on('dialog', (d) => (d.type() === 'beforeunload' ? d.accept() : d.dismiss()).catch(() => {})); // leave the interview room when it asks
      for (const path of screens[who].filter(Boolean)) {
        if (ONLY && !ONLY.test(path)) continue;
        where = `${who} ${lang} ${label} ${path}`;
        const open = async () => { await page.goto(BASE + path, { waitUntil: 'domcontentloaded' }); await page.waitForLoadState('networkidle', { timeout: 6000 }).catch(() => {}); await page.waitForTimeout(250);
          // The one-time match and deck help screens cover the page until they are closed
          if (CLICK) for (let k = 0; k < 5 && await page.locator(ONCE).count(); k++) { await page.locator(ONCE).first().click({ timeout: 1500 }).catch(() => {}); await page.waitForTimeout(200); } };
        try { await open(); } catch (e) { note('did not open', where, e.message.slice(0, 120)); continue; }
        counts.screens++;
        const p = await page.evaluate(PROBE);
        if (p.overflow) note('sideways scroll', where, '');
        if (p.xss) note('SCRIPT RAN', where, '');
        if (p.waiting) note('never loads', where, '');
        if (p.blank) note('blank screen', where, '');
        if (p.dir !== (lang === 'ar' ? 'rtl' : 'ltr')) note('direction', where, p.dir);
        for (const k of ['keys', 'noName', 'noLabel', 'small']) for (const x of new Set(p[k])) note(k, where, x);
        if (p.noAlt) note('no alt', where, String(p.noAlt));
        if (p.english.length) note('english', where, JSON.stringify([...new Set(p.english)].slice(0, 14)));
        if (!CLICK && (label === '320' || label === '1280')) await page.screenshot({ path: `${OUT}/${who}-${lang}-${label}-${path.replace(/[^a-z0-9]+/gi, '_')}.png` });
        if (CLICK) {
          const sel = 'button:visible, a[href]:visible, [role=button]:visible, select:visible, input[type=checkbox]:visible';
          const n = Math.min(await page.locator(sel).count(), 45);
          for (let i = 0; i < n; i++) {
            const el = page.locator(sel).nth(i);
            const name = ((await el.getAttribute('aria-label', { timeout: 500 }).catch(() => '')) || (await el.innerText({ timeout: 500 }).catch(() => '')) || '').trim().slice(0, 40);
            if (/sign out|log out|^delete my account|تسجيل الخروج/i.test(name)) continue;
            const href = await el.getAttribute('href', { timeout: 500 }).catch(() => null);
            if (href && /^(https?:|mailto:|tel:)/.test(href)) { counts.controls++; continue; }
            where = `${who} ${lang} ${path} -> [${name || href || i}]`;
            try { await el.click({ timeout: 1500 }); } catch {
              // Under the next card of a deck is fine; anything else is a finding
              const over = await el.evaluate((e) => { const r = e.getBoundingClientRect(); const t = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
                return e.closest('.swipe-card.under') ? 'card below' : !t ? 'off screen' : t.closest('[role=dialog],[aria-modal]') ? 'pop-up' : String(t.className.baseVal ?? t.className) || t.tagName; }, null, { timeout: 500 }).catch(() => 'gone');
              if (!['card below', 'gone'].includes(over) && await el.isEnabled().catch(() => false)) note('could not press', where, over);
            }
            counts.controls++;
            await page.waitForTimeout(150);
            const after = await page.evaluate(() => ({ text: document.body.innerText.trim().length, xss: !!window.__xss, bad: (document.body.innerText.match(/\bundefined\b|\bNaN\b|Invalid Date|\[object/) || [''])[0] })).catch(() => null);
            if (after && after.text < 5) note('blank screen', where, '');
            if (after?.bad) note('keys', where, after.bad);
            if (after?.xss) note('SCRIPT RAN', where, '');
            for (const extra of ctx.pages().slice(1)) await extra.close().catch(() => {});
            await open().catch(() => {});
          }
        }
      }
      await ctx.close();
    }
  };
  await Promise.all(Array.from({ length: Number(process.env.WORKERS || 4) }, work));
  await browser.close();
  fs.writeFileSync(`${OUT}/found${CLICK ? '-click' : ''}.json`, JSON.stringify({ counts, found }, null, 1));
  const by = {};
  for (const f of found) (by[f.kind] ||= []).push(f);
  console.log(JSON.stringify(counts));
  for (const [k, v] of Object.entries(by)) console.log(`${k}: ${v.length}`);
  const bad = found.filter((f) => !['english', 'small'].includes(f.kind));
  console.log(bad.length ? 'FAILED' : 'OK');
  process.exit(bad.length ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(2); });
