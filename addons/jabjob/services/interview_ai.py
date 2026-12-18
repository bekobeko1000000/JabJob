"""AI help for live interviews: questions before the call, live notes and follow-ups during it,
and a summary with an evaluation after it.

Same rules as the rest of JabJob's AI (see services/ai.py):

* Communication and job-related content only. Nothing here looks at faces, emotions, accents
  as origin, age, gender, religion or looks, and nothing here hires or rejects anyone.
* Everything is a hint for the interviewer, with the candidate's own words as evidence.
* The interviewer gives the real scores. The AI scores are shown as suggestions.

Every function works without an API key (rule-based fallback), so the feature runs offline.
"""
import json
import logging
import os
import re

from .ai import DEFAULT_CLAUDE_MODEL, _claude_key

_logger = logging.getLogger(__name__)

CRITERIA = ('communication', 'skills', 'experience', 'fit')

GUARDRAILS = """Rules you always follow:
- Judge only what was said and how clearly it was said, against the job. Never comment on looks, face, emotions, voice as a sign of origin, age, gender, religion, family, health or anything else protected.
- Never decide to hire or reject. You write hints for a human interviewer.
- Back every judgement with the candidate's own words. If the transcript does not show it, say it was not covered.
- Write in the language of the interviewer's interface ({lang_name}), short and plain."""


def _lang_name(lang):
    return 'Arabic (Egyptian, simple)' if lang == 'ar' else 'English'


def _claude(env, system, content, schema, max_tokens=3000, effort='low'):
    """One structured Claude call; None when there is no key or it fails."""
    key = _claude_key(env)
    if not key:
        return None
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=key)
        response = client.beta.messages.create(
            model=os.environ.get('JABJOB_CLAUDE_MODEL') or DEFAULT_CLAUDE_MODEL,
            max_tokens=max_tokens,
            betas=['server-side-fallback-2026-07-01'],
            fallbacks='default',
            system=system,
            messages=[{'role': 'user', 'content': content}],
            output_config={'effort': effort, 'format': {'type': 'json_schema', 'schema': schema}},
        )
        if response.stop_reason == 'refusal':
            return None
        return json.loads(next(b.text for b in response.content if b.type == 'text'))
    except Exception:
        _logger.exception('Claude interview help failed; using rules')
        return None


# ----------------------------------------------------------------------
# What the AI knows about the job and the candidate
# ----------------------------------------------------------------------
def context_text(interview):
    """Job + candidate facts + what they already said on video, as plain text for the prompt."""
    app = interview.applicant_id
    job = app.job_id
    cand = app.jabjob_candidate_id
    lines = [f'JOB: {job.name}']
    if job.jabjob_role_id:
        lines.append(f'Role: {job.jabjob_role_id.name}')
    if job.requirements:
        lines.append('Requirements:\n' + job.requirements.strip())
    if job.jabjob_skill_ids:
        lines.append('Skills wanted: ' + ', '.join(job.jabjob_skill_ids.mapped('name')))
    if job.language_req_ids:
        lines.append('Languages wanted: ' + ', '.join(
            f'{l.language_id.name} ({l.min_level})' for l in job.language_req_ids))
    if job.min_experience:
        lines.append(f'Experience wanted: {job.min_experience}')
    if job.description:
        text = re.sub(r'<[^>]+>', ' ', str(job.description))
        lines.append('Description: ' + ' '.join(text.split())[:1500])
    if cand:
        lines.append(f'\nCANDIDATE: {cand.name}')
        if cand.headline:
            lines.append(f'Headline: {cand.headline}')
        if cand.years_experience:
            lines.append(f'Years of experience: {cand.years_experience}')
        if cand.skill_ids:
            lines.append('Skills: ' + ', '.join(cand.skill_ids.mapped('name')))
        if cand.language_line_ids:
            lines.append('Languages: ' + ', '.join(f'{l.language_id.name} ({l.level})' for l in cand.language_line_ids))
        for exp in cand.experience_ids:
            lines.append(f'Worked as: {exp.title} at {exp.company or "-"}' + (f' ({exp.summary})' if exp.summary else ''))
        for edu in cand.education_ids:
            lines.append(f'Studied: {edu.level} {edu.field_of_study or ""} at {edu.school or ""}'.strip())
        vesume = cand.best_vesume_id
        if vesume and vesume.transcript:
            lines.append('Their video resume said: ' + vesume.transcript[:2000])
    for v in app.reply_video_ids.filtered(lambda v: v.sent_date and v.transcript):
        lines.append(f'Video answer to "{v.question_text or ""}": {v.transcript[:800]}')
    if app.employer_notes:
        lines.append('Team notes so far: ' + app.employer_notes[:800])
    return '\n'.join(lines)


