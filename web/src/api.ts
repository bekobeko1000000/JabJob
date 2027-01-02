import { tr } from './i18n';
import { serverMessage } from './serverMessages';

// Thin client for the JabJob JSON API in Odoo (/api/jabjob/...).
// The Odoo session cookie authenticates every call; mutating calls carry the
// X-JabJob header that the server requires as CSRF protection.

export class ApiError extends Error {
  code: string;
  status: number;
  /** No answer at all within the time limit (asking again at once would only double the wait) */
  timedOut = false;
  constructor(message: string, code: string, status: number) {
    super(message);
    this.code = code;
    this.status = status;
  }
}

// Where the Odoo API lives. Empty = same address as the app (dev proxy, single
// server). Set VITE_API_URL=https://api.jabjobs.com when the app is hosted apart
// (e.g. on Vercel); the API server must then allow this app's origin (CORS).
export const API_ORIGIN = ((import.meta.env.VITE_API_URL as string | undefined) || '').replace(/\/+$/, '');
const BASE = API_ORIGIN + '/api/jabjob';

/** Absolute URL for a server path such as /api/jabjob/videos/1/stream. */
export function serverUrl(url: string): string;
export function serverUrl(url: string | null): string | null;
export function serverUrl(url: string | null): string | null {
  return url && url.startsWith('/') ? API_ORIGIN + url : url;
}

export async function api<T = any>(path: string, body?: unknown, method?: string): Promise<T> {
  const m = method || (body === undefined ? 'GET' : 'POST');
  // Catalogue names (roles, skills, areas) come back in the app's language
  const lang = localStorage.getItem('jj_lang') === 'ar' ? 'ar' : 'en';
  const url = BASE + path + (path.includes('?') ? '&' : '?') + 'jjlang=' + lang;
  // Reading is safe to repeat: a weak signal or a server restart of a few seconds goes unnoticed.
  // Anything that changes data is sent once.
  for (let left = m === 'GET' ? RETRY_MS.length : 0; ; left--) {
    try {
      const data = await request<T>(url, m, body);
      if (unreachable) setUnreachable(false);
      return data;
    } catch (e) {
      const err = e as ApiError;
      if (err.code === 'signed_out') window.dispatchEvent(new Event(SIGNED_OUT));
      if (err.code !== 'unreachable') throw err;
      if (!left || err.timedOut) {
        if (m === 'GET') setUnreachable(true);
        throw err;
      }
      await new Promise((r) => setTimeout(r, RETRY_MS[RETRY_MS.length - left]));
    }
  }
}

const RETRY_MS = [700, 2000];
/** Window events: the server says nobody is signed in; JabJob can('t) be reached. */
export const SIGNED_OUT = 'jj-signed-out';
export const REACH = 'jj-reach';
let unreachable = false;
export const isUnreachable = () => unreachable;
function setUnreachable(v: boolean) {
  unreachable = v;
  window.dispatchEvent(new Event(REACH));
}

// A server that is down often doesn't refuse: it just never answers, and the browser waits a minute
// or more. Reading and signing in therefore have a time limit. Other calls don't: some do long work
// (AI, video), and cutting those off could make people send them twice.
const READ_LIMIT_MS = 30000;
const SIGN_IN_LIMIT_MS = 25000;
/** Reading takes longer than this: show the "not answering" bar while we go on waiting. */
const SLOW_MS = 8000;

