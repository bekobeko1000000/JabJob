"""AI helpers. Communication only: transcripts, captions, tag suggestions,
spoken-language hints and the job chat. Nothing here looks at faces,
emotions or personality, and nothing here rejects a candidate.

Every function works without any API key (rule-based fallback), so the MVP
runs end to end offline. Providers are switched on with settings:

* Job chat: ``ANTHROPIC_API_KEY`` (or the ``jabjob.anthropic_api_key``
  system parameter). Model: ``JABJOB_CLAUDE_MODEL``, default claude-opus-5-5.
* Speech to text: ``JABJOB_STT`` = ``none`` (default), ``elevenlabs`` or
  ``openai`` with ``JABJOB_STT_API_KEY``.
"""
import datetime
import difflib
import json
import logging
import os
import re
import uuid
import urllib.request

_logger = logging.getLogger(__name__)

DEFAULT_CLAUDE_MODEL = 'claude-opus-5-5'

FILLERS = {
    'en': ['um', 'uh', 'erm', 'er', 'hmm', 'you know', 'i mean', 'like'],
    'ar': ['يعني', 'اممم', 'امم', 'آآ', 'اه', 'ايه ده', 'بص'],
}
LEVEL_ORDER = ['basic', 'conversational', 'fluent', 'native']


def _setting(env, name, default=None):
    value = os.environ.get(name.upper())
    if value:
        return value
    return env['ir.config_parameter'].sudo().get_param('jabjob.' + name.lower().replace('jabjob_', ''), default)


# ----------------------------------------------------------------------
# Speech to text
# ----------------------------------------------------------------------
def _multipart(fields, files):
    boundary = uuid.uuid4().hex
    body = bytearray()
    for name, value in fields.items():
        body += f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
    for name, (filename, data, ctype) in files.items():
        body += (f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'
                 f'Content-Type: {ctype}\r\n\r\n').encode()
        body += data + b'\r\n'
    body += f'--{boundary}--\r\n'.encode()
    return bytes(body), f'multipart/form-data; boundary={boundary}'


def _video_bytes(video):
    from . import storage
    if video.storage_backend == 's3' and video.storage_key:
        return storage.fetch(video.env, video.storage_key)
    if video.attachment_id:
        return video.attachment_id.sudo().raw
    return None


def stt_enabled(env):
    provider = (_setting(env, 'JABJOB_STT', 'none') or 'none').lower()
    return provider in ('elevenlabs', 'openai') and bool(_setting(env, 'JABJOB_STT_API_KEY'))


def transcribe_bytes(env, data, mime='video/webm', lang=None, filename='video.webm'):
    """Speech to text on raw audio or video bytes. Returns (text, segments),
    (None, None) when no provider is set. Raises when the provider fails."""
    provider = (_setting(env, 'JABJOB_STT', 'none') or 'none').lower()
    key = _setting(env, 'JABJOB_STT_API_KEY')
    if provider == 'none' or not key or not data:
        return None, None
    if provider == 'elevenlabs':
        fields = {'model_id': 'scribe_v1', 'tag_audio_events': 'false'}
        if lang:
            fields['language_code'] = lang
        body, ctype = _multipart(fields, {'file': (filename, data, mime)})
        req = urllib.request.Request('https://api.elevenlabs.io/v1/speech-to-text', data=body,
                                     headers={'xi-api-key': key, 'Content-Type': ctype})
        with urllib.request.urlopen(req, timeout=120) as resp:  # noqa: S310
            out = json.loads(resp.read())
        words = [w for w in out.get('words', []) if w.get('type', 'word') == 'word']
        return out.get('text', ''), _words_to_segments(
            [(w.get('start', 0), w.get('end', 0), w.get('text', '')) for w in words])
    if provider == 'openai':
        fields = {'model': 'whisper-1', 'response_format': 'verbose_json'}
        if lang:
            fields['language'] = lang
        body, ctype = _multipart(fields, {'file': (filename, data, mime)})
        req = urllib.request.Request('https://api.openai.com/v1/audio/transcriptions', data=body,
                                     headers={'Authorization': f'Bearer {key}', 'Content-Type': ctype})
        with urllib.request.urlopen(req, timeout=120) as resp:  # noqa: S310
            out = json.loads(resp.read())
        return out.get('text', ''), [(s['start'], s['end'], s['text'].strip()) for s in out.get('segments', [])]
    return None, None


def transcribe(video):
    """Return (text, segments) where segments is a list of (start, end, text),
    or (None, None) when no provider is configured or it fails."""
    if not stt_enabled(video.env):
        return None, None
    data = _video_bytes(video)
    if not data:
        return None, None
    try:
        return transcribe_bytes(video.env, data, video.mime_type or 'video/webm')
    except Exception:
        _logger.exception('Speech to text failed for video %s', video.id)
    return None, None


def _words_to_segments(words, max_words=8):
    segments, chunk = [], []
    for w in words:
        chunk.append(w)
        if len(chunk) >= max_words or w[2].rstrip().endswith(('.', '?', '!', '؟')):
            segments.append((chunk[0][0], chunk[-1][1], ' '.join(c[2].strip() for c in chunk)))
            chunk = []
    if chunk:
        segments.append((chunk[0][0], chunk[-1][1], ' '.join(c[2].strip() for c in chunk)))
    return segments


def _ts(seconds):
    td = datetime.timedelta(seconds=max(0.0, seconds))
    total = td.total_seconds()
    h, rem = divmod(int(total), 3600)
    m, s = divmod(rem, 60)
    ms = int(round((total - int(total)) * 1000))
    return f'{h:02d}:{m:02d}:{s:02d}.{ms:03d}'


def segments_from_script(script, duration, max_words=8):
    """Spread a teleprompter script evenly over the video as rough captions."""
    words = (script or '').split()
    if not words or not duration:
        return []
    per_word = float(duration) / len(words)
    return [(i * per_word, min(float(duration), (i + max_words) * per_word), ' '.join(words[i:i + max_words]))
            for i in range(0, len(words), max_words)]


def to_vtt(segments):
    if not segments:
        return False
    lines = ['WEBVTT', '']
    for start, end, text in segments:
        lines += [f'{_ts(start)} --> {_ts(end)}', text, '']
    return '\n'.join(lines)


# ----------------------------------------------------------------------
# Communication hints
# ----------------------------------------------------------------------
def count_fillers(text, lang='en'):
    text = ' ' + re.sub(r'[^\w\s؀-ۿ]', ' ', (text or '').lower()) + ' '
    total = 0
    for filler in FILLERS.get(lang, []) + (FILLERS['en'] if lang != 'en' else []):
        total += len(re.findall(r'(?<=\s)' + re.escape(filler) + r'(?=\s)', text))
    return total


