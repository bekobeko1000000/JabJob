// The candidate's side of a video interview: a link opens it, no account, no install, nothing
// saved on the phone, no AI on this side. Only a camera check, the recording notice and the call.
import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { useParams } from 'react-router-dom';
import { CircleCheck, CircleDot, Mic, MicOff, PhoneOff, RefreshCw, ShieldCheck, SwitchCamera, Video, VideoOff } from 'lucide-react';
import { api } from '../../api';
import { useI18n } from '../../i18n';
import { localTime, PageSkeleton } from '../../components/ui';
import { InterviewCall, openCamera, type CallState } from '../../interviewCall';
import { LogoMark } from '../../components/Logo';
import SideTag from '../../components/SideTag';
import '../../interview.css';

interface Guest { state: string; job: string; company: string | null; interviewer: string | null; scheduled_at: string | null; name: string; agreed: boolean }

export default function InterviewJoin() {
  const { token } = useParams();
  const { t, lang } = useI18n();
  const [info, setInfo] = useState<Guest | null>(null);
  const [error, setError] = useState('');
  const [agree, setAgree] = useState(false);
  const [phase, setPhase] = useState<'check' | 'call' | 'ended'>('check');
  const [state, setState] = useState<CallState>('idle');
  const [camError, setCamError] = useState('');
  const [mic, setMic] = useState(true);
  const [cam, setCam] = useState(true);
  const [facing, setFacing] = useState<'user' | 'environment'>('user');
  const localRef = useRef<HTMLVideoElement>(null);
  const remoteRef = useRef<HTMLVideoElement>(null);
  const stream = useRef<MediaStream | null>(null);
  const call = useRef<InterviewCall | null>(null);
  const base = `/public/interview/${token}`;

  useEffect(() => {
    api<{ interview: Guest }>(base).then((x) => {
      setInfo(x.interview);
      if (x.interview.state === 'ended' || x.interview.state === 'cancelled') setPhase('ended');
    }).catch((e) => setError(e.status === 404 ? t('iv_bad_link') : e.message));
  }, [base]); // eslint-disable-line react-hooks/exhaustive-deps

  // camera preview while they read the notice
  useEffect(() => {
    if (phase !== 'check' || !info) return;
    let cancelled = false;
    openCamera(facing).then((s) => {
      if (cancelled) { s.getTracks().forEach((x) => x.stop()); return; }
      stream.current?.getTracks().forEach((x) => x.stop());
      stream.current = s;
      if (localRef.current) localRef.current.srcObject = s;
    }).catch((e) => setCamError(e?.message || 'camera'));
    return () => { cancelled = true; };
  }, [phase, info, facing]);

  useEffect(() => () => {
    call.current?.stop();
    stream.current?.getTracks().forEach((x) => x.stop()); // nothing keeps running or stays on the phone
  }, []);

  const join = async () => {
    if (!stream.current) return;
    try {
      await api(`${base}/join`, { agree: true });
    } catch (e: any) {
      if (e.code === 'ended') setPhase('ended');
      else setError(e.message);
      return;
    }
    setPhase('call');
    const c = new InterviewCall({
      base, side: 'guest', local: stream.current,
      onRemote: (s) => { if (remoteRef.current) remoteRef.current.srcObject = s; },
      onState: setState,
      onEnded: () => { stream.current?.getTracks().forEach((x) => x.stop()); setPhase('ended'); },
    });
    call.current = c;
    c.start().catch((e) => setError(e.message));
  };

  useEffect(() => {
    if (phase === 'call' && localRef.current && stream.current) localRef.current.srcObject = stream.current;
  }, [phase]);

  const toggle = (kind: 'audio' | 'video') => {
    const on = kind === 'audio' ? !mic : !cam;
    stream.current?.getTracks().filter((x) => x.kind === kind).forEach((x) => (x.enabled = on));
    (kind === 'audio' ? setMic : setCam)(on);
  };

  const flip = async () => {
    const next = facing === 'user' ? 'environment' : 'user';
    try {
      const s = await openCamera(next);
      const track = s.getVideoTracks()[0];
      s.getAudioTracks().forEach((x) => x.stop());
      const old = stream.current?.getVideoTracks()[0];
      if (old && stream.current) { stream.current.removeTrack(old); old.stop(); stream.current.addTrack(track); }
      call.current?.replaceTrack(track);
      if (localRef.current && stream.current) localRef.current.srcObject = stream.current;
      setFacing(next);
    } catch { /* keep the current camera */ }
  };

  const leave = () => {
    call.current?.stop();
    stream.current?.getTracks().forEach((x) => x.stop());
    setPhase('ended');
  };

  if (error) return <div className="page narrow-page iv-guest-page"><LogoMark size={40} /><p className="error">{error}</p></div>;
  if (!info) return <PageSkeleton />;
  if (phase === 'ended')
    return (
      <div className="page narrow-page iv-guest-page center">
        <CircleCheck size={44} className="good-text" />
        <h2>{t('iv_guest_thanks')}</h2>
        <p className="muted">{t('iv_guest_thanks_text')}</p>
      </div>
    );

  if (phase === 'call')
    // full screen above the app's own bars (a portal: the page wrapper's animation would trap it)
    return createPortal(
      <div className="iv-live guest">
        <div className="iv-stage">
          <video ref={remoteRef} className="iv-remote" autoPlay playsInline />
          {state !== 'connected' && (
            <div className="iv-wait">
              <RefreshCw size={26} className="spin" />
              <strong>{state === 'reconnecting' ? t('iv_reconnecting') : state === 'connecting' ? t('iv_connecting') : t('iv_guest_waiting_host')}</strong>
              <span className="small">{t('iv_guest_stay')}</span>
            </div>
          )}
          <video ref={localRef} className="iv-self" autoPlay playsInline muted />
          <div className="iv-top"><span className="iv-rec"><CircleDot size={13} /> {t('iv_recorded')}</span><SideTag side="candidate" /></div>
          <div className="iv-controls">
            <button className={'iv-ctl' + (mic ? '' : ' off')} onClick={() => toggle('audio')} aria-label={t('iv_mic')}>{mic ? <Mic size={20} /> : <MicOff size={20} />}</button>
            <button className={'iv-ctl' + (cam ? '' : ' off')} onClick={() => toggle('video')} aria-label={t('iv_camera')}>{cam ? <Video size={20} /> : <VideoOff size={20} />}</button>
            <button className="iv-ctl" onClick={flip} aria-label={t('iv_flip')}><SwitchCamera size={20} /></button>
            <button className="iv-ctl end" onClick={leave} aria-label={t('iv_leave')}><PhoneOff size={20} /></button>
          </div>
        </div>
      </div>,
      document.body,
    );

  return (
    <div className="page narrow-page iv-guest-page">
      <div className="iv-guest-head">
        <LogoMark size={36} />
        <div className="col" style={{ gap: 2 }}>
          <span className="muted small">{t('iv_guest_hi').replace('{name}', info.name)}</span>
          <strong>{t('iv_guest_for').replace('{job}', info.job)}</strong>
          <span className="small muted">
            {info.company || ''}{info.interviewer ? ` · ${t('iv_guest_with').replace('{name}', info.interviewer)}` : ''}
            {info.scheduled_at ? ` · ${localTime(info.scheduled_at, lang)}` : ''}
          </span>
        </div>
      </div>
      <div className="iv-preview">
        <video ref={localRef} autoPlay playsInline muted />
        {camError && <div className="iv-wait"><VideoOff size={28} /><span className="small">{t('iv_guest_cam_error')}</span></div>}
        <button className="iv-ctl small" onClick={() => setFacing(facing === 'user' ? 'environment' : 'user')} aria-label={t('iv_flip')}><SwitchCamera size={18} /></button>
      </div>
      <ul className="iv-facts small">
        <li><ShieldCheck size={15} /> {t('iv_guest_fact_private')}</li>
        <li><CircleDot size={15} /> {t('iv_guest_fact_recorded')}</li>
      </ul>
      <label className="consent-row">
        <input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} />
        <span className="small">{t('iv_guest_agree')} <a href="/privacy" target="_blank" rel="noreferrer">{t('privacy_policy')}</a></span>
      </label>
      <button className="btn primary big" disabled={!agree || !!camError} onClick={join}><Video size={17} /> {t('iv_guest_join')}</button>
    </div>
  );
}