async function request<T>(url: string, method: string, body: unknown): Promise<T> {
  const limit = method === 'GET' ? READ_LIMIT_MS : url.startsWith(BASE + '/auth/') ? SIGN_IN_LIMIT_MS : 0;
  const stop = new AbortController();
  const timer = limit ? setTimeout(() => stop.abort(), limit) : 0;
  const slow = method === 'GET' ? setTimeout(() => setUnreachable(true), SLOW_MS) : 0;
  const lost = (status: number) => {
    const err = new ApiError(tr('no_connection'), 'unreachable', status);
    err.timedOut = stop.signal.aborted;
    return err;
  };
  let res: Response;
  let data: any = null;
  try {
    try {
      res = await fetch(url, {
        method,
        credentials: 'include',
        headers: method === 'GET' ? {} : { 'Content-Type': 'application/json', 'X-JabJob': '1' },
        body: body === undefined ? undefined : JSON.stringify(body),
        signal: stop.signal,
      });
    } catch {
      throw lost(0);
    }
    try {
      data = await res.json();
    } catch {
      if (stop.signal.aborted) throw lost(0);
      /* empty or non-JSON body */
    }
  } finally {
    clearTimeout(timer);
    clearTimeout(slow);
  }
  if (!res.ok) {
    const err = data?.error;
    if (!err && res.status >= 502 && res.status <= 504) throw new ApiError(tr('no_connection'), 'unreachable', res.status);
    const lang = localStorage.getItem('jj_lang') || 'en';
    throw new ApiError(serverMessage(err?.message || tr('try_again'), lang), err?.code || 'error', res.status);
  }
  // Every answer is JSON: a web page here comes from a Wi-Fi sign-in page or a proxy
  if (data === null) throw new ApiError(tr('no_connection'), 'unreachable', res.status);
  return data as T;
}

/** Token of the emailed invitation (?inv=...) that brought someone to a job link. Kept until they
 *  apply, because signing up and recording happen on other pages. */
export function cvInvite(jobToken: string): string | undefined {
  const key = 'jj-inv-' + jobToken;
  const inv = new URLSearchParams(location.search).get('inv');
  if (inv && location.pathname === `/j/${jobToken}`) localStorage.setItem(key, inv);
  return localStorage.getItem(key) || undefined;
}

/** Report a crash in the app to the server log (and Sentry, when the server has it on).
 *  Each message once per page load, at most 5. */
const reported = new Set<string>();
export function reportError(message: string, stack?: string) {
  if (!message || reported.has(message) || reported.size >= 5) return;
  reported.add(message);
  fetch(BASE + '/client-error', {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', 'X-JabJob': '1' },
    body: JSON.stringify({ message, stack: stack?.slice(0, 2000), url: location.pathname }),
  }).catch(() => undefined);
}

// ---------------------------------------------------------------- types
export type Level = 'basic' | 'conversational' | 'fluent' | 'native';

export interface Catalog {
  roles: { id: number; name: string; alt?: string; is_title?: boolean; is_casting: boolean; vesume_prompt: string; skill_ids: number[]; category_id?: number | null }[];
  categories: { id: number; name: string }[];
  countries: { id: number; name: string; code: string }[];
  career_levels: string[];
  workplaces: string[];
  education_levels: string[];
  job_statuses: string[];
  military_statuses: string[];
  skills: { id: number; name: string }[];
  languages: { id: number; name: string; code: string }[];
  areas: { id: number; name: string; city: string; city_name?: string }[];
  levels: Level[];
  availability: string[];
  experience: string[];
  pay_periods: string[];
}

export interface Me {
  id: number;
  name: string;
  phone: string;
  role: 'candidate' | 'employer' | 'staff';
  lang: string;
  company?: { id: number; name: string; verified?: boolean };
  team_role?: 'owner' | 'recruiter' | 'viewer';
  candidate_id?: number;
  onboarded?: boolean;
  /** The other side (candidate/employer) is set up: switching needs no questions. */
  /** Unread notifications. */
  unread?: number;
  /** Unread chat messages. */
  unread_chats?: number;
  photo_url?: string | null;
  /** Consents still needed for the current privacy policy (Egypt PDPL); the app asks first. */
  consent_needed?: ('terms' | 'video' | 'transfer' | 'marketing')[];
}

export interface InboxItem {
  id: number;
  kind: string;
  icon: string;
  title: string;
  body: string;
  link: string;
  read: boolean;
  date: string;
}

export interface Hints {
  score: number;
  reason: string | false;
  language_level: Level | false;
  words_per_minute: number;
  filler_count: number;
  quality_flags: string[];
}