# ----------------------------------------------------------------------
# Questions before the call
# ----------------------------------------------------------------------
QUESTIONS_SCHEMA = {
    'type': 'object',
    'properties': {'questions': {'type': 'array', 'items': {
        'type': 'object',
        'properties': {'text': {'type': 'string'}, 'why': {'type': 'string'},
                       'area': {'type': 'string', 'enum': list(CRITERIA)}},
        'required': ['text', 'why', 'area'], 'additionalProperties': False}}},
    'required': ['questions'],
    'additionalProperties': False,
}

QUESTIONS_PROMPT = """You help an interviewer prepare a short live video interview (15-30 minutes) for a job in Egypt.
Write {count} interview questions, most important first:
- Mix: experience they claimed (ask for a real example), the job's must-have skills and languages, a situation question for this role, and their availability or practical fit.
- Make each question specific to this candidate and job. Do not repeat what their videos already answered clearly; dig into it instead.
- Never ask about age, marriage, children, religion, health, looks or anything unrelated to the job.
- "why": one short line telling the interviewer what to listen for.
""" + GUARDRAILS

RULE_QUESTIONS = {
    'en': [
        ('Tell me about a day in your last job. What exactly did you do?', 'Real tasks, not titles', 'experience'),
        ('Give me an example of a difficult customer or situation and how you handled it.', 'A concrete story with an outcome', 'skills'),
        ('Which of the skills in this job are you strongest at, and which would you need help with?', 'Honest self-view', 'skills'),
        ('Why this job, and why now?', 'Motivation that fits the role', 'fit'),
        ('When can you start, and can you work the hours and place of this job?', 'Practical fit', 'fit'),
        ('Do you have any questions for us?', 'Interest and preparation', 'communication'),
    ],
    'ar': [
        ('احكيلي عن يوم في آخر شغل ليك. كنت بتعمل إيه بالظبط؟', 'مهام حقيقية مش مسميات', 'experience'),
        ('اديني مثال لعميل أو موقف صعب وإزاي اتعاملت معاه.', 'قصة حقيقية ليها نتيجة', 'skills'),
        ('أنهي مهارة من مهارات الشغلانة دي إنت أقوى فيها، وأنهي محتاج فيها مساعدة؟', 'نظرة صادقة لنفسه', 'skills'),
        ('ليه الشغلانة دي، وليه دلوقتي؟', 'دافع مناسب للدور', 'fit'),
        ('تقدر تبدأ إمتى، وتقدر تشتغل في المواعيد والمكان ده؟', 'مناسب عملياً', 'fit'),
        ('عندك أي أسئلة لينا؟', 'اهتمام وتحضير', 'communication'),
    ],
}


def _rule_questions(interview, lang, count):
    app = interview.applicant_id
    job = app.job_id
    cand = app.jabjob_candidate_id
    out = []
    if cand and cand.experience_ids:
        exp = cand.experience_ids[0]
        where = exp.company or ('-' if lang == 'ar' else 'your last place')
        text = (f'احكيلي عن شغلك كـ {exp.title} في {where}. إيه أكتر حاجة اتعلمتها؟' if lang == 'ar' else
                f'Tell me about your work as {exp.title} at {where}. What did you learn most there?')
        out.append({'text': text, 'why': 'مثال حقيقي من خبرته' if lang == 'ar' else 'A real example from their profile',
                    'area': 'experience'})
    for line in job.language_req_ids[:1]:
        text = (f'خلّينا نكمل دقيقتين بالـ {line.language_id.name}: عرّفني بنفسك.' if lang == 'ar' else
                f'Let us switch to {line.language_id.name} for two minutes: introduce yourself.')
        out.append({'text': text, 'why': 'المستوى المطلوب: ' + line.min_level if lang == 'ar'
                    else f'Needed level: {line.min_level}', 'area': 'communication'})
    for skill in job.jabjob_skill_ids[:2]:
        text = (f'اديني مثال حقيقي استخدمت فيه {skill.name}.' if lang == 'ar' else
                f'Give me a real example where you used {skill.name}.')
        out.append({'text': text, 'why': 'مهارة مطلوبة' if lang == 'ar' else 'Must-have skill', 'area': 'skills'})
    for text, why, area in RULE_QUESTIONS['ar' if lang == 'ar' else 'en']:
        out.append({'text': text, 'why': why, 'area': area})
    return out[:count]


