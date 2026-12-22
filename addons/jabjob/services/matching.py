"""Basic search and ranking. Tags on the candidate are compared with the
job's filters, so matching is a plain, explainable query. The
communication hint adds a little weight but never removes anyone."""
import math

from ..models.catalog import EXPERIENCE_RANK, LEVEL_RANK


def _distance_km(a, b):
    if not (a and b and a.latitude and b.latitude):
        return None
    r = 6371.0
    p1, p2 = math.radians(a.latitude), math.radians(b.latitude)
    dp = p2 - p1
    dl = math.radians(b.longitude - a.longitude)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def normalise_filters(job, raw):
    """Employer filters from the deck screen. Missing keys default to the job.
    Casting filters are dropped unless the job is an approved casting job."""
    f = {
        'role_id': raw.get('role_id', job.jabjob_role_id.id or None),
        'languages': raw.get('languages', [{'code': l.language_id.code, 'min_level': l.min_level}
                                           for l in job.language_req_ids]),
        'area_id': raw.get('area_id', job.area_id.id or None),
        'radius_km': raw.get('radius_km', job.radius_km or 15),
        'availability': raw.get('availability', job.availability or None),
        'max_pay': raw.get('max_pay', job.pay_max or None),
        'strict_role': raw.get('strict_role', False),
    }
    if job.casting_filters_active():
        f['gender'] = raw.get('gender', job.casting_gender or None)
        f['age'] = raw.get('age', job.casting_age_min and [job.casting_age_min, job.casting_age_max] or None)
    return f


def chosen_filters(job, filters):
    """Only the filters the employer changed by hand (they differ from the job's own), plus the casting ones.
    Used for people who applied: the job's wishes rank them but never hide them."""
    own = normalise_filters(job, {})
    out = {k: v for k, v in filters.items() if v != own.get(k) or k in ('gender', 'age')}
    if 'area_id' in out or 'radius_km' in out:
        out.update(area_id=filters.get('area_id'), radius_km=filters.get('radius_km'))
    return out


def passes_filters(cand, job, f):
    if f.get('strict_role') and f.get('role_id') and f['role_id'] not in cand.role_ids.ids:
        return False
    for req in f.get('languages') or []:
        line = cand.language_line_ids.filtered(lambda l: l.language_id.code == req['code'])
        if not line or LEVEL_RANK.get(line.level, 0) < LEVEL_RANK.get(req['min_level'], 0):
            return False
    if f.get('area_id') and cand.area_id and cand.area_id.id != f['area_id']:
        job_area = job.env['jabjob.area'].browse(f['area_id'])
        dist = _distance_km(job_area, cand.area_id)
        if dist is None:
            if job_area.city != cand.area_id.city:
                return False
        elif dist > (f.get('radius_km') or 15):
            return False
    if f.get('availability') and cand.availability and cand.availability != f['availability']:
        return False
    if f.get('max_pay') and cand.pay_min and cand.pay_min > f['max_pay'] * 1.15:
        return False
    if 'gender' in f and f['gender'] and cand.gender != f['gender']:
        return False
    if f.get('age'):
        lo, hi = f['age']
        if cand.playing_age_max and lo and cand.playing_age_max < lo:
            return False
        if cand.playing_age_min and hi and cand.playing_age_min > hi:
            return False
    return True


def score(cand, job):
    """0-100 match score with plain reasons."""
    points, total, reasons = 0.0, 0.0, []

    total += 30
    if job.jabjob_role_id and job.jabjob_role_id in cand.role_ids:
        points += 30
        reasons.append(f'Role: {job.jabjob_role_id.name}')

    if job.jabjob_skill_ids:
        total += 20
        shared = job.jabjob_skill_ids & cand.skill_ids
        points += 20 * len(shared) / len(job.jabjob_skill_ids)
        if shared:
            reasons.append('Skills: ' + ', '.join(shared.mapped('name')))

    if job.language_req_ids:
        total += 20
        ok = 0
        for req in job.language_req_ids:
            line = cand.language_line_ids.filtered(lambda l: l.language_id == req.language_id)
            if line and LEVEL_RANK.get(line.level, 0) >= LEVEL_RANK.get(req.min_level, 0):
                ok += 1
                reasons.append(f'{req.language_id.name} {line.level}')
        points += 20 * ok / len(job.language_req_ids)

    if job.area_id:
        total += 10
        if cand.area_id == job.area_id:
            points += 10
            reasons.append(f'Lives in {job.area_id.name}')
        elif cand.area_id and cand.area_id.city == job.area_id.city:
            points += 6

    if job.availability:
        total += 5
        if cand.availability == job.availability:
            points += 5

    if job.min_experience:
        total += 5
        if EXPERIENCE_RANK.get(cand.experience or 'none', 0) >= EXPERIENCE_RANK.get(job.min_experience, 0):
            points += 5

    if job.pay_max:
        total += 5
        if not cand.pay_min or cand.pay_min <= job.pay_max:
            points += 5

    vesume = cand.vesume_for_role(job.jabjob_role_id)
    total += 5
    if vesume and vesume.communication_score:
        points += 5 * vesume.communication_score / 100.0

    return int(round(100 * points / total)) if total else 0, reasons
