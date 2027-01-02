import { useEffect, useRef, useState } from 'react';
import { Copy, Download, PartyPopper, Share2 } from 'lucide-react';
import { api, track } from '../api';
import { saveFile, shareFile } from '../native';
import { useI18n } from '../i18n';
import { NAVY, RED, SMILE, WORD, WORD_DOT } from './Logo';
import { useToast } from './ui';
import { copyText } from '../text';

interface Card { first_name: string; job: string; employer: string | null; link: string; days: number | null }

const W = 1080;
const H = 1920;

/** "I got hired via JabJob": a story-size image the candidate can post on Instagram, TikTok or
 *  WhatsApp Status. Only facts from the application; the company is left out for confidential jobs. */
export default function HiredCard({ appId }: { appId: number }) {
  const { t, lang } = useI18n();
  const toast = useToast();
  const [card, setCard] = useState<Card | null>(null);
  const [img, setImg] = useState<string>('');
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => { api<{ card: Card }>(`/candidate/applications/${appId}/hired-card`).then((o) => setCard(o.card)).catch(() => {}); }, [appId]);

  useEffect(() => {
    if (!card || !canvas.current) return;
    let alive = true;
    document.fonts.ready.then(() => {
      if (!alive || !canvas.current) return;
      draw(canvas.current, card, t, lang === 'ar');
      setImg(canvas.current.toDataURL('image/png'));
    });
    return () => { alive = false; };
  }, [card, t, lang]);

  if (!card) return null;
  const caption = t('hired_caption').replace('{job}', card.job)
    .replace('{at}', card.employer ? ' ' + t('hired_card_at').replace('{employer}', card.employer) : '')
    .replace('{link}', card.link);
  const blob = () => new Promise<Blob>((res) => canvas.current!.toBlob((b) => res(b!), 'image/png'));
  const share = async () => {
    const out = await shareFile(await blob(), 'jabjob-hired.png', caption);
    if (out === 'saved') toast(t('saved_to_phone'), 'good');
    if (out !== 'cancelled') track('hired_card_share');
  };

  return (
    <div className="card hired-share">
      <h3><PartyPopper size={20} /> {t('hired_share_title')}</h3>
      <p className="muted small">{t('hired_share_note')}</p>
      <canvas ref={canvas} width={W} height={H} hidden />
      {img && <img className="hired-preview" src={img} alt={t('hired_card_kicker')} />}
      <div className="row">
        <button className="btn primary" onClick={share}><Share2 size={17} /> {t('share_card')}</button>
        <button className="btn" onClick={async () => { saveFile(await blob(), 'jabjob-hired.png'); toast(t('saved_to_phone'), 'good'); }}>
          <Download size={17} /> {t('save_image')}
        </button>
        <button className="btn ghost" onClick={() => copyText(caption).then((ok) => toast(t(ok ? 'copied' : 'copy_failed'), ok ? 'good' : 'bad'))}>
          <Copy size={16} /> {t('copy_caption')}
        </button>
      </div>
    </div>
  );
}

function draw(c: HTMLCanvasElement, card: Card, t: (k: any) => string, rtl: boolean) {
  const g = c.getContext('2d')!;
  const sans = "'Inter Tight Variable', 'Inter Tight', 'IBM Plex Sans Arabic', sans-serif";
  const serif = rtl ? "'Noto Naskh Arabic', serif" : "'Instrument Serif', 'Noto Naskh Arabic', serif";
  g.direction = rtl ? 'rtl' : 'ltr';
  // background
  const bg = g.createLinearGradient(0, 0, 0, H);
  bg.addColorStop(0, NAVY);
  bg.addColorStop(1, '#0c1118');
  g.fillStyle = bg;
  g.fillRect(0, 0, W, H);
  // confetti
  const dots: [number, number, number, string][] = [
    [140, 330, 14, RED], [930, 260, 22, '#ffffff'], [880, 520, 10, RED], [180, 720, 8, '#ffffff'],
    [960, 900, 16, RED], [110, 1180, 20, '#ffffff'], [900, 1330, 9, '#ffffff'], [240, 1500, 12, RED],
  ];
  for (const [x, y, r, col] of dots) {
    g.globalAlpha = col === RED ? 0.9 : 0.25;
    g.fillStyle = col;
    g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fill();
  }
  g.globalAlpha = 1;
  // logo, white lettering
  g.save();
  g.translate(W / 2 - 150, 150);
  g.scale(300 / 472, 300 / 472);
  g.translate(-18, -20);
  g.fillStyle = RED; g.fill(new Path2D(SMILE), 'evenodd');
  g.fillStyle = '#ffffff';
  g.beginPath(); g.arc(144.5, 105.5, 17, 0, Math.PI * 2); g.fill();
  g.beginPath(); g.arc(332.5, 62.5, 33.5, 0, Math.PI * 2); g.fill();
  g.fill(new Path2D(WORD), 'evenodd');
  g.fillStyle = RED; g.fill(new Path2D(WORD_DOT), 'evenodd');
  g.restore();

  g.textAlign = 'center';
  g.fillStyle = '#ffffff';
  let y = 720;
  g.font = `${rtl ? 150 : 190}px ${serif}`;
  g.fillText(t('hired_card_kicker'), W / 2, y);
  y += 130;
  g.font = `600 64px ${sans}`;
  y = wrap(g, card.job, W / 2, y, W - 160, 78);
  if (card.employer) {
    g.font = `400 54px ${sans}`;
    g.fillStyle = 'rgba(255,255,255,.75)';
    y = wrap(g, t('hired_card_at').replace('{employer}', card.employer), W / 2, y + 10, W - 160, 66);
  }
  // red pill
  y += 70;
  g.font = `700 46px ${sans}`;
  const via = t('hired_card_via');
  const pw = g.measureText(via).width + 90;
  g.fillStyle = RED;
  roundRect(g, W / 2 - pw / 2, y - 60, pw, 92, 46);
  g.fillStyle = '#ffffff';
  g.fillText(via, W / 2, y + 2);
  if (card.days !== null && card.days !== undefined) {
    y += 150;
    g.font = `400 44px ${sans}`;
    g.fillStyle = 'rgba(255,255,255,.8)';
    const line = card.days === 0 ? t('hired_card_days_zero') : card.days === 1 ? t('hired_card_days_one') : t('hired_card_days').replace('{n}', String(card.days));
    y = wrap(g, line, W / 2, y, W - 200, 56);
  }
  // footer
  g.fillStyle = '#ffffff';
  g.font = `600 48px ${sans}`;
  g.fillText(t('hired_card_cta'), W / 2, H - 240);
  g.font = `400 40px ${sans}`;
  g.fillStyle = 'rgba(255,255,255,.7)';
  g.direction = 'ltr';
  g.fillText(card.link.replace(/^https?:\/\//, ''), W / 2, H - 170);
}

function wrap(g: CanvasRenderingContext2D, text: string, x: number, y: number, max: number, lh: number) {
  const words = text.split(' ');
  let line = '';
  for (const w of words) {
    const probe = line ? line + ' ' + w : w;
    if (g.measureText(probe).width > max && line) {
      g.fillText(line, x, y);
      y += lh;
      line = w;
    } else line = probe;
  }
  if (line) g.fillText(line, x, y);
  return y + lh;
}

function roundRect(g: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number) {
  g.beginPath();
  g.moveTo(x + r, y);
  g.arcTo(x + w, y, x + w, y + h, r);
  g.arcTo(x + w, y + h, x, y + h, r);
  g.arcTo(x, y + h, x, y, r);
  g.arcTo(x, y, x + w, y, r);
  g.closePath();
  g.fill();
}