export interface Video {
  id: number;
  kind: 'vesume' | 'reply' | 'clip' | 'job';
  clip?: { type: 'language' | 'skill' | 'experience' | 'other'; label: string; language_id: number | null; language_code: string | null; skill_id: number | null } | null;
  state: 'draft' | 'uploaded' | 'published' | 'hidden' | 'deleted';
  role: { id: number; name: string } | null;
  question: string | false;
  question_id: number | null;
  duration: number;
  play_url: string | null;
  thumb_url?: string | null;
  mime_type?: string | false;
  processing?: string | null;
  captions_vtt: string | false;
  script_ai?: boolean;
  transcript: string | false;
  hints: Hints;
  created: string;
  script?: string | false;
  feedback?: string | false;
  take_count?: number;
  suggested_skills?: { id: number; name: string }[];
}

export interface UploadInstructions {
  method: 'PUT' | 'POST';
  url: string;
  headers: Record<string, string>;
}

export interface Profile {
  id: number;
  name: string;
  phone: string;
  role_ids: number[];
  skill_ids: number[];
  languages: { language_id: number; code: string; level: Level; heard: Level | false }[];
  area_id: number | null;
  availability: string | null;
  start_date: string | null;
  experience: string | null;
  pay_min: number;
  pay_max: number;
  pay_period: string;
  currency: string;
  casting: Record<string, any>;
  skill_card_slug: string;
  skill_card_public: boolean;
  consent: boolean;
  headline?: string;
  photo_url?: string | null;
  main_vesume_id?: number | null;
  portfolio?: PortfolioItem[];
  completeness?: Completeness;
  hide_pay?: boolean;
  career_level?: string | null;
  years_experience?: number | null;
  job_titles?: string[];
  category_ids?: number[];
  job_types?: string[];
  workplace?: string;
  job_status?: 'active' | 'open' | 'not_looking';
  education_level?: string | null;
  experiences?: Experience[];
  educations?: Education[];
  birth_year?: number | null;
  nationality_id?: number | null;
  military_status?: string | null;
  driving_licence?: boolean;
  has_car?: boolean;
  clips?: Video[];
}

export interface Experience {
  id?: number;
  title: string;
  company: string;
  category_id?: number | null;
  category?: string | null;
  date_start: string | null;
  date_end: string | null;
  is_current: boolean;
  summary: string;
  video?: Video | null;
  video_id?: number | null;
}

export interface Education { id?: number; level: string; school: string; field: string; year: number | null }

export interface Slot {
  id: number;
  start: string;
  duration_minutes: number;
  mode: 'in_person' | 'video';
  location: string | false;
  meeting_url?: string | null;
  booked: boolean;
  interview_id?: number | null;
}

export interface Offer {
  date: string;
  pay: number | null;
  pay_period: string | null;
  currency: string | null;
  start_date: string | null;
  place: string | null;
  note: string | null;
  answer: 'accepted' | 'declined' | null;
  answer_date: string | null;
  answer_note: string | null;
}

export interface QuestionSet { id: number; name: string; role_id: number | null; role: string | null; uses: number; questions: { text: string; max_seconds: number }[] }
export interface Viewer { employer_id: number | null; name: string | null; verified: boolean; photo_url: string | null; slug: string | null; last: string; count: number; job: string | null; job_token: string | null }
export interface OdooLink { url: string; db: string; login: string; has_key: boolean; auto: boolean; status: string; connected: boolean }

export type CandidateStatus =
  | 'sent' | 'shortlisted' | 'answer_questions' | 'answers_sent' | 'round2' | 'offer' | 'hired' | 'not_selected'
  | 'withdrawn' | 'offer_declined';

export interface Application {
  id: number;
  job: { id: number; title: string; employer: string; area: string | null };
  status: CandidateStatus;
  applied: string;
  questions_deadline: string | null;
  /** The time to answer is over (the employer can give more) */
  questions_expired?: boolean;
  questions: { id: number; text: string; max_seconds: number; answer: Video | null }[];
  slots: Slot[];
  booked_slot: Slot | null;
  timeline?: TimelineStep[];
  can_review?: boolean;
  my_review?: { stars: number; comment: string } | null;
  can_chat?: boolean;
  employer_photo?: string | null;
  employer_verified?: boolean;
  job_token?: string;
  viewed?: string | null;
  not_selected_reason?: string | null;
  can_withdraw?: boolean;
  offer?: Offer | null;
  /** In the middle of the guided flow: still has questions to answer */
  screening_open?: boolean;
}