def communication_hints(transcript, duration, lang='en', source='stt', kind='vesume'):
    """Score spoken communication from a transcript. Returns a dict of video
    fields. A hint for people, not a decision."""
    words = len((transcript or '').split())
    duration = float(duration or 0)
    flags = []
    if kind == 'vesume':
        if duration and duration < 25:
            flags.append('too_short')
        if duration > 65:
            flags.append('too_long')
    elif duration > 95:
        flags.append('too_long')
    if source == 'stt' and words < 5:
        flags.append('no_speech')

    if not transcript or not duration:
        return {'quality_flags': ','.join(flags), 'words_per_minute': 0, 'filler_count': 0,
                'communication_score': 0, 'language_level': False,
                'communication_reason': reason_text(False, lang, 0, 0, 'none')}

    wpm = int(round(words / (duration / 60.0))) if duration else 0
    fillers = count_fillers(transcript, lang) if source == 'stt' else 0
    filler_rate = fillers / max(words, 1)

    score = 100
    if wpm < 90:
        score -= min(35, (90 - wpm) // 2)
    elif wpm > 185:
        score -= min(25, (wpm - 185) // 2)
    score -= min(30, int(filler_rate * 400))
    if 'too_short' in flags:
        score -= 15
    if 'too_long' in flags:
        score -= 5
    if words < 40 and kind == 'vesume':
        score -= 10
    score = max(0, min(100, score))
    if source == 'script':
        # read from a teleprompter: delivery only, so keep the hint modest
        score = min(score, 85)

    if score >= 85:
        level = 'fluent'
    elif score >= 65:
        level = 'conversational'
    else:
        level = 'basic'

    if source == 'script':
        # a read script says little about language level, so give delivery only
        level = False
    return {
        'words_per_minute': wpm,
        'filler_count': fillers,
        'communication_score': score,
        'language_level': level,
        'communication_reason': reason_text(level, lang, wpm, fillers, source),
        'quality_flags': ','.join(flags),
    }


LANG_NAMES = {'en': ('English', 'إنجليزي'), 'ar': ('Arabic', 'عربي'), 'fr': ('French', 'فرنساوي')}
LEVEL_NAMES = {'basic': ('Basic', 'مبتدئ'), 'conversational': ('Conversational', 'محادثة'),
               'fluent': ('Fluent', 'بطلاقة'), 'native': ('Native', 'لغة أم')}


def reason_text(level, spoken_lang, wpm, fillers, source, ui_lang='en'):
    """The one-line hint shown next to a video, in English or Egyptian Arabic."""
    ar = ui_lang == 'ar'
    if source == 'none' or not wpm:
        return 'لسه مفيش نص للفيديو، فمفيش تلميح.' if ar else 'No transcript yet, so no communication hint.'
    if 110 <= wpm <= 170:
        pace = 'سرعة كويسة' if ar else 'good pace'
    elif wpm < 110:
        pace = 'بطيء شوية' if ar else 'slow pace'
    else:
        pace = 'سريع شوية' if ar else 'fast pace'
    speed = f'{wpm} كلمة في الدقيقة، {pace}' if ar else f'{wpm} words a minute, {pace}'
    if source == 'script' or not level:
        parts = [('تلميح عن الإلقاء: ' if ar else 'Delivery hint: ') + speed]
    else:
        lname = LANG_NAMES.get(spoken_lang, (spoken_lang, spoken_lang))[1 if ar else 0]
        lvl = LEVEL_NAMES.get(level, (level, level))[1 if ar else 0]
        parts = [f'{lname} {lvl} (تلميح)' if ar else f'{lvl} {lname} (hint)', speed]
    if source == 'stt':
        if ar:
            parts.append(f'{fillers} كلمات حشو')
        else:
            parts.append(f'{fillers} filler word{"s" if fillers != 1 else ""}')
    else:
        parts.append('قرا من التليبرومبتر' if ar else 'read from the teleprompter')
    return ('، ' if ar else ', ').join(parts)


FEEDBACK = {
    'too_short': ('Your video is short. Aim for 30 to 60 seconds so employers hear enough.',
                  'الفيديو قصير. خليه من 30 لـ 60 ثانية عشان صاحب الشغل يسمع كفاية.'),
    'too_long': ('Your video is a little long. Keep it under 60 seconds for a Vesume, 90 for an answer.',
                 'الفيديو طويل شوية. خليه أقل من 60 ثانية للـ Vesume و90 للإجابة.'),
    'no_speech': ('We could not hear speech. Check your microphone and record somewhere quiet.',
                  'مسمعناش كلام. اتأكد من المايك وسجّل في مكان هادي.'),
    'slow': ('Try speaking a little faster and with more energy.', 'حاول تتكلم أسرع شوية وبحماس أكتر.'),
    'fast': ('Slow down slightly so every word is clear.', 'هدّي السرعة شوية عشان كل كلمة تبقى واضحة.'),
    'fillers': ('Try to cut filler words such as "um" and "like". A short pause sounds better.',
                'حاول تقلل كلمات الحشو زي "إممم" و"يعني". سكتة قصيرة أحسن.'),
    'good_vesume': ('Clear and well paced. Nice work!', 'واضح وسرعتك مظبوطة. شغل حلو!'),
    'good_answer': ('Clear answer. Nice work!', 'إجابة واضحة. شغل حلو!'),
}


def private_feedback(hints, kind, ui_lang='en'):
    i = 1 if ui_lang == 'ar' else 0
    keys = []
    wpm = hints.get('words_per_minute') or 0
    flags = (hints.get('quality_flags') or '').split(',')
    keys += [f for f in ('too_short', 'too_long', 'no_speech') if f in flags]
    if wpm and wpm < 100:
        keys.append('slow')
    if wpm > 180:
        keys.append('fast')
    if (hints.get('filler_count') or 0) > 3:
        keys.append('fillers')
    if not keys:
        keys.append('good_vesume' if kind == 'vesume' else 'good_answer')
    return ' '.join(FEEDBACK[k][i] for k in keys)


def suggest_skills(env, transcript, role=None):
    if not transcript:
        return env['jabjob.skill']
    text = ' ' + re.sub(r'[^\w\s؀-ۿ]', ' ', transcript.lower()) + ' '
    skills = role.skill_ids if role and role.skill_ids else env['jabjob.skill'].search([])
    found = env['jabjob.skill']
    for skill in skills:
        if any(f' {kw} ' in text for kw in skill.keyword_list()):
            found |= skill
    return found


def analyze_video(video):
    """Compute transcript, captions and hints for a jabjob.video. Returns vals."""
    text, segments = transcribe(video)
    source = 'stt'
    if not text and video.kind == 'vesume' and video.script:
        text, segments, source = video.script, segments_from_script(video.script, video.duration), 'script'
    if not text:
        source = 'none'
    lang = video.language_code or 'en'
    hints = communication_hints(text, video.duration, lang=lang, source=source, kind=video.kind)
    vals = dict(hints)
    vals.update({
        'transcript': text or False,
        'transcript_source': source,
        'captions_vtt': to_vtt(segments or []),
        'feedback_private': private_feedback(hints, video.kind),
    })
    skills = suggest_skills(video.env, text, video.role_id)
    vals['suggested_skill_ids'] = [(6, 0, skills.ids)]
    # Record the heard level next to the claimed level (spoken answers count most).
    # A language proof clip counts even from the script it was read from
    if hints.get('language_level') and (source == 'stt' or (video.kind == 'clip' and video.clip_type == 'language')):
        line = video.candidate_id.language_line_ids.filtered(lambda l: l.language_id.code == lang) \
            if video.candidate_id else video.env['jabjob.candidate.language']
        if line:
            line.sudo().ai_level = hints['language_level']
    return vals


# ----------------------------------------------------------------------
# Job chat
# ----------------------------------------------------------------------
JOB_SCHEMA = {
    'type': 'object',
    'properties': {
        'reply': {'type': 'string'},
        'ready': {'type': 'boolean'},
        'job': {
            'type': 'object',
            'properties': {
                'title': {'type': 'string'},
                'role': {'type': 'string'},
                'skills': {'type': 'array', 'items': {'type': 'string'}},
                'languages': {'type': 'array', 'items': {
                    'type': 'object',
                    'properties': {'code': {'type': 'string'},
                                   'min_level': {'type': 'string',
                                                 'enum': ['basic', 'conversational', 'fluent', 'native']}},
                    'required': ['code', 'min_level'], 'additionalProperties': False}},
                'area': {'type': 'string'},
                'availability': {'type': 'string',
                                 'enum': ['', 'full_time', 'part_time', 'shifts', 'event_days', 'internship',
                                          'freelance']},
                'headcount': {'type': 'integer'},
                'start_by': {'type': 'string', 'description': 'YYYY-MM-DD or empty'},
                'pay_min': {'type': 'number'},
                'pay_max': {'type': 'number'},
                'pay_period': {'type': 'string', 'enum': ['month', 'day', 'event']},
                'pay_currency': {'type': 'string', 'description': 'ISO code such as EGP, AED or USD, or empty'},
                'shift_notes': {'type': 'string'},
                'vesume_prompt': {'type': 'string'},
                'questions': {'type': 'array', 'items': {'type': 'string'}},
                'category': {'type': 'string'},
                'career_level': {'type': 'string',
                                 'enum': ['', 'student', 'entry', 'experienced', 'manager', 'senior']},
                'education_level': {'type': 'string',
                                    'enum': ['', 'none', 'secondary', 'diploma', 'bachelor', 'master', 'phd']},
                'workplace': {'type': 'string', 'enum': ['', 'onsite', 'hybrid', 'remote']},
                'benefits': {'type': 'array', 'items': {'type': 'string'}},
                'requirements': {'type': 'array', 'items': {'type': 'string'}},
                'description': {'type': 'string', 'description': 'The job description, plain text'},
            },
            'required': ['title', 'role', 'skills', 'languages', 'area', 'availability', 'headcount',
                         'start_by', 'pay_min', 'pay_max', 'pay_period', 'pay_currency', 'shift_notes',
                         'vesume_prompt', 'questions', 'category', 'career_level', 'education_level',
                         'workplace', 'benefits', 'requirements', 'description'],
            'additionalProperties': False,
        },
    },
    'required': ['reply', 'ready', 'job'],
    'additionalProperties': False,
}

DESCRIPTION_RULES = (
    'Write 60 to 130 words of plain text in the language the employer writes in (Egyptian Arabic stays simple and '
    'friendly): one or two sentences on the job, then 3 to 5 lines starting with "- " on the usual daily work of this '
    'job title, then one line on who it suits. Use only what the employer said plus the everyday duties anyone in this '
    'job has. No company name, pay, invented benefits, requirements, numbers or promises, and nothing about gender, '
    'age or looks.')

SYSTEM_PROMPT = """You are the JabJob hiring assistant. An employer describes a job in plain words and you turn it into a structured job card for a "No CV" hiring app where candidates apply with short videos.

Rules:
- Ask at most 2 or 3 short follow-up questions in total, one message at a time, only for what is missing and matters most: shifts or availability, pay range, start date, area. Keep each reply under 40 words.
- Set ready to true once role, area and pay are known, or once you have asked 3 follow-up questions.
- Use only role, category, skill, language and area names from the catalogue below. Leave a field empty ("" or 0) when unknown.
- Any job can be posted: when no role template fits, leave role empty, pick the closest category and write a clear title.
- Fill career level, minimum education, workplace (onsite, hybrid, remote) and benefits only when the employer states them.
- Employers type fast on a phone: read through typos and short forms ("Busienss dev manager" is a Business Development Manager). Never ask again for something they already answered.
- Set pay_currency to the currency the employer typed. Leave it empty when they did not name one.
- Write the Vesume prompt as one instruction to the candidate (what to say on video, 30 to 60 seconds), and 2 or 3 video reply questions about the actual job.
- Fill requirements (one short line each) only with what the employer states.
- Once the role is known, always write the job description. {description_rules} If the current card has one the employer edited, return it unchanged unless they ask to change it.
- When the employer dictates or pastes a job description of their own (several sentences on duties or conditions), that is the description: keep all their points, their order and their wording, ignore the word limit, and only remove filler words, repeats and speech-to-text slips.
- Never filter on gender, age or looks unless the role is a casting role. Do not invent requirements the employer did not state.
- Reply in the employer's language (English or Arabic).
Today is {today}.

Catalogue:
{catalogue}"""


def _catalogue(env):
    roles = env['jabjob.role'].search([])
    templates = roles.filtered(lambda r: not r.is_title)
    return json.dumps({
        'roles': [{'name': r.name, 'is_casting': r.is_casting, 'skills': r.skill_ids.mapped('name'),
                   'vesume_prompt': r.vesume_prompt or ''} for r in templates],
        # every other job title (all industries); "role" may be any of these names too
        'job_titles': (roles - templates).mapped('name'),
        'languages': [{'code': l.code, 'name': l.name} for l in env['jabjob.language'].search([])],
        'categories': env['jabjob.category'].search([]).mapped('name'),
        'areas': [a.display_name for a in env['jabjob.area'].search([])],
    }, ensure_ascii=False)


def _claude_key(env):
    return os.environ.get('ANTHROPIC_API_KEY') or env['ir.config_parameter'].sudo().get_param('jabjob.anthropic_api_key')


def job_chat(env, job, history):
    """history: list of {'author': 'employer'|'assistant', 'body': str}.
    Returns {'reply', 'ready', 'job'} (job is the card dict)."""
    if _claude_key(env):
        try:
            return _job_chat_claude(env, job, history)
        except Exception:
            _logger.exception('Claude job chat failed; using the rule-based assistant')
    return RuleBasedJobChat(env).run(job, history)


def _job_chat_claude(env, job, history):
    import anthropic  # installed in the JabJob Odoo image
    client = anthropic.Anthropic(api_key=_claude_key(env))
    model = os.environ.get('JABJOB_CLAUDE_MODEL') or DEFAULT_CLAUDE_MODEL
    messages = []
    for m in history:
        role = 'user' if m['author'] == 'employer' else 'assistant'
        if messages and messages[-1]['role'] == role:
            messages[-1]['content'] += '\n' + m['body']
        else:
            messages.append({'role': role, 'content': m['body']})
    if messages and messages[0]['role'] != 'user':
        messages = messages[1:]
    current = json.dumps(job.to_api(detail=True), ensure_ascii=False, default=str)
    messages[-1]['content'] += f'\n\n(Current job card, for reference: {current})'
    response = client.beta.messages.create(
        model=model,
        max_tokens=8000,   # room for a long description of the employer's own
        betas=['server-side-fallback-2026-07-01'],
        fallbacks='default',
        system=SYSTEM_PROMPT.format(today=datetime.date.today().isoformat(), catalogue=_catalogue(env),
                                    description_rules=DESCRIPTION_RULES),
        messages=messages,
        output_config={'effort': 'low', 'format': {'type': 'json_schema', 'schema': JOB_SCHEMA}},
    )
    if response.stop_reason == 'refusal':
        raise RuntimeError('Claude declined the job chat request')
    text = next(b.text for b in response.content if b.type == 'text')
    return json.loads(text)


CURRENCY_WORDS = {
    'EGP': ('egp', 'le', 'l.e', 'egyptian pound', 'egyptian pounds', 'pounds', 'جنيه', 'ج.م'),
    'AED': ('aed', 'dhs', 'dh', 'dirham', 'dirhams', 'درهم'),
    'SAR': ('sar', 'riyal', 'riyals', 'ريال'),
    'USD': ('usd', '$', 'dollar', 'dollars', 'دولار'),
    'EUR': ('eur', '€', 'euro', 'euros', 'يورو'),
    'GBP': ('gbp', '£', 'sterling'),
}
_CURRENCY_RE = {
    code: re.compile('|'.join(
        # symbols stand anywhere; "le" and "dh" only count next to a number ("9000 LE")
        re.escape(w) if not w[0].isalpha()
        else rf'(?<=\d)\s*{re.escape(w)}\b|\b{re.escape(w)}\s*(?=\d)' if len(w) <= 3 and w not in ('egp', 'aed', 'sar', 'usd', 'eur', 'gbp')
        else rf'(?<![^\W\d_]){re.escape(w)}(?![^\W\d_])' for w in words))
    for code, words in CURRENCY_WORDS.items()}


def currency_in(text):
    """The ISO code of the last currency named in the text, or ''."""
    found, at = '', -1
    for code, rx in _CURRENCY_RE.items():
        for m in rx.finditer((text or '').lower()):
            if m.start() > at:
                found, at = code, m.start()
    return found


# Short forms people type on a phone, spelled out before looking for the role
SHORT_FORMS = [(re.compile(r'\b' + k + r'\b'), v) for k, v in (
    (r'bdm', 'business development manager'), (r'(?:business|biz|bus) dev', 'business development'),
    (r'mgr', 'manager'), (r'asst', 'assistant'), (r'rep', 'representative'), (r'exec', 'executive'),
    (r'dev', 'developer'))]

# Words around the job title in "I need a drone pilot in Maadi, full time"
_LEAD_IN_RE = re.compile(
    r"^(?:(?:hi|hello|hey|please|i|we|i'm|we're|am|are|is|it|it's|its|the|this|job|role|title|position|for|need|want|"
    r'looking|hiring|hire|to|a|an|some|of|one|\d+)\b[\s,.:!-]*)+', re.I)
_TITLE_END_RE = re.compile(r'[,.;:!?\n]|\s(?:in|at|for|with|who|that|from|to|near|starting|full|part|\d)\b', re.I)
_NOT_A_TITLE_RE = re.compile(
    r"\b(?:answer(?:ed)?|already|told|said|yes|no|ok|okay|thanks?|what|why|how|help|hi|hello|hey|someone|somebody|"
    r'people|staff|employees?|again|month(?:ly)?|salary|pay|asap)\b', re.I)


class RuleBasedJobChat:
    """Offline assistant: pulls role, count, area, languages, pay and start
    from the employer's words, then asks for what is missing."""

    NUMBER_WORDS = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7,
                    'eight': 8, 'nine': 9, 'ten': 10, 'a': 1, 'an': 1}
    LEVEL_WORDS = [('native', 'native'), ('fluent', 'fluent'), ('excellent', 'fluent'), ('good', 'conversational'),
                   ('conversational', 'conversational'), ('basic', 'basic')]
    ASK_ROLE = 'Which role is this for? For example receptionist, barista or sales associate.'
    ASK_ROLE_AGAIN = 'What should the job title say? Type just the title, for example "Sales manager".'

    def __init__(self, env):
        self.env = env

    def run(self, job, history):
        card = self._extract(history, job)
        said = [m['body'] for m in history if m['author'] == 'assistant']
        missing = []
        if not card['title']:
            missing.append(self.ASK_ROLE_AGAIN if self.ASK_ROLE in said else self.ASK_ROLE)
        if not card['area']:
            missing.append('Which city and area is the job in?')
        if not card['availability']:
            missing.append('Is it full time, part time, shifts or event days?')
        if not card['pay_min'] and not card['pay_max']:
            missing.append('What pay range can you offer, and is it per month, day or event?')
        if not card['start_by']:
            missing.append('When should they start?')
        # One try per question: an answer we could not read is fixed on the card, not asked for again.
        # Only the title is a must.
        to_ask = [q for q in missing if q not in said or q == self.ASK_ROLE_AGAIN]
        ready = bool(card['title']) and (not to_ask or len(said) >= 3 or bool(
            card['area'] and (card['pay_min'] or card['pay_max'])))
        if ready:
            reply = (f"Here is your job card: {card['headcount']} x {card['title']}"
                     f"{' in ' + card['area'] if card['area'] else ''}. Check the details and video questions, "
                     f"then publish. You can keep chatting to change anything.")
        else:
            reply = to_ask[0]
        return {'reply': reply, 'ready': ready, 'job': card}

    # -- role and title ------------------------------------------------
    def _role_words(self):
        """[(role, word)] for every name (English and Arabic) and keyword that identifies a role."""
        roles = self.env['jabjob.role'].with_context(lang='en_US').search([])
        arabic = {r.id: r.name for r in roles.with_context(lang='ar_001')}
        pairs = []
        for r in roles:
            words = [r.name, arabic.get(r.id) or ''] + (r.keywords or '').split(',')
            pairs += [(r, w) for w in {w.strip().lower() for w in words} if w]
        return pairs

    @staticmethod
    def _longest(pairs, text):
        """The role whose matched word is longest, so "medical receptionist" wins over "receptionist"
        and "call centre agent, German" over "call centre"."""
        role, hit = None, ''
        for r, w in pairs:
            if len(w) > len(hit) and re.search(r'(?<!\w)' + re.escape(w) + r's?(?!\w)', text):
                role, hit = r, w
        return role, hit

    @staticmethod
    def _fix_typos(pairs, text):
        """Spell out short forms and correct words that are nearly a word of a job title."""
        for rx, full in SHORT_FORMS:
            text = rx.sub(full, text)
        vocab = {t for _r, w in pairs for t in re.findall(r'[a-z]{5,}', w)}

        def fix(m):
            word = m.group(0)
            if word in vocab or word.rstrip('s') in vocab:
                return word
            near = [n for n in difflib.get_close_matches(word, vocab, n=3, cutoff=0.84) if n[0] == word[0]]
            return near[0] if near else word
        return re.sub(r'[a-z]{5,}', fix, text)

    def _find_role(self, messages):
        """(role, matched word, text it was found in)."""
        pairs = self._role_words()
        text = ' '.join(messages)
        role, hit = self._longest(pairs, text)
        # Long sentences are full of ordinary words, so there a corrected reading only helps when
        # nothing was found; in a short message it may also find a fuller title.
        fixed = ' '.join(self._fix_typos(pairs, m) if not role or len(m.split()) <= 6 else m for m in messages)
        role2, hit2 = self._longest(pairs, fixed)
        if len(hit2) > len(hit):
            return role2, hit2, fixed
        return role, hit, text

    def _typed_title(self, history):
        """The job title in the employer's own words, for a job that is not in the catalogue."""
        asked = insist = False
        for m in history:
            if m['author'] == 'assistant':
                asked = m['body'] in (self.ASK_ROLE, self.ASK_ROLE_AGAIN)
                insist = m['body'] == self.ASK_ROLE_AGAIN
                continue
            title = _LEAD_IN_RE.sub('', m['body'].strip())
            title = _TITLE_END_RE.split(title, maxsplit=1)[0].strip(' "\'-')
            # A first message or an answer to "which role"; the second time we ask, take what they type.
            if asked and insist and title and not re.search(r'\banswer(?:ed)?\b|\balready\b', title, re.I):
                return title[:1].upper() + title[1:80]
            if (asked or m is history[0]) and 1 <= len(title.split()) <= 5 and len(title) >= 3 \
                    and not _NOT_A_TITLE_RE.search(title) and not self._is_place(title):
                return title[:1].upper() + title[1:80]
        return ''

    def _suggested(self, role):
        """(Vesume prompt, video questions) for a role, or for a title the catalogue does not have."""
        if isinstance(role, str):
            role = self.env['jabjob.role'].new({'name': role})
        return role.jj_prompt(), role.jj_questions()

    def _is_place(self, text):
        low = text.lower()
        return any(low in (a.name.lower(), a.city.lower()) for a in self.env['jabjob.area'].search([]))

    def _extract(self, history, job):
        env = self.env
        card = job.to_api(detail=True)
        messages = [m['body'].lower() for m in history if m['author'] == 'employer']
        low = ' '.join(messages)
        # A whole description names other jobs too ("reports to the operations manager"): its first line has the title
        heads = [m.strip().splitlines()[0] if len(m.split()) >= 40 else m for m in messages if m.strip()]
        role, hit, role_text = self._find_role(heads)
        if not role and heads != messages and not self._typed_title(history):
            role, hit, role_text = self._find_role(messages)
        if not role:
            role = job.jabjob_role_id
            hit = role.name.lower() if role else ''
        stem = re.escape(hit.split()[0][:5]) if hit else r'\w'
        headcount = card.get('headcount') or 1
        m = re.search(r'\b(\d{1,3})\s+(?:\w+\s+){0,3}?' + stem, role_text)
        if m:
            headcount = int(m.group(1))
        else:
            m = re.search(r'\b(' + '|'.join(self.NUMBER_WORDS) + r')\s+(?:\w+\s+)?(?:' + (stem if hit else 'xxxx') + ')', role_text)
            if m:
                headcount = self.NUMBER_WORDS[m.group(1)]
        area = None
        # most specific first: "Dubai Marina" before "Dubai"
        for a in env['jabjob.area'].search([]).sorted(lambda a: -len(a.name)):
            if re.search(r'\b' + re.escape(a.name.lower()) + r'\b', low):
                area = a
                break
        if not area:
            for a in env['jabjob.area'].search([]):
                if a.city.lower() in low and a.name == a.city:
                    area = a
                    break
        area = area or job.area_id
        langs = {l['code']: l['min_level'] for l in card.get('languages', [])}
        for lang in env['jabjob.language'].search([]):
            m = re.search(r'(\w+)\s+' + re.escape(lang.name.lower()), low)
            if lang.name.lower() in low:
                level = 'conversational'
                if m:
                    for word, lvl in self.LEVEL_WORDS:
                        if m.group(1) == word:
                            level = lvl
                langs[lang.code] = level
        availability = card.get('availability') or ''
        for key, words in [('full_time', ['full time', 'full-time']), ('part_time', ['part time', 'part-time']),
                           ('shifts', ['shift', 'night', 'rotating']), ('event_days', ['event', 'weekend days'])]:
            if any(w in low for w in words):
                availability = key
                break
        pay_min, pay_max = card['pay']['min'], card['pay']['max']
        # "15k" and "15-20k" are thousands
        pay_text = re.sub(r'\b(\d{1,3})(?=\s*(?:-|–|to)\s*\d{1,3}\s*k\b)', r'\g<1>000', low)
        pay_text = re.sub(r'\b(\d{1,3})\s*k\b', r'\g<1>000', pay_text)
        nums = [float(n.replace(',', '')) for n in re.findall(r'\d[\d,]{2,}', pay_text)]
        nums = [n for n in nums if n >= 100]
        if nums:
            pay_min, pay_max = min(nums), max(nums)
        pay_period = card['pay']['period'] or 'month'
        if 'per day' in low or 'a day' in low or 'daily' in low:
            pay_period = 'day'
        elif 'per event' in low:
            pay_period = 'event'
        start_by = card.get('start_by') or ''
        today = datetime.date.today()
        if 'next month' in low:
            start_by = (today.replace(day=1) + datetime.timedelta(days=32)).replace(day=1).isoformat()
        elif 'next week' in low:
            start_by = (today + datetime.timedelta(days=7)).isoformat()
        elif 'asap' in low or 'immediately' in low or 'urgent' in low:
            start_by = today.isoformat()
        skills = card.get('skills') and [s['name'] for s in card['skills']] or []
        if role:
            for s in role.skill_ids:
                if any(kw in low for kw in s.keyword_list()) and s.name not in skills:
                    skills.append(s.name)
        questions = [q['text'] for q in card.get('questions', [])]
        title = card['title'] if card.get('title') not in (None, 'New job') else ''
        if role and (role != job.jabjob_role_id or not title):
            title = role.name  # a role named in the chat; otherwise keep a title edited on the card
        title = title or self._typed_title(history)
        # Suggested texts follow the title; the employer's own are never replaced.
        prompt = card.get('vesume_prompt') or ''
        old = job.jabjob_role_id or job.name
        if title and title != job.name:
            old_prompt, old_questions = self._suggested(old)
            prompt = '' if prompt == old_prompt else prompt
            questions = [] if questions == old_questions else questions
        if title:
            new_prompt, new_questions = self._suggested(role or title)
            prompt = prompt or new_prompt
            questions = questions or new_questions
        return {
            'title': title or '',
            'role': role.name if role else '',
            'skills': skills,
            'languages': [{'code': c, 'min_level': lvl} for c, lvl in langs.items()],
            'area': area.display_name if area else (card['area']['name'] if card.get('area') else ''),
            'availability': availability,
            'headcount': headcount,
            'start_by': start_by,
            'pay_min': pay_min or 0,
            'pay_max': pay_max or 0,
            'pay_period': pay_period,
            'pay_currency': currency_in(low),
            'category': '' if role or job.category_id or not title else 'Other',
            'shift_notes': card.get('shift_notes') or '',
            'vesume_prompt': prompt,
            'questions': questions,
        }


def _pay_currency(env, code, area, job):
    """The currency the employer named. If they named none on a new job, the currency of the job's country."""
    # most currencies are archived in Odoo until someone turns them on
    Currency = env['res.currency'].with_context(active_test=False)
    code = (code or '').strip().upper()
    if code:
        found = Currency.search([('name', '=', code)], limit=1)
        if found:
            return found
    if not (job.pay_min or job.pay_max) or (job.jabjob_state == 'draft' and area != job.area_id):
        return area.country_id.currency_id
    return Currency


def apply_job_card(env, job, card):
    """Write an assistant job card onto an hr.job."""
    vals = {}
    role = env['jabjob.role'].search([('name', '=ilike', card.get('role') or '')], limit=1)
    if role:
        vals['jabjob_role_id'] = role.id
    title = (card.get('title') or '').strip() or (role.name if role else '')
    if title:
        vals['name'] = title
    skills = env['jabjob.skill'].search([('name', 'in', card.get('skills') or [])])
    vals['jabjob_skill_ids'] = [(6, 0, skills.ids)]
    if card.get('area'):
        area_name = card['area'].split(',')[0].strip()
        area = env['jabjob.area'].search([('name', '=ilike', area_name)], limit=1)
        if area:
            vals['area_id'] = area.id
    if card.get('availability'):
        vals['availability'] = card['availability']
    if card.get('category'):
        cat = env['jabjob.category'].search([('name', '=ilike', card['category'])], limit=1)
        if cat:
            vals['category_id'] = cat.id
    elif role and role.category_id and job.category_id in (
            env['jabjob.category'], env.ref('jabjob.cat_other', raise_if_not_found=False)):
        vals['category_id'] = role.category_id.id
    if title and not role and not job.jabjob_role_id and not job.category_id and not vals.get('category_id'):
        vals['category_id'] = env.ref('jabjob.cat_other').id   # a job needs one of the two to be published
    for key in ('career_level', 'education_level', 'workplace'):
        if card.get(key):
            vals[key] = card[key]
    if card.get('benefits'):
        vals['benefits'] = '\n'.join(b.strip() for b in card['benefits'] if b and b.strip())[:3000] or False
    if card.get('requirements'):
        vals['requirements'] = '\n'.join(r.strip()[:120] for r in card['requirements'] if r and r.strip())[:3000] or False
    vals['headcount'] = max(1, int(card.get('headcount') or 1))
    vals['no_of_recruitment'] = vals['headcount']
    if card.get('start_by'):
        try:
            vals['start_by'] = datetime.date.fromisoformat(card['start_by'])
        except ValueError:
            pass
    vals['pay_min'] = float(card.get('pay_min') or 0)
    vals['pay_max'] = float(card.get('pay_max') or 0)
    if card.get('pay_period'):
        vals['pay_period'] = card['pay_period']
    currency = _pay_currency(env, card.get('pay_currency'), env['jabjob.area'].browse(vals.get('area_id')) or job.area_id, job)
    if currency:
        vals['pay_currency_id'] = currency.id
    vals['shift_notes'] = card.get('shift_notes') or False
    if card.get('vesume_prompt'):
        vals['vesume_prompt'] = card['vesume_prompt']
    job.write(vals)
    if isinstance(card.get('description'), str) and card['description'].strip():
        job.jabjob_set_description(card['description'])
    # languages
    job.language_req_ids.unlink()
    for item in card.get('languages') or []:
        lang = env['jabjob.language'].search([('code', '=', (item.get('code') or '').lower())], limit=1)
        if lang and item.get('min_level') in LEVEL_ORDER:
            env['jabjob.job.language'].create({'job_id': job.id, 'language_id': lang.id,
                                               'min_level': item['min_level']})
    questions = [q.strip() for q in (card.get('questions') or []) if q and q.strip()]
    if questions and questions != job.question_ids.mapped('text'):
        job.jabjob_set_questions(questions[:5])
    return job


# ----------------------------------------------------------------------
# Job description
# ----------------------------------------------------------------------
_AVAILABILITY_AR = {'full_time': 'دوام كامل', 'part_time': 'دوام جزئي', 'shifts': 'شيفتات',
                    'event_days': 'أيام فعاليات', 'internship': 'تدريب', 'freelance': 'فريلانس'}
_AVAILABILITY_EN = {'full_time': 'full time', 'part_time': 'part time', 'shifts': 'shifts',
                    'event_days': 'event days', 'internship': 'internship', 'freelance': 'freelance'}


def _basic_description(job, arabic=False):
    """A plain description from the job card alone. No company name (the job may be confidential) and no pay
    (it may be hidden); both are shown by the job page itself when allowed."""
    job = job.with_context(lang='ar_001' if arabic else 'en_US')
    role = job.jabjob_role_id
    title = role.name if role and role.with_context(lang='en_US').name == job.with_context(lang='en_US').name else job.name
    area = job.area_id.display_name
    skills = (job.jabjob_skill_ids or role.skill_ids).mapped('name')[:5]
    i = 1 if arabic else 0
    langs = [f"{l.language_id.name} ({LEVEL_NAMES[l.min_level][i]})" for l in job.language_req_ids]
    when = (_AVAILABILITY_AR if arabic else _AVAILABILITY_EN).get(job.availability)
    if arabic:
        lines = [f"مطلوب {title}{f' (العدد: {job.headcount})' if job.headcount > 1 else ''}{f' في {area}' if area else ''}."]
        lines += [f'- الشغل اليومي فيه: {"، ".join(skills)}'] if skills else []
        lines += [f'- اللغات: {"، ".join(langs)}'] if langs else []
        lines += [f'- المواعيد: {when}'] if when else []
        lines += [f'- {job.shift_notes}'] if job.shift_notes else []
        lines.append('من غير CV: قدّم بفيديو قصير تعرّفنا فيه عليك وعلى خبرتك.')
    else:
        lines = [f"We are hiring{f' {job.headcount} people' if job.headcount > 1 else ''} for the job of {title}"
                 f"{f' in {area}' if area else ''}."]
        lines += [f'- Your daily work includes: {", ".join(skills)}'] if skills else []
        lines += [f'- Languages: {", ".join(langs)}'] if langs else []
        lines += [f'- Working time: {when}'] if when else []
        lines += [f'- {job.shift_notes}'] if job.shift_notes else []
        lines.append('No CV needed: apply with a short video about you and your experience.')
    return '\n'.join(lines)


def write_description(env, job, use_ai=True):
    """The job description as plain text, from the job card and what the employer said in the chat."""
    said = '\n'.join(m.body for m in job.chat_message_ids if m.author == 'employer')
    arabic = bool(re.search('[\u0600-\u06ff]', said or job.name or ''))
    if use_ai and _claude_key(env):
        try:
            import anthropic
            client = anthropic.Anthropic(api_key=_claude_key(env), timeout=40.0)
            card = job.to_api(detail=True)
            for key in ('employer', 'pay', 'share_token', 'description'):
                card.pop(key, None)
            response = client.beta.messages.create(
                model=os.environ.get('JABJOB_CLAUDE_MODEL') or DEFAULT_CLAUDE_MODEL,
                max_tokens=2000,
                betas=['server-side-fallback-2026-07-01'],
                fallbacks='default',
                system='You write job descriptions for JabJob, a hiring app with no CVs. ' + DESCRIPTION_RULES
                       + ' Return only the description.',
                messages=[{'role': 'user', 'content': f'What the employer said:\n{said or "(nothing)"}\n\nJob card:\n'
                           + json.dumps(card, ensure_ascii=False, default=str)}],
                output_config={'effort': 'low'},
            )
            if response.stop_reason != 'refusal':
                text = ''.join(b.text for b in response.content if b.type == 'text').strip()
                if text:
                    return text[:4000]
        except Exception:
            _logger.exception('Claude job description failed; using the basic one')
    return _basic_description(job, arabic)


# ----------------------------------------------------------------------
# Job slides: rewrite the description, write a question
# ----------------------------------------------------------------------
REWRITE_PROMPT = """You edit a job description for JabJob, a hiring app with no CVs. You get the current text and the change the employer asked for, often dictated on a phone, so read through typos and slips.
Make that change and leave everything else exactly as it is: same language, same wording, same layout (plain text, list lines start with "- "). Never add duties, benefits, numbers, requirements or promises the employer did not ask for, and nothing about gender, age or looks. Return only the full new description."""

QUESTION_PROMPT = """You write one interview question for JabJob. A candidate answers it on video in up to 90 seconds, in one take.
Write one clear, open question about the real work of this job, at most 30 words, easy to say out loud, asking one thing. Use the language of the employer's note, or of the job when there is no note (Egyptian Arabic stays simple and friendly).
If the employer says what they want to know, ask exactly that. If there is a current question, change it as they ask, or with no note write a better version. Do not repeat the other questions. Never ask about gender, age, looks, religion, marriage, children, pregnancy or health. Return only the question."""


def _claude_text(env, system, prompt, max_tokens=3000):
    """One plain-text answer from Claude, or '' when there is no key or the call fails."""
    if not _claude_key(env):
        return ''
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=_claude_key(env), timeout=40.0)
        response = client.beta.messages.create(
            model=os.environ.get('JABJOB_CLAUDE_MODEL') or DEFAULT_CLAUDE_MODEL,
            max_tokens=max_tokens,
            betas=['server-side-fallback-2026-07-01'],
            fallbacks='default',
            system=system,
            messages=[{'role': 'user', 'content': prompt}],
            output_config={'effort': 'low'},
        )
        if response.stop_reason in ('refusal', 'max_tokens'):
            return ''
        return ''.join(b.text for b in response.content if b.type == 'text').strip()
    except Exception:
        _logger.exception('Claude could not write the job slide')
        return ''


