// Builds the store screenshots and the Play feature graphic from raw app screens.
//   node store/tools/compose.js <raw-dir> <out-dir>
// Raw screens are 1290x2796 iPhone captures (store/tools/store-shots.js, see store/listing.md). Output is JPEG (stores
// reject PNGs with transparency; JPEG has none and keeps files small).
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const [RAW, OUT] = [process.argv[2] || '/tmp/store-raw', process.argv[3] || path.join(__dirname, '..')];
const ROOT = path.join(__dirname, '..', '..');
const FONTS = path.join(ROOT, 'web/node_modules');
const font = (fam, file, w = 400, st = 'normal') =>
  `@font-face{font-family:'${fam}';src:url('data:font/woff2;base64,${fs.readFileSync(path.join(FONTS, file)).toString('base64')}') format('woff2');font-weight:${w};font-style:${st}}`;
const CSS_FONTS = [
  font('Serif', '@fontsource/instrument-serif/files/instrument-serif-latin-400-normal.woff2'),
  font('Serif', '@fontsource/instrument-serif/files/instrument-serif-latin-400-italic.woff2', 400, 'italic'),
  font('Sans', '@fontsource-variable/inter-tight/files/inter-tight-latin-wght-normal.woff2', '100 900'),
  font('Arabic', '@fontsource/ibm-plex-sans-arabic/files/ibm-plex-sans-arabic-arabic-400-normal.woff2', 400),
  font('Arabic', '@fontsource/ibm-plex-sans-arabic/files/ibm-plex-sans-arabic-arabic-700-normal.woff2', 700),
  font('Naskh', '@fontsource/noto-naskh-arabic/files/noto-naskh-arabic-arabic-700-normal.woff2', 700),
].join('\n');
const MARK = fs.readFileSync(path.join(ROOT, 'web/public/favicon.svg'), 'utf8');
const MARK_LIGHT = MARK.replaceAll('#17202B', '#F3EEE4');

// Studio palette
const THEMES = {
  ink: { bg: '#141310', fg: '#F3EEE4', em: '#C6F432', sub: '#BDB5A6', mark: MARK_LIGHT },
  cream: { bg: '#F3EEE4', fg: '#141310', em: '#2B35FF', sub: '#6E685C', mark: MARK },
  cobalt: { bg: '#2B35FF', fg: '#FFFFFF', em: '#C6F432', sub: '#D9DCFF', mark: MARK_LIGHT },
  lime: { bg: '#C6F432', fg: '#141310', em: '#2B35FF', sub: '#3B4410', mark: MARK },
};

const SLIDES = {
  en: [
    ['en/03-vesume-recording-teleprompter', 'ink', 'No CV. <em>Just you.</em>', 'Record a one-minute video. A teleprompter keeps you on track.'],
    ['en-jobs-swipe', 'cream', 'Swipe into your <em>next job</em>', 'Jobs near you. Apply with one tap.'],
    ['en-deck-fresh', 'cobalt', 'Hire with <em>a swipe</em>', 'Right to shortlist. Left to pass.'],
    ['en-job-chat', 'cream', 'Post a job by <em>chatting</em>', 'JabJob writes the job card and the interview questions.'],
    ['en/09-video-reply-question', 'ink', 'Interviews on <em>video</em>', 'Shortlisted candidates answer your questions on camera.'],
    ['en/11-candidate-round2-booked', 'lime', 'Book the <em>interview</em>', 'Pick a time in the app and get hired faster.'],
  ],
  ar: [
    ['ar-camera', 'ink', 'من غير سي في. <em>إنت وبس.</em>', 'صوّر فيديو دقيقة، ومعاك ملقّن يمشّي معاك الكلام.'],
    ['ar-jobs-swipe', 'cream', 'اسحب لشغلك <em>الجاي</em>', 'وظايف قريبة منك، وقدّم بضغطة واحدة.'],
    ['ar-deck', 'cobalt', 'عيّن <em>بسحبة</em>', 'يمين للقايمة المختصرة، شمال للرفض.'],
    ['ar-script', 'cream', 'اكتب كلامك <em>واتصوّر</em>', 'السكريبت يظهر قدامك وانت بتسجّل.'],
    ['ar-home', 'ink', 'كل حاجة <em>في مكان واحد</em>', 'فيديوهاتك وطلباتك وقوة البروفايل.'],
    ['ar-employer-dashboard', 'lime', 'لوحة <em>صاحب الشغل</em>', 'المرشحين والمقابلات والوظايف قدامك.'],
  ],
};

const SIZES = {
  'apple-6.9in': [1320, 2868],
  'apple-6.5in': [1284, 2778],
  'google-play-phone': [1080, 1920],
};