def generate_questions(interview, lang='en', count=8):
    env = interview.env
    data = _claude(env, QUESTIONS_PROMPT.format(count=count, lang_name=_lang_name(lang)),
                   context_text(interview), QUESTIONS_SCHEMA, effort='medium')
    if data and data.get('questions'):
        return [{'text': q['text'].strip(), 'why': q.get('why', '').strip(), 'area': q.get('area', 'skills')}
                for q in data['questions'] if q.get('text')][:count], 'ai'
    return _rule_questions(interview, lang, count), 'rules'


# ----------------------------------------------------------------------
# During the call: running notes and follow-up questions
# ----------------------------------------------------------------------
LIVE_SCHEMA = {
    'type': 'object',
    'properties': {
        'notes': {'type': 'array', 'items': {'type': 'string'}},
        'follow_ups': {'type': 'array', 'items': {'type': 'string'}},
        'covered': {'type': 'array', 'items': {'type': 'integer'}},
        'flags': {'type': 'array', 'items': {'type': 'string'}},
    },
    'required': ['notes', 'follow_ups', 'covered', 'flags'],
    'additionalProperties': False,
}

LIVE_PROMPT = """You sit next to an interviewer during a live video interview and help quietly. You get the job, the candidate's profile, the planned questions (numbered) and the transcript so far.
Return:
- notes: up to 8 short facts the candidate actually said that matter for the job (numbers, places, tools, examples). Newest last.
- follow_ups: up to 3 follow-up questions the interviewer could ask next, based on what was just said (vague answers, claims without an example, gaps against the job).
- covered: numbers of the planned questions the candidate has already answered.
- flags: up to 3 short things to double-check (e.g. something that does not match their profile). Facts only, never personal judgements.
""" + GUARDRAILS


def transcript_text(lines, limit=None):
    out = []
    for row in lines:
        mm, ss = divmod(int(row.get('t') or 0), 60)
        who = 'Interviewer' if row.get('who') == 'interviewer' else 'Candidate'
        out.append(f'[{mm:02d}:{ss:02d}] {who}: {row.get("text", "")}')
    text = '\n'.join(out)
    if limit and len(text) > limit:
        text = '...\n' + text[-limit:]
    return text


def _rule_live(interview, lines, questions, lang):
    cand_text = ' '.join(r.get('text', '') for r in lines if r.get('who') != 'interviewer')
    notes = []
    for sent in re.split(r'(?<=[.!?؟])\s+', cand_text):
        if re.search(r'\d', sent) and len(sent) < 200:
            notes.append(sent.strip())
    pending = [q for q in questions if not q.get('asked')]
    follow = []
    if lines and lines[-1].get('who') != 'interviewer':
        follow.append('ممكن تديني مثال حقيقي على كده؟' if lang == 'ar' else 'Can you give me a real example of that?')
    follow += [q['text'] for q in pending[:2]]
    return {'notes': notes[-8:], 'follow_ups': follow[:3], 'covered': [], 'flags': []}


def live_hints(interview, lines, questions, lang='en'):
    if not any(r.get('who') != 'interviewer' for r in lines):
        return None
    planned = '\n'.join(f'{i + 1}. {q.get("text", "")}' for i, q in enumerate(questions))
    content = (context_text(interview) + '\n\nPLANNED QUESTIONS:\n' + (planned or '(none)')
               + '\n\nTRANSCRIPT SO FAR:\n' + transcript_text(lines, limit=12000))
    data = _claude(interview.env, LIVE_PROMPT.format(lang_name=_lang_name(lang)), content, LIVE_SCHEMA,
                   max_tokens=1500, effort='low')
    if data:
        data['covered'] = [n - 1 for n in data.get('covered', []) if isinstance(n, int) and 0 < n <= len(questions)]
        data['source'] = 'ai'
        return data
    out = _rule_live(interview, lines, questions, lang)
    out['source'] = 'rules'
    return out