def rewrite_description(env, job, text, note):
    """The description with the employer's change made, or '' when the assistant is not available."""
    return _claude_text(env, REWRITE_PROMPT, f'Job title: {job.name}\n\nCurrent description:\n{text}\n\n'
                                             f'Change to make:\n{note}')[:4000]


SPARE_QUESTIONS = [
    ('Walk us through a normal working day in your last job.', 'احكيلنا عن يوم شغل عادي في آخر شغلانة ليك.'),
    ('Tell us about something at work you are proud of, and what you did.',
     'احكيلنا عن حاجة عملتها في الشغل وفخور بيها.'),
    ('Tell us about a time a customer or colleague was upset. What did you do?',
     'احكيلنا عن مرة عميل أو زميل كان متضايق. عملت إيه؟'),
    ('What would you do in your first week with us?', 'هتعمل إيه في أول أسبوع معانا؟'),
    ('How do you organise your work when many things are urgent at once?',
     'بترتب شغلك إزاي لما كذا حاجة تبقى مستعجلة في نفس الوقت؟'),
    ('What do you find hardest in this kind of work, and how do you deal with it?',
     'إيه أصعب حاجة في الشغل ده بالنسبة لك، وبتتعامل معاها إزاي؟'),
]


def write_question(env, job, note='', current='', others=()):
    """One video question for the job. Without the assistant: the employer's own words as a question,
    or one from a short list that the job does not have yet."""
    note, current = (note or '').strip(), (current or '').strip()
    others = [o.strip() for o in others if o and o.strip()]
    card = {'title': job.name, 'skills': job.jabjob_skill_ids.mapped('name'),
            'languages': job.language_req_ids.language_id.mapped('name'),
            'description': job._plain(job.description)[:2000]}
    text = _claude_text(env, QUESTION_PROMPT, '\n\n'.join([
        f'Job:\n{json.dumps(card, ensure_ascii=False)}',
        f'Other questions (do not repeat):\n{chr(10).join(others) or "(none)"}',
        f'Current question:\n{current or "(none)"}',
        f'What the employer wants:\n{note or "(nothing said: suggest a useful one)"}']), max_tokens=1000)
    if text:
        return text.strip('"“” \n')[:500]
    if note and current:
        return ''   # changing a text as asked needs the assistant
    if note:
        text = _basic_tidy(note)
        return text[:500]
    arabic = bool(re.search('[\u0600-\u06ff]', ' '.join([job.name or ''] + others)))
    spare = [q[1 if arabic else 0] for q in SPARE_QUESTIONS]
    return next((q for q in spare if q not in others and q != current), '')


