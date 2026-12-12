"""Offer step: the new 'Offer sent' stage sits between round 2 and hired, so move 'Hired' after it."""


def migrate(cr, version):
    cr.execute("""
        UPDATE hr_recruitment_stage SET sequence = 107
         WHERE id = (SELECT res_id FROM ir_model_data WHERE module = 'jabjob' AND name = 'stage_hired')
    """)
    # "It's a match" screens are only for shortlists made after this update
    cr.execute("UPDATE hr_applicant SET jabjob_match_seen = TRUE WHERE swipe = 'right'")
