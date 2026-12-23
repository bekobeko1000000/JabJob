"""The side a person uses now belongs to their session, not to the account. For people registered on both
sides, the account itself is the employer one (it owns the company and its jobs); they reach the
candidate side by signing in there with a code. Nothing is deleted."""


def migrate(cr, version):
    cr.execute("""
        UPDATE res_partner p SET jabjob_role = 'employer'
          FROM res_partner c
         WHERE c.id = p.parent_id AND c.is_company AND c.jabjob_role = 'employer' AND p.jabjob_role = 'candidate'
    """)