# ----------------------------------------------------------------------
# Teleprompter script help (only when the candidate asks)
# ----------------------------------------------------------------------
POLISH_PROMPT = """You lightly clean up what a job candidate said or typed, so they can read it from a teleprompter in a short video resume (a "Vesume").
Employers must hear the real person, so the result has to sound exactly like them on a good take, not like a writer.

Do only this:
- Remove filler words (um, uh, like, you know, يعني, اممم), repeats and false starts.
- Put their sentences in a sensible order (who they are, experience, what they are good at, why this job) and add punctuation.
- Fix only obvious grammar slips, keeping their own words wherever possible.

Never:
- Add any fact, skill, task, employer, number, language, achievement, adjective about themselves or claim they did not say.
- Swap their simple words for fancier ones, or make them sound more senior, fluent or confident than they are. Keep their vocabulary level and tone, even if it is basic.
- Change Egyptian colloquial Arabic into formal Arabic, or translate. Keep the language and dialect they used.
- Make it longer than what they said. Keep it at most {max_words} words; if it is longer, drop repeats and the least important details. If it is short, leave it short.

Return only the cleaned-up script: no title, no quotes, no notes.

Example (English)
Notes: um so hi I'm Ahmed I uh I work in a cafe since one year making coffee and and cashier also and I'm good with people I think
Script: Hi, I'm Ahmed. I work in a cafe since one year, making coffee and also as a cashier. I'm good with people, I think.

Example (Egyptian Arabic)
Notes: اممم أهلا أنا اسمي منى اشتغلت في استقبال فندق سنتين يعني كنت بعمل تشيك ان وحجوزات وبتكلم عربي وانجليزي
Script: أهلاً، أنا اسمي منى. اشتغلت في استقبال فندق سنتين، كنت بعمل تشيك إن وحجوزات. وبتكلم عربي وإنجليزي."""

