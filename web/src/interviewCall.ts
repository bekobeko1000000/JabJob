// Peer-to-peer video call for JabJob interviews.
//
// Video and sound go straight between the two browsers (WebRTC, encrypted end to end with
// DTLS-SRTP). The server only relays the short connection messages through /signals (polled),
// and a TURN relay forwards the still-encrypted packets when a direct path is blocked.
//
// The interviewer ("host") makes the offer; the candidate ("guest") says hello until an offer
// arrives and answers it. A guest that reloads says hello again and the host starts a fresh
// connection. Every message carries the connection id (sid) so late messages are ignored.
import { api } from './api';

export type CallState = 'idle' | 'waiting' | 'connecting' | 'connected' | 'reconnecting' | 'ended';

interface Signal { id: number; kind: string; payload: string }

export interface CallOptions {
  base: string; // '/employer/interviews/12' or '/public/interview/<token>'
  side: 'host' | 'guest';
  local: MediaStream;
  onRemote: (stream: MediaStream) => void;
  onState: (state: CallState) => void;
  onEnded?: () => void;
}

export class InterviewCall {
  private o: CallOptions;
  private pc: RTCPeerConnection | null = null;
  private sid = '';
  private after = 0;
  private timer: number | undefined;
  private helloTimer: number | undefined;
  private ice: RTCIceServer[] = [];
  private pending: RTCIceCandidateInit[] = [];
  private stopped = false;
  state: CallState = 'idle';

  constructor(o: CallOptions) {
    this.o = o;
  }

  private set(state: CallState) {
    if (this.state === state) return;
    this.state = state;
    this.o.onState(state);
  }

  async start() {
    const out = await api<{ ice_servers: RTCIceServer[] }>(`${this.o.base}/ice`);
    this.ice = out.ice_servers || [];
    // skip messages from before this page opened (a reload must not replay old offers)
    for (let i = 0; i < 20; i++) {
      const old = await api<{ signals: Signal[] }>(`${this.o.base}/signals?after=${this.after}`);
      if (!old.signals.length) break;
      this.after = old.signals[old.signals.length - 1].id;
      if (old.signals.length < 200) break;
    }
    this.set('waiting');
    if (this.o.side === 'guest') this.sayHello();
    this.poll();
  }

  stop() {
    this.stopped = true;
    window.clearTimeout(this.timer);
    window.clearInterval(this.helloTimer);
    this.pc?.close();
    this.pc = null;
    this.set('ended');
  }

  /** Swap the camera or microphone track without reconnecting (e.g. flip camera). */
  replaceTrack(track: MediaStreamTrack) {
    const sender = this.pc?.getSenders().find((s) => s.track?.kind === track.kind);
    sender?.replaceTrack(track);
  }

  private send(kind: string, payload: object) {
    return api(`${this.o.base}/signals`, { kind, payload: JSON.stringify({ ...payload, sid: this.sid }) }).catch(() => undefined);
  }

  private sayHello() {
    window.clearInterval(this.helloTimer);
    const hello = () => {
      if (this.state !== 'connected') api(`${this.o.base}/signals`, { kind: 'hello', payload: '{}' }).catch(() => undefined);
    };
    hello();
    this.helloTimer = window.setInterval(hello, 5000);
  }

  private newPeer(sid: string) {
    this.pc?.close();
    this.sid = sid;
    this.pending = [];
    const pc = new RTCPeerConnection({ iceServers: this.ice });
    this.pc = pc;
    this.o.local.getTracks().forEach((t) => pc.addTrack(t, this.o.local));
    pc.ontrack = (e) => this.o.onRemote(e.streams[0] || new MediaStream([e.track]));
    pc.onicecandidate = (e) => {
      if (e.candidate) this.send('ice', { candidate: e.candidate.toJSON() });
    };
    pc.onconnectionstatechange = () => {
      if (pc !== this.pc) return;
      const s = pc.connectionState;
      if (s === 'connected') {
        this.set('connected');
        window.clearInterval(this.helloTimer);
      } else if (s === 'disconnected' || s === 'failed') {
        this.set('reconnecting');
        // the guest asks for a fresh connection; the host answers any hello with a new offer
        if (this.o.side === 'guest') window.setTimeout(() => pc === this.pc && pc.connectionState !== 'connected' && this.sayHello(), s === 'failed' ? 0 : 4000);
      } else if (s === 'connecting') {
        this.set(this.state === 'reconnecting' ? 'reconnecting' : 'connecting');
      }
    };
    return pc;
  }

