import { useEffect, useRef, useState } from 'react';
import { Copy, Download, Loader2, Share2 } from 'lucide-react';
import { api, serverUrl, track } from '../api';
import { saveFile, shareFile } from '../native';
import { useI18n } from '../i18n';
import { Sheet } from './Filters';
import { useToast } from './ui';
import { copyText } from '../text';

interface ShareState { state: 'pending' | 'done' | 'failed' | null; url: string | null; link: string }

/** "Share as video": the Vesume as a vertical MP4 (logo, recording date, end card with QR code) for
 *  TikTok, Instagram and WhatsApp Status. The recording itself is not edited. */
export default function ShareVideo({ videoId, open, onClose }: { videoId: number; open: boolean; onClose: () => void }) {
  const { t, lang } = useI18n();
  const toast = useToast();
  const [s, setS] = useState<ShareState | null>(null);
  const [busy, setBusy] = useState(false);
  const blob = useRef<Blob | null>(null);
  const timer = useRef<number | undefined>(undefined);

  useEffect(() => {
    if (!open) return;
    let alive = true;
    blob.current = null;
    const poll = (o: { share: ShareState }) => {
      if (!alive) return;
      setS(o.share);
      if (o.share.state === 'pending') {
        timer.current = window.setTimeout(() => api(`/candidate/videos/${videoId}/share-video`).then(poll).catch(() => {}), 2000);
      }
    };
    api(`/candidate/videos/${videoId}/share-video`, { lang }).then(poll).catch((e) => toast(e.message, 'bad'));
    return () => { alive = false; window.clearTimeout(timer.current); };
  }, [open, videoId, lang, toast]);

  const caption = s ? t('share_caption').replace('{link}', s.link) : '';
  const file = async () => {
    if (!blob.current && s?.url) blob.current = await (await fetch(serverUrl(s.url)!, { credentials: 'include' })).blob();
    return blob.current!;
  };
  const doShare = async () => {
    setBusy(true);
    try {
      const out = await shareFile(await file(), 'jabjob-vesume.mp4', caption);
      if (out === 'saved') toast(t('saved_to_phone'), 'good');
      if (out !== 'cancelled') track('vesume_share_video');
    } catch (e: any) { toast(e.message, 'bad'); } finally { setBusy(false); }
  };
  const doSave = async () => {
    setBusy(true);
    try { saveFile(await file(), 'jabjob-vesume.mp4'); toast(t('saved_to_phone'), 'good'); } finally { setBusy(false); }
  };

  return (
    <Sheet open={open} footer={false} title={t('share_video_title')} onClose={onClose}>
      <div className="share-video">
        <p className="muted small">{t('share_video_note')}</p>
        {(!s || s.state === 'pending') && (
          <div className="share-making"><Loader2 className="spin" size={26} /> <span>{t('share_video_making')}</span></div>
        )}
        {s?.state === 'failed' && <div className="banner warn">{t('share_video_failed')}</div>}
        {s?.state === 'done' && s.url && (
          <>
            <video className="share-preview" src={serverUrl(s.url)!} controls playsInline muted />
            <div className="row">
              <button className="btn primary" disabled={busy} onClick={doShare}><Share2 size={17} /> {t('share_now')}</button>
              <button className="btn" disabled={busy} onClick={doSave}><Download size={17} /> {t('save_video')}</button>
            </div>
          </>
        )}
        {s && (
          <div className="card soft-card share-caption">
            <span className="muted small">{t('caption')}</span>
            <p className="small">{caption}</p>
            <button className="btn small-btn ghost" onClick={() => copyText(caption).then((ok) => toast(t(ok ? 'copied' : 'copy_failed'), ok ? 'good' : 'bad'))}>
              <Copy size={15} /> {t('copy_caption')}
            </button>
          </div>
        )}
      </div>
    </Sheet>
  );
}
