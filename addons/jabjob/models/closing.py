"""Wuzzuf-gap tools for employers and candidates (Dec 2026):

* jabjob.question.set: saved video-question sets, reused on any job in one tap.
* jabjob.vesume.view: which employers looked at a candidate, for "Who viewed my Vesume".
* jabjob.odoo.connector: pushes hires as employees into the employer's own Odoo (JSON-RPC).
"""
import json
import logging
import urllib.request
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from ..services import texts

_logger = logging.getLogger(__name__)


class JabjobQuestionSet(models.Model):
    _name = 'jabjob.question.set'
    _description = 'Saved video-question set'
    _order = 'name, id'

    name = fields.Char(required=True)
    employer_id = fields.Many2one('res.partner', required=True, ondelete='cascade', index=True,
                                  string='Employer (company)')
    role_id = fields.Many2one('jabjob.role', string='Role', ondelete='set null')
    line_ids = fields.One2many('jabjob.question.set.line', 'set_id', string='Questions')
    use_count = fields.Integer(readonly=True)

    MAX_QUESTIONS = 5

    @api.model
    def save_for(self, org, name, questions, role=None):
        items = [q for q in (questions or []) if (q.get('text') or '').strip()][:self.MAX_QUESTIONS]
        if not items:
            raise UserError('A question set needs at least one question.')
        qset = self.sudo().create({
            'name': (name or 'Questions').strip()[:80], 'employer_id': org.id,
            'role_id': role.id if role else False,
            'line_ids': [(0, 0, {'sequence': i, 'text': q['text'].strip()[:500],
                                 'max_seconds': max(15, min(int(q.get('max_seconds') or 90), 180))})
                         for i, q in enumerate(items)],
        })
        return qset

    def apply_to(self, job):
        """Replace the job's questions with this set."""
        self.ensure_one()
        job.question_ids.sudo().unlink()
        for line in self.line_ids:
            self.env['jabjob.job.question'].sudo().create(
                {'job_id': job.id, 'sequence': line.sequence, 'text': line.text, 'max_seconds': line.max_seconds})
        self.sudo().use_count += 1

    def to_api(self):
        return [{'id': s.id, 'name': s.name, 'role_id': s.role_id.id or None, 'role': s.role_id.name or None,
                 'uses': s.use_count,
                 'questions': [{'text': l.text, 'max_seconds': l.max_seconds} for l in s.line_ids]} for s in self]


