"""Offer step: the new 'Offer sent' stage sits between round 2 and hired, so move 'Hired' after it."""


def migrate(cr, version):
    cr.execute("""
        UPDATE hr_recruitment_stage SET sequence = 107
         WHERE id = (SELECT res_id FROM ir_model_data WHERE module = 'jabjob' AND name = 'stage_hired')
    """)
    # "It's a match" screens are only for shortlists made after this update
    cr.execute("UPDATE hr_applicant SET jabjob_match_seen = TRUE WHERE swipe = 'right'")
    # New employer prices (Adel, 12 Dec 2026): about 50% below Wuzzuf; Basic gets 30 unlocks like Wuzzuf Silver
    prices = {
        'plan_starter': (2000, 5700, 21600, None),
        'plan_basic': (5200, 14800, 56200, 30),
        'plan_growth': (7000, 20000, 75600, None),
        'plan_business': (10000, 28500, 108000, None),
        'plan_enterprise': (25000, 71200, 270000, None),
    }
    for xmlid, (month, quarter, year, unlocks) in prices.items():
        cr.execute("""
            UPDATE jabjob_plan SET price_month = %s, price_quarter = %s, price_year = %s,
                   unlocks_per_month = COALESCE(%s, unlocks_per_month)
             WHERE id = (SELECT res_id FROM ir_model_data WHERE module = 'jabjob' AND name = %s)
        """, (month, quarter, year, unlocks, xmlid))