_NUM_RE = re.compile(r'\d+')


def _feels_like_them(original, cleaned):
    """Guard: the AI version may not be longer than what the candidate said, and may not
    bring in numbers they did not say. Otherwise we keep the basic clean-up instead."""
    if len(cleaned.split()) > len(original.split()) * 1.1 + 5:
        return False
    if set(_NUM_RE.findall(cleaned)) - set(_NUM_RE.findall(original)):
        return False
    return True


FILLER_RE = re.compile(r'\b(?:um+|uh+|erm+|er|hmm+|you know|i mean)\b[,.]?\s*|(?:اممم|امم|آآ+)\s*', re.I)


def script_bounds(wpm=130, min_s=30, max_s=60):
    try:
        wpm = int(wpm or 130)
    except (TypeError, ValueError):
        wpm = 130
    wpm = max(70, min(180, wpm))
    return int(-(-min_s * wpm // 60)), int(max_s * wpm // 60)


def fit_words(text, max_words):
    """Cut a script to at most max_words, at a sentence end when there is one."""
    words = (text or '').split()
    if len(words) <= max_words:
        return (text or '').strip()
    cut = ' '.join(words[:max_words])
    ends = [m.end() for m in re.finditer(r'[.!?؟]', cut)]
    if ends and ends[-1] > len(cut) * 0.5:
        return cut[:ends[-1]].strip()
    return cut.rstrip(',،;: ') + '.'


def _basic_tidy(script):
    text = FILLER_RE.sub('', script or '')
    text = re.sub(r'\b(\w+)( \1\b)+', r'\1', text, flags=re.I)  # "I I am" -> "I am"
    text = re.sub(r'\s+', ' ', text).strip()
    sentences = re.split(r'(?<=[.!?؟])\s+', text)
    text = ' '.join(s[:1].upper() + s[1:] for s in sentences if s)
    if text and text[-1] not in '.!?؟':
        text += '.'
    return text


def tidy_script(env, script, role=None, wpm=130, min_s=30, max_s=60):
    """Lightly clean up rough (often dictated) notes for the teleprompter: no fillers or
    repeats, better order and punctuation, the candidate's own words, tone, level and
    dialect. Never adds facts and never makes it longer than they said. Over the time
    limit it is cut to fit. Without a Claude key: a basic clean-up and cut."""
    script = (script or '').strip()
    if not script:
        return ''
    _min_words, max_words = script_bounds(wpm, min_s, max_s)
    basic = fit_words(_basic_tidy(script), max_words)
    if _claude_key(env):
        try:
            import anthropic
            client = anthropic.Anthropic(api_key=_claude_key(env))
            prompt = f'Notes:\n{script}'
            if role:
                prompt = f'Job they are recording for (for ordering only, add nothing from it): {role.name}\n\n' + prompt
            response = client.beta.messages.create(
                model=os.environ.get('JABJOB_CLAUDE_MODEL') or DEFAULT_CLAUDE_MODEL,
                max_tokens=2000,
                betas=['server-side-fallback-2026-07-01'],
                fallbacks='default',
                system=POLISH_PROMPT.format(max_words=max_words),
                messages=[{'role': 'user', 'content': prompt}],
                output_config={'effort': 'low'},
            )
            if response.stop_reason != 'refusal':
                text = ''.join(b.text for b in response.content if b.type == 'text').strip()
                if text and _feels_like_them(script, text):
                    return fit_words(text, max_words)
                if text:
                    _logger.info('AI script clean-up added length or numbers; using the basic clean-up')
        except Exception:
            _logger.exception('Claude script clean-up failed; using basic tidy')
    return basic


# ----------------------------------------------------------------------
# Vesume -> profile pre-fill (suggestions the candidate confirms; never saved on its own)
# ----------------------------------------------------------------------
PROFILE_SCHEMA = {
    'type': 'object',
    'properties': {
        'headline': {'type': 'string'},
        'job_titles': {'type': 'array', 'items': {'type': 'string'}},
        'years_experience': {'type': 'integer'},
        'career_level': {'type': 'string', 'enum': ['', 'student', 'entry', 'experienced', 'manager', 'senior']},
        'education_level': {'type': 'string',
                            'enum': ['', 'none', 'secondary', 'diploma', 'bachelor', 'master', 'phd']},
        'languages': {'type': 'array', 'items': {
            'type': 'object',
            'properties': {'code': {'type': 'string'},
                           'level': {'type': 'string', 'enum': ['basic', 'conversational', 'fluent', 'native']}},
            'required': ['code', 'level'], 'additionalProperties': False}},
        'skills': {'type': 'array', 'items': {'type': 'string'}},
        'experiences': {'type': 'array', 'items': {
            'type': 'object',
            'properties': {'title': {'type': 'string'}, 'company': {'type': 'string'},
                           'is_current': {'type': 'boolean'}},
            'required': ['title', 'company', 'is_current'], 'additionalProperties': False}},
    },
    'required': ['headline', 'job_titles', 'years_experience', 'career_level', 'education_level', 'languages',
                 'skills', 'experiences'],
    'additionalProperties': False,
}

PROFILE_PROMPT = """You read the transcript of a job candidate's short video resume and pull out profile facts they actually said.
Only use facts stated in the transcript. Never guess or add anything. Leave a field empty ("", 0 or []) when it was not said.
- job_titles: the jobs they do or want (at most 3), in the transcript's language.
- years_experience: total years of work they mention (0 if not said).
- career_level: student, entry (0-3 years), experienced (3-8 years, not a manager), manager, senior; "" if unclear.
- languages: ISO 639-1 codes they say they speak, with the level they claim (native for their mother tongue).
- skills: names from this skill list only: {skills}
- experiences: past or current jobs they name (title and company, company "" if not named).
- headline: one line under 80 characters, e.g. "Hotel receptionist, 3 years, English and Arabic"."""

LANG_WORDS = {
    'en': ('english', 'انجليزي', 'إنجليزي', 'انجليزى', 'إنجليزى', 'الانجليزي', 'الإنجليزي'),
    'ar': ('arabic', 'عربي', 'العربي', 'عربى'),
    'fr': ('french', 'فرنساوي', 'فرنسي', 'الفرنساوي'),
    'de': ('german', 'ألماني', 'الماني', 'الألماني'),
    'it': ('italian', 'إيطالي', 'ايطالي'),
    'es': ('spanish', 'إسباني', 'اسباني'),
    'ru': ('russian', 'روسي'),
    'tr': ('turkish', 'تركي'),
}
EDU_WORDS = [('phd', ('phd', 'doctorate', 'دكتوراه')), ('master', ('master', 'mba', 'ماجستير')),
             ('bachelor', ('bachelor', 'university', 'faculty', 'degree', 'graduated', 'كلية', 'جامعة', 'بكالوريوس',
                           'ليسانس', 'اتخرجت')),
             ('diploma', ('diploma', 'institute', 'دبلوم', 'معهد')), ('secondary', ('high school', 'ثانوي', 'ثانوية'))]
ARABIC_DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789')


def _rule_profile(env, text):
    low = (text or '').lower().translate(ARABIC_DIGITS)
    out = {'headline': '', 'job_titles': [], 'years_experience': 0, 'career_level': '', 'education_level': '',
           'languages': [], 'skills': [], 'experiences': []}
    m = re.search(r'(\d{1,2})\s*(\+\s*)?(years|year|yrs|سنين|سنوات|سنة|سنه)', low)
    if m:
        years = int(m.group(1))
        out['years_experience'] = years
        out['career_level'] = 'entry' if years <= 3 else 'experienced'
    if any(w in low for w in ('student', 'طالب', 'طالبة')):
        out['career_level'] = 'student'
    for code, words in LANG_WORDS.items():
        if any(w in low for w in words):
            level = 'fluent' if re.search(r'(fluent|excellent|بطلاقة|ممتاز)[^.]{0,30}' + re.escape(words[0]), low) \
                else 'conversational'
            out['languages'].append({'code': code, 'level': level})
    for level, words in EDU_WORDS:
        if any(w in low for w in words):
            out['education_level'] = level
            break
    out['skills'] = suggest_skills(env, text).mapped('name')
    for role in env['jabjob.role'].search([]):
        words = [role.name.lower()] + [w.strip().lower() for w in (role.keywords or '').split(',') if w.strip()]
        if any(w and re.search(r'\b' + re.escape(w) + r's?\b', low) for w in words):
            out['job_titles'].append(role.name)
    out['job_titles'] = out['job_titles'][:3]
    for m in re.finditer(r'\b(?:worked|work|working)\s+(?:as\s+(?:an?\s+)?)?([a-z ]{3,30}?)\s+(?:at|in|for)\s+([A-Z][\w&\']*(?:\s+[A-Z][\w&\']*){0,3})',
                         text or ''):
        out['experiences'].append({'title': m.group(1).strip().title(), 'company': m.group(2).strip(),
                                   'is_current': m.group(0).lower().startswith(('work ', 'working'))})
    out['experiences'] = out['experiences'][:3]
    if out['job_titles']:
        bits = [out['job_titles'][0]]
        if out['years_experience']:
            bits.append(f"{out['years_experience']} years")
        out['headline'] = ', '.join(bits)
    return out


def profile_from_transcript(env, text):
    """Profile facts heard in a Vesume transcript. Claude when a key is set, else rules."""
    text = (text or '').strip()
    if not text:
        return _rule_profile(env, '')
    if _claude_key(env):
        try:
            import anthropic
            client = anthropic.Anthropic(api_key=_claude_key(env))
            response = client.beta.messages.create(
                model=os.environ.get('JABJOB_CLAUDE_MODEL') or DEFAULT_CLAUDE_MODEL,
                max_tokens=2000,
                betas=['server-side-fallback-2026-07-01'],
                fallbacks='default',
                system=PROFILE_PROMPT.format(skills=', '.join(env['jabjob.skill'].search([]).mapped('name'))),
                messages=[{'role': 'user', 'content': text[:6000]}],
                output_config={'effort': 'low', 'format': {'type': 'json_schema', 'schema': PROFILE_SCHEMA}},
            )
            if response.stop_reason != 'refusal':
                return json.loads(next(b.text for b in response.content if b.type == 'text'))
        except Exception:
            _logger.exception('Claude profile pre-fill failed; using rules')
    return _rule_profile(env, text)
