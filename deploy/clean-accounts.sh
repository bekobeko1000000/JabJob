#!/bin/bash
# Start clean: remove all JabJob accounts with their companies, jobs, applications and videos.
# The two store review accounts always stay. It shows the list first, asks before it removes
# anything, and saves a copy of the database in /var/backups/jabjob. Deleted videos cannot come back.
#   sudo deploy/clean-accounts.sh
O=${JJ_ODOO:-jabjob-prod-odoo-1}; D=${JJ_DB:-jabjob-prod-db-1}; B=${JJ_BACKUP:-/var/backups/jabjob}
cat > /tmp/jj-clean.py <<'E'
import os
from odoo.addons.jabjob.services import storage
env = env(context=dict(env.context, active_test=False, mail_notrack=True, tracking_disable=True))
keep = {"+201000000808", "+201000000909"}
digits = [k for k in os.environ.get("KEEP", "").split() if k.isdigit() and len(k) >= 4]
U, P, J, A = env["res.users"], env["res.partner"], env["hr.job"], env["hr.applicant"]
everyone = U.search(["|", ("login", "=like", "+%"), ("login", "=like", "deleted-%")], order="id").filtered(lambda u: not u._is_internal())
kept = everyone.filtered(lambda u: u.login in keep or any(u.login.endswith(d) for d in digits))
users = everyone - kept
people = users.partner_id
orgs = P.search([("is_company", "=", True), ("jabjob_role", "=", "employer")]) - kept.partner_id.commercial_partner_id
cands = env["jabjob.candidate"].search([("partner_id", "in", people.ids)])
jobs = J.search([("is_jabjob", "=", True), "|", ("employer_id", "in", (orgs | people).ids), ("employer_id", "=", False)])
apps = A.search(["|", ("job_id", "in", jobs.ids), ("jabjob_candidate_id", "in", cands.ids)])
videos = env["jabjob.video"].search(["|", "|", ("candidate_id", "in", cands.ids), ("job_id", "in", jobs.ids), ("applicant_id", "in", apps.ids)])
invites = env["jabjob.cv.invite"].search([("job_id", "in", jobs.ids)])
def line(u):
    p = u.partner_id
    c = env["jabjob.candidate"].search([("partner_id", "=", p.id)])
    own = J.search([("employer_id", "=", p.parent_id.id)]) if p.parent_id else J
    what = f"{len(own)} jobs at {p.parent_id.name}" if p.jabjob_role == "employer" else f"{len(c.applicant_ids)} applications"
    seen = str(u.login_date or "never")[:10]
    return f"  {u.login:<16} {(p.name or '')[:24]:<24} {p.jabjob_role or 'deleted':<9} joined {str(u.create_date)[:10]}  last seen {seen}  {len(c.video_ids)} videos, {what}"
def show(u):
    print(line(u))
    if u.partner_id.jabjob_role == "employer" and u.partner_id.parent_id:
        for j in J.search([("employer_id", "=", u.partner_id.parent_id.id)], order="id"):
            print(f"      job {j.id}: {j.name} ({j.jabjob_state})")
if os.environ["MODE"] == "show":
    print("\nSTAYS:")
    for u in kept: show(u)
    print("\nWILL BE REMOVED:")
    for u in users: show(u)
    print(f"\nTogether: {len(users)} accounts, {len(orgs)} companies, {len(jobs)} jobs, {len(apps)} applications, {len(videos)} videos, {len(invites)} CV invitations")
    for i in invites: print("  invited by email:", i.name or "", i.email or "", "for", i.job_id.name)
else:
    s3 = videos.filtered(lambda v: v.storage_backend == "s3")
    files = [k for v in s3 for k in (v.storage_key, v.thumb_key, v.original_key) if k]
    (videos.attachment_id | videos.thumb_attachment_id).unlink()
    phones = [u.login for u in users]
    env["jabjob.notification"].search(["|", ("partner_id", "in", people.ids), ("phone", "in", phones)]).unlink()
    env["jabjob.otp"].search([("phone", "in", phones)]).unlink()
    env["jabjob.team.invite"].search(["|", ("phone", "in", phones), ("org_id", "in", orgs.ids)]).unlink()
    env["jabjob.swipe"].search(["|", "|", ("user_id", "in", users.ids), ("job_id", "in", jobs.ids), ("candidate_id", "in", cands.ids)]).unlink()
    env["jabjob.message"].search(["|", ("job_id", "in", jobs.ids), ("applicant_id", "in", apps.ids)]).unlink()
    env["jabjob.interview"].search(["|", ("applicant_id", "in", apps.ids), ("job_id", "in", jobs.ids)]).unlink()
    invites.unlink()
    videos.unlink()
    apps.unlink()
    cands.unlink()
    jobs.unlink()
    n = len(users)
    users.unlink()
    (people | orgs).exists().unlink()
    env.flush_all()
    left = U.search_count([("login", "in", phones)])
    ok = set(kept.exists().ids) == set(kept.ids) and not left
    if not ok:
        env.cr.rollback()
        print("STOPPED: the check failed, nothing was removed")
    else:
        env.cr.commit()
        failed = 0
        for k in files:
            try: storage.delete(env, k)
            except Exception: failed += 1
        print(f"DONE. {n} accounts removed. {len(files) - failed} video files deleted, {failed} not deleted. Accounts left: {U.search_count([('login', '=like', '+%')])}")
E
run() { docker exec -i -e MODE="$1" -e KEEP="$2" "$O" odoo shell -d jabjob --no-http --log-level=error < /tmp/jj-clean.py 2>&1 | grep -v "tools.config"; }
run show "" | tee /tmp/jj-clean.txt
grep -q "^Together:" /tmp/jj-clean.txt || { echo "The list could not be read, so nothing was removed."; exit 1; }
while read -r -t 1 _; do :; done
echo; read -r -p "To KEEP someone, type the last 4 digits of their number (several with spaces). Otherwise press Enter: " KEEP
[ -n "$KEEP" ] && run show "$KEEP"
echo; read -r -p "Type DELETE to remove everyone in the list above: " YES
[ "$YES" = "DELETE" ] || { echo "Nothing was removed."; exit; }
mkdir -p "$B" && docker exec "$D" pg_dump -U odoo -Fc jabjob > "$B/before-clean.dump" && [ -s "$B/before-clean.dump" ] || { echo "The backup failed, so nothing was removed."; exit 1; }
run delete "$KEEP"
