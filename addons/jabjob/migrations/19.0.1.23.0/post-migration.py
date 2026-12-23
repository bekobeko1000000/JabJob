"""One phone number, one side. People who had used both sides keep the employer one, because it owns the
company and its jobs. Their candidate profile and videos are kept, not deleted."""


def migrate(cr, version):
    cr.execute("""
        UPDATE res_partner p SET jabjob_role = 'employer'
          FROM res_partner c
         WHERE c.id = p.parent_id AND c.is_company AND c.jabjob_role = 'employer' AND p.jabjob_role = 'candidate'
    """)