function slideHtml(W, H, img, theme, title, sub, lang) {
  const t = THEMES[theme];
  const rtl = lang === 'ar';
  const s = W / 1320; // scale unit
  const tall = H / W > 2;
  const head = tall ? 0.235 * H : 0.25 * H;
  const phoneW = Math.min(W * (tall ? 0.80 : 0.62), ((H - head) * 0.98) * 1290 / 2796);
  const phoneH = phoneW * 2796 / 1290;
  const bez = phoneW * 0.028;
  const titleSize = (tall ? 120 : 104) * s * (rtl ? 0.9 : 1);
  return `<!doctype html><html dir="${rtl ? 'rtl' : 'ltr'}"><head><meta charset="utf-8"><style>${CSS_FONTS}
  *{margin:0;padding:0;box-sizing:border-box}
  body{width:${W}px;height:${H}px;background:${t.bg};overflow:hidden;position:relative;font-family:${rtl ? "'Arabic'" : "'Sans'"},sans-serif;color:${t.fg}}
  .head{position:absolute;top:${(tall ? 120 : 70) * s}px;left:${90 * s}px;right:${90 * s}px;text-align:center}
  .mark{width:${(tall ? 86 : 70) * s}px;height:${(tall ? 86 : 70) * s}px;margin:0 auto ${28 * s}px}
  .mark svg{width:100%;height:100%}
  h1{font-family:${rtl ? "'Arabic'" : "'Serif'"};font-weight:${rtl ? 700 : 400};font-size:${titleSize}px;line-height:${rtl ? 1.25 : 1.0};letter-spacing:${rtl ? 0 : -1.5 * s}px}
  h1 em{font-style:${rtl ? 'normal' : 'italic'};color:${t.em}}
  p{margin-top:${26 * s}px;font-size:${(tall ? 52 : 46) * s}px;line-height:1.3;color:${t.sub};font-weight:${rtl ? 400 : 500}}
  .phone{position:absolute;border-radius:${phoneW * 0.13}px;background:#0b0b0a;padding:${bez}px;box-shadow:0 ${40 * s}px ${90 * s}px rgba(0,0,0,.28), 0 0 0 ${3 * s}px rgba(255,255,255,.08)}
  .screen{width:100%;height:100%;border-radius:${phoneW * 0.105}px;overflow:hidden;display:flex;flex-direction:column;background:#F3EEE4}
  .sb{flex:none;height:${phoneW * 0.115}px;display:flex;align-items:center;justify-content:space-between;padding:0 ${phoneW * 0.085}px;font-family:'Sans';font-weight:600;font-size:${phoneW * 0.04}px;position:relative}
  .sb .isl{position:absolute;left:50%;top:${phoneW * 0.028}px;transform:translateX(-50%);width:${phoneW * 0.3}px;height:${phoneW * 0.085}px;border-radius:99px;background:#000}
  .sb i{display:inline-block;width:${phoneW * 0.06}px;height:${phoneW * 0.028}px;border:${phoneW * 0.004}px solid currentColor;border-radius:${phoneW * 0.008}px;position:relative}
  .sb i::after{content:'';position:absolute;inset:${phoneW * 0.003}px;right:20%;background:currentColor;border-radius:1px}
  .screen img{width:100%;flex:none;display:block}
  </style></head><body>
  <div class="head"><div class="mark">${t.mark}</div><h1>${title}</h1><p>${sub}</p></div>
  <div class="phone"><div class="screen"><div class="sb" dir="ltr"><span>9:41</span><div class="isl"></div><span><i></i></span></div><img src="data:image/png;base64,${fs.readFileSync(img).toString('base64')}"></div></div>
  <script>
  (() => {
  // place the phone under the headline; let it run off the bottom edge a little
  const head = document.querySelector('.head').getBoundingClientRect();
  const pTop = head.bottom + ${(tall ? 80 : 50) * s};
  const avail = ${H} - pTop + ${phoneW * 0.06};
  let w = Math.min(${W * (tall ? 0.84 : 0.66)}, avail * 1290 / 2796 / 1.04);
  const ph = document.querySelector('.phone');
  ph.style.cssText += ';width:' + w + 'px;height:' + avail + 'px;left:' + (${W} - w) / 2 + 'px;top:' + pTop + 'px';
  const im = document.querySelector('.screen img');
  im.decode().then(() => { const c = document.createElement('canvas'); c.width = c.height = 4; const x = c.getContext('2d');
    x.drawImage(im, 0, 0, 40, 40, 0, 0, 4, 4); const [r, g, b] = x.getImageData(1, 1, 1, 1).data;
    const sb = document.querySelector('.sb'); sb.style.background = 'rgb(' + r + ',' + g + ',' + b + ')'; sb.style.color = (r + g + b) / 3 > 128 ? '#141310' : '#fff';
    document.body.dataset.ready = 1; });
  })();
  </script>
  </body></html>`;
}

