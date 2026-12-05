from datetime import timedelta

from odoo import fields

from ..services import ai


def make_candidate(env, phone, name, role_xmlid='jabjob.role_receptionist', area='jabjob.area_dubai_marina',
                   english='fluent', publish=True):
    user = env['res.users'].jabjob_signup(phone, 'candidate', name)
    cand = env['jabjob.candidate'].search([('user_id', '=', user.id)])
    role = env.ref(role_xmlid)
    cand.write({
        'role_ids': [(6, 0, role.ids)],
        'skill_ids': [(6, 0, role.skill_ids[:2].ids)],
        'area_id': env.ref(area).id,
        'availability': 'full_time',
        'experience': '1to3',
        'pay_min': 8000, 'pay_max': 10000,
        'consent_date': fields.Datetime.now(),
    })
    env['jabjob.candidate.language'].create({'candidate_id': cand.id, 'language_id': env.ref('jabjob.lang_en').id,
                                             'level': english})
    env['jabjob.candidate.language'].create({'candidate_id': cand.id, 'language_id': env.ref('jabjob.lang_ar').id,
                                             'level': 'native'})
    if publish:
        video = env['jabjob.video'].create({
            'candidate_id': cand.id, 'kind': 'vesume', 'role_id': role.id, 'storage_backend': 'local',
            'script': 'Hello, my name is %s. I have worked at the front desk of a hotel for three years, '
                      'handling check-in and reservations in Opera, and I love welcoming guests.' % name,
        })
        video.store_local(b'fake-webm-bytes', 'video/webm')
        video.mark_uploaded(duration=40)
        video.action_publish()
    return user, cand


def make_employer(env, phone, name='Hotel Manager', company='Marina Hotel'):
    user = env['res.users'].jabjob_signup(phone, 'employer', name, company_name=company)
    return user, user.partner_id.commercial_partner_id


def chat_job(env, employer_user, org, messages):
    job = env['hr.job'].create({'name': 'New job', 'is_jabjob': True, 'employer_id': org.id,
                                'employer_user_id': employer_user.id})
    Msg = env['jabjob.chat.message']
    result = None
    for text in messages:
        Msg.create({'job_id': job.id, 'author': 'employer', 'body': text})
        result = ai.RuleBasedJobChat(env).run(job, Msg.history(job))
        ai.apply_job_card(env, job, result['job'])
        Msg.create({'job_id': job.id, 'author': 'assistant', 'body': result['reply']})
    return job, result


def future(hours=48):
    return fields.Datetime.now() + timedelta(hours=hours)