/** Questions are waiting: sent by the employer, or the second half of a screening link. */
export const canAnswer = (a: Application) => (a.status === 'answer_questions' && !a.questions_expired) || !!a.screening_open;

export interface Job {
  id: number;
  title: string;
  state: 'draft' | 'pending' | 'published' | 'closed';
  employer: string | null;
  confidential?: boolean;
  category?: { id: number; name: string } | null;
  career_level?: string | null;
  education_level?: string | null;
  workplace?: string;
  years_min?: number | null;
  years_max?: number | null;
  benefits?: string[];
  requirements?: string[];
  hide_pay?: boolean;
  close_date?: string | null;
  posted?: string | null;
  job_video?: Video | null;
  /** Workplace photos of the employer (job card background and stories) */
  covers?: string[];
  applicants?: number;
  label?: 'first' | 'few' | null;
  description?: string;
  role: { id: number; name: string; is_casting: boolean } | null;
  skills: { id: number; name: string }[];
  languages: { id: number; name: string; code: string; min_level: Level }[];
  area: { id: number; name: string } | null;
  radius_km: number;
  availability: string | false;
  min_experience: string | false;
  start_by: string | null;
  headcount: number;
  pay: { min: number; max: number; period: string; currency: string };
  shift_notes: string | false;
  vesume_prompt: string | false;
  share_token: string;
  share_url?: string;
  /** Employer only: token of the screening link, and how many people started it but did not finish */
  screen_token?: string;
  screening_open?: number;
  /** Opened by the screening link: always asks for a new Vesume, even when they have one */
  screening?: boolean;
  question_count?: number;
  answer_application?: number | null;
  /** Applied earlier without the questions: only those are left */
  ask_questions?: boolean;
  counts?: Partial<Record<CandidateStatus, number>>;
  /** Employer only: how many are hired, whether that is everyone needed, and who still waits for an answer */
  hired?: number;
  filled?: boolean;
  waiting?: number;
  /** While the job waits for the company check: papers missing, being checked or refused */
  company_check?: 'missing' | 'pending' | 'rejected' | null;
  questions?: { id: number; text: string; max_seconds: number }[];
  is_casting?: boolean;
  casting_approved?: boolean;
  casting?: { gender: string | false; age_min: number; age_max: number };
  chat?: { author: 'employer' | 'assistant'; body: string }[];
  slots?: Slot[];
  open?: boolean;
  /** Signed-in candidate already applied (job pages and the job list). */
  applied?: boolean;
  match?: boolean;
  match_score?: number | null;
  saved?: boolean;
  employer_verified?: boolean;
  employer_top?: boolean;
  employer_photo?: string | null;
  employer_slug?: string;
}

export interface TimelineStep { key: string; date: string | null; state: 'done' | 'current' | 'todo' | 'stopped'; hint?: string | null }
export interface PortfolioItem { id: number; kind: 'photo' | 'certificate' | 'link'; title: string; url: string | null; image_url: string | null }
export interface Completeness { score: number; missing: string[] }
export interface JobAlert { id: number; name: string; q: string; role_id: number | null; role: string | null; city: string | null; availability: string | null; sent_count: number }

export interface CandidateCard {
  id: number;
  name: string;
  area: string | null;
  roles: string[];
  skills: string[];
  languages: { name: string; code: string; level: Level; heard: Level | false }[];
  availability: string | false;
  start_date: string | null;
  experience: string | false;
  pay: { min: number; max: number; period: string; currency: string } | null;
  vesume: Video | null;
  career_level?: string | null;
  years_experience?: number | null;
  job_titles?: string[];
  categories?: string[];
  workplace?: string;
  job_status?: string;
  education_level?: string | null;
  experiences?: Experience[];
  educations?: Education[];
  age?: number | null;
  nationality?: string | null;
  military_status?: string | null;
  driving_licence?: boolean;
  has_car?: boolean;
  clips?: Video[];
  headline?: string;
  featured?: boolean;
  /** Talent search: the job of this company they applied for */
  applied_job?: { id: number; title: string } | null;
  /** Answers sent to this company's questions */
  answers?: (Video & { question?: string })[];
  match?: { score: number; reasons: string[] };
  casting?: Record<string, any>;
  applied?: boolean;
}