class JabjobQuestionSetLine(models.Model):
    _name = 'jabjob.question.set.line'
    _description = 'Saved video question'
    _order = 'sequence, id'

    set_id = fields.Many2one('jabjob.question.set', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    text = fields.Text(required=True)
    max_seconds = fields.Integer(default=90)


class JabjobVesumeView(models.Model):
    """One row per employer company and candidate per day: enough for "who viewed me"
    without logging every swipe."""
    _name = 'jabjob.vesume.view'
    _description = 'Vesume viewed by an employer'
    _order = 'date desc, id desc'

    candidate_id = fields.Many2one('jabjob.candidate', required=True, ondelete='cascade', index=True)
    employer_id = fields.Many2one('res.partner', required=True, ondelete='cascade', index=True)
    job_id = fields.Many2one('hr.job', ondelete='set null')
    date = fields.Date(required=True, default=fields.Date.context_today, index=True)
    source = fields.Selection([('deck', 'Applicant deck'), ('talent', 'Talent search'),
                               ('applicant', 'Applicant page')], default='deck')

    @api.model
    def log(self, org, candidates, job=None, source='deck'):
        if not org or not candidates:
            return
        today = fields.Date.context_today(self)
        seen = self.sudo().search([('employer_id', '=', org.id), ('candidate_id', 'in', candidates.ids),
                                   ('date', '=', today)]).candidate_id
        for cand in candidates - seen:
            self.sudo().create({'candidate_id': cand.id, 'employer_id': org.id, 'job_id': job.id if job else False,
                                'date': today, 'source': source})

    @api.model
    def for_candidate(self, cand, days=90):
        """Employers who looked at this candidate lately, newest first, one row per company."""
        rows = self.sudo().search([('candidate_id', '=', cand.id),
                                   ('date', '>=', fields.Date.context_today(self) - timedelta(days=days))])
        out, index = [], {}
        for row in rows:
            org = row.employer_id
            if org.id in index:
                index[org.id]['count'] += 1
                continue
            item = {
                'employer_id': org.id, 'name': org.name, 'verified': bool(org.jabjob_verified),
                'photo_url': f'/api/jabjob/public/photo/{org.id}' if org.image_128 else None,
                'slug': org.jabjob_slug or None, 'last': fields.Date.to_string(row.date), 'count': 1,
                'job': row.job_id.name if row.job_id and not row.job_id.confidential else None,
                'job_token': row.job_id.share_token if row.job_id and row.job_id.jabjob_state == 'published'
                and not row.job_id.confidential else None,
            }
            if row.job_id.confidential:
                item.update(name=None, photo_url=None, slug=None)
            index[org.id] = item
            out.append(item)
        return out


class JabjobOdooConnector(models.AbstractModel):
    """Adds hired candidates as employees in the employer's own Odoo (any edition, version 14+),
    over Odoo's external JSON-RPC API with an API key. Needs nothing installed on their side
    except the Employees app."""
    _name = 'jabjob.odoo.connector'
    _description = 'Connector to the employer\'s Odoo'

    TIMEOUT = 20

    @api.model
    def _rpc(self, url, service, method, *args):
        payload = json.dumps({'jsonrpc': '2.0', 'method': 'call', 'id': 1,
                              'params': {'service': service, 'method': method, 'args': list(args)}}).encode()
        req = urllib.request.Request(url.rstrip('/') + '/jsonrpc', data=payload,
                                     headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=self.TIMEOUT) as resp:  # noqa: S310 (https URL set by the owner)
            out = json.loads(resp.read().decode())
        if out.get('error'):
            err = out['error'].get('data', {}).get('message') or out['error'].get('message') or 'Odoo error'
            raise UserError(err)
        return out.get('result')

    @api.model
    def _conn(self, org):
        org = org.sudo()
        url, db, login, key = org.jabjob_odoo_url, org.jabjob_odoo_db, org.jabjob_odoo_login, org.jabjob_odoo_key
        if not (url and db and login and key):
            raise UserError('Fill in the Odoo address, database, user and API key first.')
        if not url.startswith('https://') and not url.startswith('http://localhost'):
            raise UserError('The Odoo address must start with https://')
        uid = self._rpc(url, 'common', 'login', db, login, key)
        if not uid:
            raise UserError('Odoo did not accept this user and API key.')
        return url, db, uid, key

    @api.model
    def _call(self, conn, model, method, *args, **kw):
        url, db, uid, key = conn
        return self._rpc(url, 'object', 'execute_kw', db, uid, key, model, method, list(args), kw)

    @api.model
    def test(self, org):
        try:
            conn = self._conn(org)
            version = self._rpc(conn[0], 'common', 'version') or {}
            self._call(conn, 'hr.employee', 'search_count', [])
            status = f"Connected to Odoo {version.get('server_version', '')}".strip()
            ok = True
        except Exception as exc:  # report any failure in plain words, never crash the screen
            status, ok = self._plain(exc), False
        org.sudo().jabjob_odoo_status = status
        return ok, status

    @api.model
    def _plain(self, exc):
        msg = str(getattr(exc, 'args', [exc])[0] if getattr(exc, 'args', None) else exc)
        if 'urlopen' in msg or 'Name or service' in msg or 'timed out' in msg or 'Connection refused' in msg:
            return 'Could not reach that Odoo address.'
        return msg[:200]

    @api.model
    def push_hire(self, app):
        """Create (or find) the employee for this hire. Errors are stored on the application and the
        team is told; the hire itself always stands."""
        org = app.job_id.employer_id
        name = app.partner_name or app.partner_id.name
        try:
            conn = self._conn(org)
            phone = app.partner_id.phone or ''
            found = self._call(conn, 'hr.employee', 'search', [['mobile_phone', '=', phone]], limit=1) \
                if phone else []
            vals = {'name': name, 'mobile_phone': phone or False, 'job_title': app.job_id.name}
            if app.partner_id.email:
                vals['private_email'] = app.partner_id.email
            if found:
                emp_id = found[0]
            else:
                emp_id = self._call(conn, 'hr.employee', 'create', [vals])
                emp_id = emp_id[0] if isinstance(emp_id, list) else emp_id
            app.sudo().write({'odoo_employee_ref': str(emp_id), 'odoo_push_error': False})
            kind, values = 'odoo_pushed', {'name': name}
        except Exception as exc:
            error = self._plain(exc)
            _logger.warning('JabJob Odoo push for applicant %s failed: %s', app.id, error)
            app.sudo().write({'odoo_push_error': error})
            kind, values = 'odoo_failed', {'name': name, 'error': error}
        self.env['jabjob.inbox'].post_employer(
            org, kind, link=f'/employer/jobs/{app.job_id.id}/shortlist', applicant=app, values=values)
        return kind == 'odoo_pushed'