# ----------------------------------------------------------------------
# After the call: summary and evaluation
# ----------------------------------------------------------------------
SUMMARY_SCHEMA = {
    'type': 'object',
    'properties': {
        'summary': {'type': 'string'},
        'highlights': {'type': 'array', 'items': {'type': 'string'}},
        'concerns': {'type': 'array', 'items': {'type': 'string'}},
        'criteria': {'type': 'array', 'items': {
            'type': 'object',
            'properties': {'key': {'type': 'string', 'enum': list(CRITERIA)},
                           'score': {'type': 'integer', 'enum': [0, 1, 2, 3, 4, 5]},
                           'evidence': {'type': 'string'}},
            'required': ['key', 'score', 'evidence'], 'additionalProperties': False}},
        'answers': {'type': 'array', 'items': {
            'type': 'object',
            'properties': {'question': {'type': 'string'}, 'answer': {'type': 'string'}},
            'required': ['question', 'answer'], 'additionalProperties': False}},
        'next_steps': {'type': 'array', 'items': {'type': 'string'}},
    },
    'required': ['summary', 'highlights', 'concerns', 'criteria', 'answers', 'next_steps'],
    'additionalProperties': False,
}

SUMMARY_PROMPT = """The live interview below has ended. Write the interview report a hiring manager reads in two minutes, instead of a CV.
- summary: 4-6 sentences: who they are for this job, what they showed, the main open question.
- highlights / concerns: up to 5 each, each tied to what they said.
- criteria: score communication, skills, experience and fit from 1 (weak) to 5 (strong) against THIS job, with a short quote or fact as evidence. Score 0 when the interview did not cover it.
- answers: each question that was asked, with a one or two sentence summary of the answer.
- next_steps: up to 3 practical next steps (e.g. check a reference, a trial shift, ask about X in round 3).
The interviewer's own notes and scores are given too: report them as they are, do not overrule them.
""" + GUARDRAILS


def _rule_summary(interview, lines, questions, lang):
    cand_lines = [r for r in lines if r.get('who') != 'interviewer']
    cand_words = sum(len(r.get('text', '').split()) for r in cand_lines)
    all_words = sum(len(r.get('text', '').split()) for r in lines) or 1
    asked = [q for q in questions if q.get('asked')]
    minutes = round((interview.duration_seconds or 0) / 60)
    if lang == 'ar':
        summary = (f'مقابلة مدتها {minutes} دقيقة. اتسأل {len(asked)} من {len(questions)} سؤال. '
                   f'المرشح اتكلم حوالي {round(100 * cand_words / all_words)}% من الوقت.')
    else:
        summary = (f'A {minutes}-minute interview. {len(asked)} of {len(questions)} planned questions were asked. '
                   f'The candidate spoke about {round(100 * cand_words / all_words)}% of the words.')
    if not lines:
        summary += (' مفيش نص للمكالمة (فعّل تحويل الكلام لنص على السيرفر).' if lang == 'ar' else
                    ' No transcript was captured (turn on speech to text on the server).')
    answers = [{'question': q.get('text', ''), 'answer': q.get('note', '')} for q in asked if q.get('note')]
    criteria = []
    for key in CRITERIA:
        rated = [q.get('rating') for q in asked if q.get('area') == key and q.get('rating')]
        criteria.append({'key': key, 'score': round(sum(rated) / len(rated)) if rated else 0,
                         'evidence': ''})
    return {'summary': summary, 'highlights': [], 'concerns': [], 'criteria': criteria, 'answers': answers,
            'next_steps': []}


def summarize(interview, lines, questions, notes='', lang='en'):
    asked = '\n'.join(
        f'- {q.get("text", "")}' + (f' | interviewer note: {q["note"]}' if q.get('note') else '')
        + (f' | interviewer rating: {q["rating"]}/5' if q.get('rating') else '')
        for q in questions if q.get('asked') or q.get('note'))
    content = (context_text(interview) + '\n\nQUESTIONS ASKED:\n' + (asked or '(not marked)')
               + '\n\nINTERVIEWER NOTES:\n' + (notes or '(none)')
               + '\n\nTRANSCRIPT:\n' + (transcript_text(lines, limit=60000) or '(no transcript)'))
    data = None
    if lines or notes or asked:
        data = _claude(interview.env, SUMMARY_PROMPT.format(lang_name=_lang_name(lang)), content, SUMMARY_SCHEMA,
                       max_tokens=4000, effort='medium')
    if data:
        data['source'] = 'ai'
        return data
    out = _rule_summary(interview, lines, questions, lang)
    out['source'] = 'rules'
    return out
