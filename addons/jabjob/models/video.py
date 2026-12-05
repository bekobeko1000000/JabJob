import logging
import uuid

from odoo import api, fields, models
from odoo.exceptions import UserError

from .catalog import LANGUAGE_LEVELS
from ..services import ai, storage

_logger = logging.getLogger(__name__)

VESUME_MIN_SECONDS = 30
VESUME_MAX_SECONDS = 60
REPLY_MAX_SECONDS = 90


class JabjobVideo(models.Model):
    """A Vesume (video resume) or a video reply to an employer question.

    The video itself lives in object storage (or, for local development, in an
    Odoo attachment). Odoo keeps the key, the transcript and the
    communication hints.
    """
    _name = 'jabjob.video'
    _description = 'JabJob video'
    _order = 'create_date desc'

    name = fields.Char(compute='_compute_name', store=True)
    kind = fields.Selection([('vesume', 'Vesume'), ('reply', 'Video reply')], required=True, index=True)
    state = fields.Selection([
        ('draft', 'Waiting for upload'),
        ('uploaded', 'Ready to review'),
        ('published', 'Published'),
        ('deleted', 'Deleted'),
    ], default='draft', required=True, index=True)
    candidate_id = fields.Many2one('jabjob.candidate', required=True, ondelete='cascade', index=True)
    role_id = fields.Many2one('jabjob.role', help='Role this Vesume was recorded for.')
    applicant_id = fields.Many2one('hr.applicant', ondelete='cascade', index=True,
                                   help='Application this reply answers.')
    question_id = fields.Many2one('jabjob.job.question', ondelete='set null')
    question_text = fields.Text(help='Question as it was shown when recording.')

    # Recording
    script = fields.Text(help='Teleprompter script written or pasted by the candidate (Vesume only).')
    language_code = fields.Char(default='en', help='Main spoken language, ISO 639-1.')
    duration = fields.Float('Duration (s)')
    mime_type = fields.Char(default='video/webm')
    size_bytes = fields.Integer()
    take_count = fields.Integer(default=1, help='How many takes the candidate recorded before sending.')

    # Storage
    storage_backend = fields.Selection([('s3', 'Object storage'), ('local', 'Odoo attachment')],
                                       required=True, default=lambda s: storage.backend(s.env))
    storage_key = fields.Char(index=True, copy=False)
    attachment_id = fields.Many2one('ir.attachment', copy=False)

    # AI: communication only. Hints, never decisions.
    transcript = fields.Text()
    transcript_source = fields.Selection([
        ('stt', 'Speech to text'),
        ('script', 'Teleprompter script'),
        ('none', 'Not available'),
    ], default='none')
    captions_vtt = fields.Text('Captions (WebVTT)')
    words_per_minute = fields.Integer()
    filler_count = fields.Integer('Filler words')
    language_level = fields.Selection(LANGUAGE_LEVELS, string='Spoken level (hint)')
    communication_score = fields.Integer('Communication hint (0-100)')
    communication_reason = fields.Char('Why')
    quality_flags = fields.Char(help='Comma-separated: too_short, too_long, no_speech')
    suggested_skill_ids = fields.Many2many('jabjob.skill', 'jabjob_video_suggested_skill_rel',
                                           string='Suggested skills')
    feedback_private = fields.Text('Private feedback to the candidate')

    published_date = fields.Datetime()
    sent_date = fields.Datetime()

    @api.depends('kind', 'candidate_id.name', 'role_id.name', 'question_text')
    def _compute_name(self):
        for v in self:
            if v.kind == 'vesume':
                v.name = f"Vesume - {v.candidate_id.name or ''} - {v.role_id.name or ''}"
            else:
                v.name = f"Reply - {v.candidate_id.name or ''} - {(v.question_text or '')[:40]}"

    # ------------------------------------------------------------------
    # Upload lifecycle
    # ------------------------------------------------------------------
    def _ensure_storage_key(self):
        for v in self:
            if not v.storage_key:
                ext = 'mp4' if (v.mime_type or '').endswith('mp4') else 'webm'
                v.storage_key = f"{v.kind}/{v.candidate_id.id}/{uuid.uuid4().hex}.{ext}"

    def upload_instructions(self):
        """Where the browser should send the video bytes."""
        self.ensure_one()
        self._ensure_storage_key()
        if self.storage_backend == 's3':
            url = storage.presign(self.env, 'PUT', self.storage_key, content_type=self.mime_type)
            return {'method': 'PUT', 'url': url, 'headers': {'Content-Type': self.mime_type}}
        return {'method': 'POST', 'url': f'/api/jabjob/videos/{self.id}/upload', 'headers': {}}

    def store_local(self, data, mimetype):
        """Local backend: keep the bytes in an attachment (development only)."""
        self.ensure_one()
        if self.attachment_id:
            self.attachment_id.sudo().unlink()
        att = self.env['ir.attachment'].sudo().create({
            'name': self.storage_key or f'video-{self.id}',
            'raw': data,
            'mimetype': mimetype or self.mime_type,
            'res_model': self._name,
            'res_id': self.id,
        })
        self.write({'attachment_id': att.id, 'size_bytes': len(data)})

    def play_url(self):
        self.ensure_one()
        if self.storage_backend == 's3' and self.storage_key:
            return storage.presign(self.env, 'GET', self.storage_key, public=True)
        return f'/api/jabjob/videos/{self.id}/stream'

    def mark_uploaded(self, duration=None, take_count=None):
        """Called when the upload finished. Runs the communication check."""
        for v in self:
            if v.state == 'deleted':
                raise UserError('This video was deleted.')
            vals = {'state': 'uploaded'}
            if duration is not None:
                vals['duration'] = float(duration)
            if take_count:
                vals['take_count'] = int(take_count)
            v.write(vals)
            v.action_analyze()

    def action_analyze(self):
        for v in self:
            try:
                v.write(ai.analyze_video(v))
            except Exception:  # never block a candidate because a hint failed
                _logger.exception('Communication check failed for video %s', v.id)

    def action_publish(self):
        for v in self:
            if v.kind != 'vesume':
                raise UserError('Only a Vesume is published. Video replies are sent with the application.')
            if v.state not in ('uploaded', 'published'):
                raise UserError('Upload the video before publishing it.')
            v.write({'state': 'published', 'published_date': fields.Datetime.now()})

    def action_delete(self):
        """Candidate's right to delete any video at any time."""
        for v in self:
            if v.storage_backend == 's3' and v.storage_key:
                try:
                    storage.delete(self.env, v.storage_key)
                except Exception:
                    _logger.exception('Could not delete %s from storage', v.storage_key)
            if v.attachment_id:
                v.attachment_id.sudo().unlink()
            v.write({'state': 'deleted', 'transcript': False, 'captions_vtt': False,
                     'script': False, 'storage_key': False})

    # ------------------------------------------------------------------
    def to_api(self, for_candidate=False):
        self.ensure_one()
        data = {
            'id': self.id,
            'kind': self.kind,
            'state': self.state,
            'role': self.role_id and {'id': self.role_id.id, 'name': self.role_id.name} or None,
            'question': self.question_text,
            'question_id': self.question_id.id or None,
            'duration': self.duration,
            'play_url': self.play_url() if self.state in ('uploaded', 'published') else None,
            'captions_vtt': self.captions_vtt,
            'transcript': self.transcript,
            'hints': {
                'score': self.communication_score,
                'reason': self.communication_reason,
                'language_level': self.language_level,
                'words_per_minute': self.words_per_minute,
                'filler_count': self.filler_count,
                'quality_flags': [f for f in (self.quality_flags or '').split(',') if f],
            },
            'created': fields.Datetime.to_string(self.create_date),
        }
        if for_candidate:
            data['script'] = self.script
            data['feedback'] = self.feedback_private
            data['take_count'] = self.take_count
            data['suggested_skills'] = [{'id': s.id, 'name': s.name} for s in self.suggested_skill_ids]
        return data