  private async handle(sig: Signal) {
    let data: any = {};
    try {
      data = JSON.parse(sig.payload || '{}');
    } catch {
      return;
    }
    if (sig.kind === 'bye') {
      this.stop();
      this.o.onEnded?.();
      return;
    }
    if (this.o.side === 'host' && sig.kind === 'hello') {
      const pc = this.newPeer(Math.random().toString(36).slice(2, 10));
      this.set('connecting');
      const offer = await pc.createOffer();
      await pc.setLocalDescription(offer);
      await this.send('offer', { sdp: pc.localDescription?.toJSON() });
      return;
    }
    if (this.o.side === 'guest' && sig.kind === 'offer' && data.sdp) {
      const pc = this.newPeer(data.sid);
      this.set('connecting');
      await pc.setRemoteDescription(data.sdp);
      for (const c of this.pending) await pc.addIceCandidate(c).catch(() => undefined);
      this.pending = [];
      const answer = await pc.createAnswer();
      await pc.setLocalDescription(answer);
      await this.send('answer', { sdp: pc.localDescription?.toJSON() });
      return;
    }
    if (data.sid !== this.sid || !this.pc) return; // from an older connection
    if (sig.kind === 'answer' && data.sdp && this.pc.signalingState === 'have-local-offer') {
      await this.pc.setRemoteDescription(data.sdp);
      for (const c of this.pending) await this.pc.addIceCandidate(c).catch(() => undefined);
      this.pending = [];
    } else if (sig.kind === 'ice' && data.candidate) {
      if (this.pc.remoteDescription) await this.pc.addIceCandidate(data.candidate).catch(() => undefined);
      else this.pending.push(data.candidate);
    }
  }

  private async poll() {
    if (this.stopped) return;
    try {
      const out = await api<{ signals: Signal[]; state: string }>(`${this.o.base}/signals?after=${this.after}`);
      for (const s of out.signals) {
        this.after = Math.max(this.after, s.id);
        await this.handle(s);
      }
      if ((out.state === 'ended' || out.state === 'cancelled') && this.o.side === 'guest') {
        this.stop();
        this.o.onEnded?.();
        return;
      }
    } catch (e: any) {
      if (e?.code === 'ended') {
        this.stop();
        this.o.onEnded?.();
        return;
      }
    }
    if (!this.stopped) this.timer = window.setTimeout(() => this.poll(), this.state === 'connected' ? 3000 : 1000);
  }
}

/** Camera + microphone with sensible settings for a call on a phone. */
export async function openCamera(facing: 'user' | 'environment' = 'user') {
  return navigator.mediaDevices.getUserMedia({
    video: { facingMode: facing, width: { ideal: 1280 }, height: { ideal: 720 }, frameRate: { ideal: 24, max: 30 } },
    audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
  });
}

function pickMime(kinds: string[]) {
  if (typeof MediaRecorder === 'undefined') return '';
  return kinds.find((k) => MediaRecorder.isTypeSupported(k)) || '';
}

/**
 * Records the whole call on the interviewer's side only: the candidate on the big picture, the
 * interviewer in a corner, both voices mixed. Nothing is recorded or stored on the candidate's
 * phone.
 */
export class CallRecorder {
  private canvas = document.createElement('canvas');
  private ctx: CanvasRenderingContext2D;
  private audio: AudioContext;
  private dest: MediaStreamAudioDestinationNode;
  private rec: MediaRecorder | null = null;
  private chunks: Blob[] = [];
  private drawTimer: number | undefined;
  private remoteSource: MediaStreamAudioSourceNode | null = null;
  startedAt = 0;
  mime = '';

  constructor(local: MediaStream, private remoteVideo: () => HTMLVideoElement | null, private localVideo: () => HTMLVideoElement | null) {
    this.canvas.width = 960;
    this.canvas.height = 540;
    this.ctx = this.canvas.getContext('2d')!;
    this.audio = new AudioContext();
    this.dest = this.audio.createMediaStreamDestination();
    if (local.getAudioTracks().length) this.audio.createMediaStreamSource(local).connect(this.dest);
  }

  /** Add (or replace) the candidate's sound in the mix. */
  setRemote(stream: MediaStream) {
    this.remoteSource?.disconnect();
    this.remoteSource = null;
    if (stream.getAudioTracks().length) {
      this.remoteSource = this.audio.createMediaStreamSource(stream);
      this.remoteSource.connect(this.dest);
    }
  }

