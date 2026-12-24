{
    'name': 'JabJob - No CV hiring',
    'version': '19.0.1.29.0',
    'category': 'Human Resources/Recruitment',
    'summary': 'Video resumes (Vesumes), swipe shortlisting, video replies and round 2 interviews on top of Odoo Recruitment',
    'description': """
JabJob replaces the CV with a short skill video.

* Candidates record a Vesume (video resume with a teleprompter) and answer
  employer questions in video reply mode.
* Employers describe a job in a conversation, filter on basic criteria and
  swipe: right to shortlist, left to reject.
* Shortlisted candidates answer follow-up video questions, the best are
  invited to a round 2 interview, and the hire is recorded in Odoo.

Every step is stored in Odoo Recruitment (hr.job / hr.applicant). The web
front ends talk to Odoo only through the JSON API in controllers/.
""",
    'author': 'JabJob',
    'license': 'LGPL-3',
    'depends': ['hr_recruitment', 'portal', 'calendar'],
    'data': [
        'security/jabjob_security.xml',
        'security/ir.model.access.csv',
        'data/jabjob_stages.xml',
        'data/jabjob_catalog.xml',
        'data/jabjob_categories.xml',
        'data/jabjob_config.xml',
        'data/jabjob_session.xml',
        'data/jabjob_cron.xml',
        'data/jabjob_plans.xml',
        'data/jabjob_arabic.xml',
        'views/jabjob_billing_views.xml',
        'views/jabjob_catalog_views.xml',
        'views/jabjob_candidate_views.xml',
        'views/jabjob_video_views.xml',
        'views/hr_job_views.xml',
        'views/hr_applicant_views.xml',
        'views/jabjob_misc_views.xml',
        'views/jabjob_report_views.xml',
        'views/jabjob_analytics_views.xml',
        'views/jabjob_privacy_views.xml',
        'views/jabjob_menus.xml',
        'views/jabjob_growth_views.xml',
        'views/jabjob_interview_views.xml',
    ],
    'application': True,
    'installable': True,
}