export interface EmployerApplicant {
  id: number;
  candidate: CandidateCard | null;
  stage: string;
  status: CandidateStatus;
  origin: 'applied' | 'search';
  match_score: number;
  rating: number;
  notes: string | false;
  questions_deadline: string | null;
  questions_expired?: boolean;
  replies: Video[];
  slot: Slot | null;
  contact?: { phone: string; name: string };
  scorecards?: Scorecard[];
  score_summary?: { count: number; average: number | null; hire: number; maybe: number; no: number };
  labels?: Label[];
  withdrawn?: boolean;
  not_selected_reason?: string | null;
  offer?: Offer | null;
  interview?: { id: number; state: 'scheduled' | 'live' | 'ended'; has_report: boolean } | null;
  odoo?: { employee_ref: string | null; error: string | null } | null;
}

export interface Scorecard { id: number; user: string; user_id: number; overall: number; communication: number | null; skills: number | null; fit: number | null; recommend: 'yes' | 'maybe' | 'no' | null; note: string; date: string }
export interface Label { id: number; name: string; color: number }
export interface Verification { required: boolean; verified: boolean; state: 'none' | 'pending' | 'rejected' | 'verified'; cr_number: string; email: string; note: string; has_document: boolean }

// ---------------------------------------------------------------- helpers
export async function uploadVideo(
  upload: UploadInstructions,
  blob: Blob,
  onProgress?: (pct: number) => void,
): Promise<void> {
  // XHR rather than fetch so we can show upload progress on slow mobile data.
  await new Promise<void>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open(upload.method, serverUrl(upload.url));
    const sameOrigin = upload.url.startsWith('/');
    if (sameOrigin) {
      xhr.withCredentials = true;
      xhr.setRequestHeader('X-JabJob', '1');
    }
    Object.entries(upload.headers || {}).forEach(([k, v]) => xhr.setRequestHeader(k, v));
    if (!upload.headers?.['Content-Type']) xhr.setRequestHeader('Content-Type', blob.type || 'video/webm');
    xhr.upload.onprogress = (e) => e.lengthComputable && onProgress?.(Math.round((100 * e.loaded) / e.total));
    xhr.onload = () => (xhr.status >= 200 && xhr.status < 300 ? resolve() : reject(new ApiError(tr('upload_failed'), 'upload', xhr.status)));
    xhr.onerror = () => reject(new ApiError(tr('upload_failed'), 'upload', 0));
    xhr.send(blob);
  });
}

/** App events for JabJob's own analytics (no IP address or device id is stored). */
export function track(name: string, extra: { job_token?: string; source?: string } = {}) {
  try {
    fetch(BASE + '/track', {
      method: 'POST',
      credentials: 'include',
      keepalive: true,
      headers: { 'Content-Type': 'application/json', 'X-JabJob': '1' },
      body: JSON.stringify({
        name,
        platform: sessionStorage.getItem('jj-platform') || 'web',
        lang: localStorage.getItem('jj_lang') === 'ar' ? 'ar' : 'en',
        ...extra,
      }),
    }).catch(() => {});
  } catch {
    /* analytics never breaks the app */
  }
}

/** Where a link was shared (?src=whatsapp, ?utm_source=tiktok, QR posters use ?src=qr). */
export function linkSource(): string | undefined {
  const p = new URLSearchParams(location.search);
  return p.get('src') || p.get('utm_source') || undefined;
}

/** Shrink a photo on the phone before upload (max side ``max`` px, JPEG). */
export function resizeImage(file: File, max = 1280, quality = 0.85): Promise<string> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    const url = URL.createObjectURL(file);
    img.onload = () => {
      const scale = Math.min(1, max / Math.max(img.width, img.height));
      const c = document.createElement('canvas');
      c.width = Math.round(img.width * scale);
      c.height = Math.round(img.height * scale);
      c.getContext('2d')!.drawImage(img, 0, 0, c.width, c.height);
      URL.revokeObjectURL(url);
      resolve(c.toDataURL('image/jpeg', quality));
    };
    img.onerror = () => reject(new Error('That file is not a photo.'));
    img.src = url;
  });
}