  private draw = () => {
    const { ctx, canvas } = this;
    ctx.fillStyle = '#141310';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    const fit = (v: HTMLVideoElement, x: number, y: number, w: number, h: number) => {
      if (!v.videoWidth) return;
      const r = Math.min(w / v.videoWidth, h / v.videoHeight);
      const dw = v.videoWidth * r;
      const dh = v.videoHeight * r;
      ctx.drawImage(v, x + (w - dw) / 2, y + (h - dh) / 2, dw, dh);
    };
    const rv = this.remoteVideo();
    if (rv) fit(rv, 0, 0, canvas.width, canvas.height);
    const lv = this.localVideo();
    if (lv) {
      ctx.fillStyle = '#000';
      ctx.fillRect(canvas.width - 226, canvas.height - 136, 210, 120);
      fit(lv, canvas.width - 226, canvas.height - 136, 210, 120);
    }
  };

  start() {
    this.audio.resume().catch(() => undefined);
    // a timer, not requestAnimationFrame, so recording continues when the tab is in the background
    this.drawTimer = window.setInterval(this.draw, 1000 / 20);
    const stream = new MediaStream([...this.canvas.captureStream(20).getVideoTracks(), ...this.dest.stream.getAudioTracks()]);
    this.mime = pickMime(['video/webm;codecs=vp9,opus', 'video/webm;codecs=vp8,opus', 'video/webm', 'video/mp4']);
    this.rec = new MediaRecorder(stream, { mimeType: this.mime || undefined, videoBitsPerSecond: 700_000, audioBitsPerSecond: 64_000 });
    this.mime = this.rec.mimeType || this.mime || 'video/webm';
    this.chunks = [];
    this.rec.ondataavailable = (e) => e.data.size && this.chunks.push(e.data);
    this.rec.start(5000);
    this.startedAt = Date.now();
  }

  get running() {
    return !!this.rec && this.rec.state === 'recording';
  }

  async stop(): Promise<{ blob: Blob; seconds: number } | null> {
    window.clearInterval(this.drawTimer);
    const rec = this.rec;
    if (!rec) return null;
    const seconds = Math.round((Date.now() - this.startedAt) / 1000);
    if (rec.state !== 'inactive') {
      await new Promise<void>((resolve) => {
        rec.onstop = () => resolve();
        rec.stop();
      });
    }
    this.rec = null;
    this.audio.close().catch(() => undefined);
    return { blob: new Blob(this.chunks, { type: this.mime.split(';')[0] || 'video/webm' }), seconds };
  }
}

/**
 * Cuts one side's sound into short pieces (only when someone is speaking) for the live
 * transcript. Each piece is a complete small file the server sends to speech-to-text.
 */
export class SpeechChunker {
  private rec: MediaRecorder | null = null;
  private timer: number | undefined;
  private meter: number | undefined;
  private ctx: AudioContext;
  private analyser: AnalyserNode;
  private loud = 0;
  private stopped = false;
  private mime = pickMime(['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4']);

  constructor(private stream: MediaStream, private onPiece: (blob: Blob, startedAtMs: number) => void, private seconds = 12) {
    this.ctx = new AudioContext();
    this.analyser = this.ctx.createAnalyser();
    this.analyser.fftSize = 512;
    this.ctx.createMediaStreamSource(stream).connect(this.analyser);
  }

  start() {
    this.ctx.resume().catch(() => undefined);
    const buf = new Uint8Array(this.analyser.fftSize);
    this.meter = window.setInterval(() => {
      this.analyser.getByteTimeDomainData(buf);
      let sum = 0;
      for (const v of buf) sum += (v - 128) * (v - 128);
      if (Math.sqrt(sum / buf.length) > 6) this.loud += 1;
    }, 200);
    this.next();
  }

  private next() {
    if (this.stopped || !this.stream.getAudioTracks().length) return;
    const audioOnly = new MediaStream(this.stream.getAudioTracks());
    const rec = new MediaRecorder(audioOnly, this.mime ? { mimeType: this.mime, audioBitsPerSecond: 32_000 } : undefined);
    const parts: Blob[] = [];
    const startedAt = Date.now();
    this.loud = 0;
    rec.ondataavailable = (e) => e.data.size && parts.push(e.data);
    rec.onstop = () => {
      // skip silence: under ~1 second of speech in the piece
      if (this.loud >= 5 && parts.length) this.onPiece(new Blob(parts, { type: rec.mimeType || 'audio/webm' }), startedAt);
      this.next();
    };
    rec.start();
    this.rec = rec;
    this.timer = window.setTimeout(() => rec.state !== 'inactive' && rec.stop(), this.seconds * 1000);
  }

  stop() {
    this.stopped = true;
    window.clearTimeout(this.timer);
    window.clearInterval(this.meter);
    if (this.rec && this.rec.state !== 'inactive') this.rec.stop();
    this.ctx.close().catch(() => undefined);
  }
}

export function blobToBase64(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result).split(',')[1] || '');
    r.onerror = () => reject(r.error);
    r.readAsDataURL(blob);
  });
}

export const mmss = (s: number) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