function featureHtml(lang, shots) {
  const rtl = lang === 'ar';
  const imgs = shots.map((f) => `data:image/png;base64,${fs.readFileSync(f).toString('base64')}`);
  const title = rtl ? 'من غير سي في. <em>إنت وبس.</em>' : 'No CV. <em>Just you.</em>';
  const sub = rtl ? 'ورّي مهارتك في فيديو قصير واتعيّن أسرع.' : 'Show your skill in a short video. Get hired faster.';
  return `<!doctype html><html dir="ltr"><head><meta charset="utf-8"><style>${CSS_FONTS}
  *{margin:0;padding:0;box-sizing:border-box}
  body{width:1024px;height:500px;background:#F3EEE4;overflow:hidden;position:relative;font-family:${rtl ? "'Arabic'" : "'Sans'"};color:#141310}
  .txt{position:absolute;top:0;bottom:0;${rtl ? 'right' : 'left'}:64px;width:470px;display:flex;flex-direction:column;justify-content:center}
  .brand{display:flex;align-items:center;gap:14px;margin-bottom:26px}
  .brand svg{width:58px;height:58px}
  .brand b{font-family:'Sans';font-weight:700;font-size:34px;letter-spacing:-.5px}
  h1{font-family:${rtl ? "'Arabic'" : "'Serif'"};font-weight:${rtl ? 700 : 400};font-size:${rtl ? 58 : 76}px;line-height:${rtl ? 1.2 : .98};letter-spacing:${rtl ? 0 : -1}px}
  h1 em{font-style:${rtl ? 'normal' : 'italic'};color:#2B35FF}
  p{margin-top:18px;font-size:22px;line-height:1.35;color:#6E685C;font-weight:500}
  .blob{position:absolute;${rtl ? 'left' : 'right'}:-80px;top:-60px;width:560px;height:620px;border-radius:60px;background:#2B35FF;transform:rotate(${rtl ? 8 : -8}deg)}
  .ph{position:absolute;width:186px;height:403px;border-radius:26px;background:#0b0b0a;padding:6px;box-shadow:0 18px 40px rgba(0,0,0,.3)}
  .ph img{width:100%;height:100%;border-radius:21px;object-fit:cover;object-position:top}
  .p1{${rtl ? 'left' : 'right'}:236px;top:62px;transform:rotate(${rtl ? 5 : -5}deg)}
  .p2{${rtl ? 'left' : 'right'}:48px;top:36px;transform:rotate(${rtl ? -4 : 4}deg)}
  .lime{position:absolute;${rtl ? 'left' : 'right'}:200px;bottom:26px;width:76px;height:76px;border-radius:50%;background:#C6F432;display:grid;place-items:center;font-size:40px;font-weight:700}
  </style></head><body>
  <div class="blob"></div>
  <div class="ph p1"><img src="${imgs[0]}"></div><div class="ph p2"><img src="${imgs[1]}"></div>
  <div class="lime">✓</div>
  <div class="txt" dir="${rtl ? 'rtl' : 'ltr'}"><div class="brand">${MARK}<b>Jab Job</b></div><h1>${title}</h1><p>${sub}</p></div>
  </body></html>`;
}

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage(); page.on('pageerror', (e) => console.log('pageerror', e.message));
  for (const [size, [W, H]] of Object.entries(SIZES)) {
    for (const [lang, slides] of Object.entries(SLIDES)) {
      const dir = path.join(OUT, 'screenshots', lang, size);
      fs.mkdirSync(dir, { recursive: true });
      for (const [i, [img, theme, title, sub]] of slides.entries()) {
        await page.setViewportSize({ width: W, height: H });
        await page.setContent(slideHtml(W, H, path.join(RAW, img + '.png'), theme, title, sub, lang));
        await page.evaluate(() => document.fonts.ready); await page.waitForSelector('body[data-ready]', { state: 'attached' });
        await page.screenshot({ path: path.join(dir, `${String(i + 1).padStart(2, '0')}.jpg`), type: 'jpeg', quality: 90 });
      }
    }
  }
  fs.mkdirSync(path.join(OUT, 'graphics'), { recursive: true });
  for (const [lang, shots] of [['en', ['en/03-vesume-recording-teleprompter', 'en-deck-fresh']], ['ar', ['ar-camera', 'ar-deck']]]) {
    await page.setViewportSize({ width: 1024, height: 500 });
    await page.setContent(featureHtml(lang, shots.map((s) => path.join(RAW, s + '.png'))));
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({ path: path.join(OUT, 'graphics', `play-feature-graphic-${lang}-1024x500.png`) });
  }
  await browser.close();
  console.log('composed into', OUT);
})();
