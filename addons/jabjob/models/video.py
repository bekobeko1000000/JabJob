import base64
import logging
import os
import shutil
import uuid

import psycopg2

from odoo import api, fields, models, modules
from odoo.exceptions import UserError

from .catalog import LANGUAGE_LEVELS
from ..services import ai, media, storage

_logger = logging.getLogger(__name__)

VESUME_MIN_SECONDS = 30
VESUME_MAX_SECONDS = 60
REPLY_MAX_SECONDS = 90
# What cameras and phones record. Anything else (a web page, say) would open on the app's own address.
VIDEO_TYPES = ('video/webm', 'video/mp4', 'video/quicktime', 'video/3gpp', 'video/3gpp2', 'video/x-m4v',
               'video/x-matroska', 'video/ogg', 'video/mpeg')


def video_type(value):
    """The type of a recording without its codecs, or a plain message when it is not a video."""
    mime = str(value or 'video/webm').split(';')[0].strip().lower()
    if mime not in VIDEO_TYPES:
        raise UserError('This is not a video JabJob can play. Record a new one in the app.')
    return mime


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
    kind = fields.Selection([('vesume', 'Vesume'), ('reply', 'Video reply'), ('clip', 'Proof clip'),
                             ('job', 'Job video'), ('interview', 'Interview recording')], required=True, index=True)
    state = fields.Selection([
        ('draft', 'Waiting for upload'),
        ('uploaded', 'Ready to review'),
        ('published', 'Published'),
        ('hidden', 'Hidden by moderation'),
        ('deleted', 'Deleted'),
    ], default='draft', required=True, index=True)
    candidate_id = fields.Many2one('jabjob.candidate', ondelete='cascade', index=True,
                                   help='Owner of a Vesume, reply or clip (empty for a job video).')
    # Proof clips: a short video that backs one claim on the profile
    clip_type = fields.Selection([('language', 'Language'), ('skill', 'Skill'), ('experience', 'Past job'),
                                  ('other', 'Other')])
    clip_language_id = fields.Many2one('jabjob.language', ondelete='set null')
    clip_skill_id = fields.Many2one('jabjob.skill', ondelete='set null')
    clip_label = fields.Char(help='What the clip shows, e.g. "French" or "Latte art".')
    # Job video: the hiring manager presents the job (kind = job)
    job_id = fields.Many2one('hr.job', ondelete='cascade', index=True)
    role_id = fields.Many2one('jabjob.role', help='Role this Vesume was recorded for.')
    applicant_id = fields.Many2one('hr.applicant', ondelete='cascade', index=True,
                                   help='Application this reply answers.')
    question_id = fields.Many2one('jabjob.job.question', ondelete='set null')
    question_text = fields.Text(help='Question as it was shown when recording.')

    # Recording
    script = fields.Text(help='Teleprompter script written or pasted by the candidate (Vesume only).')
    script_ai_tidied = fields.Boolean(help='The candidate used the AI clean-up on this script. Shown to employers.')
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
    # Compression to MP4 + thumbnail (services/media.py), done in the background after upload
    processing_state = fields.Selection([
        ('pending', 'Waiting'), ('done', 'Compressed'), ('failed', 'Failed'), ('skipped', 'Not processed'),
    ], copy=False, index=True)
    original_size_bytes = fields.Integer('Size as recorded')
    thumb_key = fields.Char(copy=False)
    original_key = fields.Char('Original recording (deleted soon)', copy=False)
    processed_date = fields.Datetime(copy=False)
    thumb_attachment_id = fields.Many2one('ir.attachment', copy=False)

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
            elif v.kind == 'clip':
                v.name = f"Clip - {v.candidate_id.name or ''} - {v.clip_label or v.clip_type or ''}"
            elif v.kind == 'job':
                v.name = f"Job video - {v.job_id.name or ''}"
            else:
                v.name = f"Reply - {v.candidate_id.name or ''} - {(v.question_text or '')[:40]}"

    # ------------------------------------------------------------------
    # Upload lifecycle
    # ------------------------------------------------------------------
    def _ensure_storage_key(self):
        for v in self:
            if not v.storage_key:
                ext = 'mp4' if (v.mime_type or '').endswith('mp4') else 'webm'
                owner = v.candidate_id.id if v.candidate_id else f'job{v.job_id.id}'
                v.storage_key = f"{v.kind}/{owner}/{uuid.uuid4().hex}.{ext}"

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
            'mimetype': mimetype if mimetype in VIDEO_TYPES else video_type(self.mime_type),
            'res_model': self._name,
            'res_id': self.id,
        })
        self.write({'attachment_id': att.id, 'size_bytes': len(data)})

    def play_url(self):
        self.ensure_one()
        if self.storage_backend == 's3' and self.storage_key:
            return storage.presign(self.env, 'GET', self.storage_key, public=True)
        return f'/api/jabjob/videos/{self.id}/stream'

    def _jabjob_arrived(self):
        """The file is in storage. When storage itself doesn't answer, the phone's word is taken."""
        try:
            return storage.size_of(self.env, self.storage_key) > 0
        except OSError:
            _logger.warning('Could not check the upload of video %s', self.id)
            return True

    def mark_uploaded(self, duration=None, take_count=None):
        """Called when the upload finished. Runs the communication check."""
        for v in self:
            if v.state == 'deleted':
                raise UserError('This video was deleted.')
            if v.state == 'hidden':
                raise UserError('This video was hidden after a report. Record a new one, or contact support.')
            if v.state == 'draft' and v.storage_backend == 's3' and not v._jabjob_arrived():
                raise UserError('The video did not arrive. Send it again.')
            vals = {'state': 'uploaded'}
            if duration is not None:
                vals['duration'] = float(duration)
            if take_count:
                vals['take_count'] = int(take_count)
            vals['processing_state'] = 'pending'
            v.write(vals)
            v.action_analyze()
        cron = self.env.ref('jabjob.cron_process_videos', raise_if_not_found=False)
        if cron:
            cron.sudo()._trigger()

    # ------------------------------------------------------------------
    # Compression and thumbnail
    # ------------------------------------------------------------------
    @api.model
    def _cron_process_videos(self, limit=5):
        # processing_state is empty on videos recorded before compression existed: do them too
        domain = [('processing_state', 'in', ('pending', False)), ('state', 'in', ('uploaded', 'published'))]
        for video_id in self.sudo().search(domain, limit=limit, order='id').ids:
            self.sudo().browse(video_id)._process_media()
        self._delete_replaced_originals()
        if self.sudo().search_count(domain):
            self.env.ref('jabjob.cron_process_videos')._trigger()

    def _process_media(self):
        """Replace the recording with a compressed MP4 and add a thumbnail.

        No database snapshot is held while ffmpeg runs (it can take a while and the candidate may
        publish the video meanwhile), and the original file is only deleted an hour later, by
        _delete_replaced_originals, so a page that already has its address can still play it.
        """
        self.ensure_one()
        commit = not modules.module.current_test
        if not media.available():
            self.processing_state = 'skipped'
            return
        s3 = self.storage_backend == 's3'
        key = self.storage_key
        if not (key if s3 else self.attachment_id):
            self.processing_state = 'skipped'
            return
        work = media.workdir()
        try:
            src = os.path.join(work, 'in')
            if s3:
                if commit:
                    self.env.cr.commit()  # end the snapshot before the long work
                storage.download_to(self.env, key, src)
            else:
                with open(src, 'wb') as f:
                    f.write(self.attachment_id.sudo().raw)
                if commit:
                    self.env.cr.commit()
            original_size = os.path.getsize(src)
            mp4, jpg, duration = media.transcode(src, work)
            self.invalidate_recordset()
            if self.state == 'deleted' or (s3 and self.storage_key != key):
                return  # deleted or replaced while we worked
            vals = {'processing_state': 'done', 'mime_type': 'video/mp4', 'original_size_bytes': original_size,
                    'size_bytes': os.path.getsize(mp4), 'processed_date': fields.Datetime.now()}
            if duration and not self.duration:
                vals['duration'] = duration
            if s3:
                base = key.rsplit('.', 1)[0]
                new_key = base + ('-c.mp4' if key.endswith('.mp4') else '.mp4')
                storage.upload_from(self.env, new_key, mp4, 'video/mp4')
                storage.upload_from(self.env, base + '.jpg', jpg, 'image/jpeg')
                vals.update(storage_key=new_key, thumb_key=base + '.jpg', original_key=key)
                self.write(vals)
            else:
                with open(mp4, 'rb') as f:
                    self.store_local(f.read(), 'video/mp4')
                with open(jpg, 'rb') as f:
                    thumb = self.env['ir.attachment'].sudo().create({
                        'name': f'video-{self.id}.jpg', 'datas': base64.b64encode(f.read()),
                        'mimetype': 'image/jpeg', 'res_model': self._name, 'res_id': self.id})
                if self.thumb_attachment_id:
                    self.thumb_attachment_id.sudo().unlink()
                vals['thumb_attachment_id'] = thumb.id
                vals.pop('size_bytes')  # set by store_local
                self.write(vals)
            if commit:
                self.env.cr.commit()
        except psycopg2.errors.SerializationFailure:
            # The row changed under us (e.g. published at that moment): try again on the next run.
            _logger.info('Video %s changed while compressing; will retry', self.id)
            if commit:
                self.env.cr.rollback()
        except Exception:  # noqa: BLE001 - keep the original, it still plays
            _logger.exception('Could not compress video %s', self.id)
            if commit:
                self.env.cr.rollback()
            self.invalidate_recordset()
            self.processing_state = 'failed'
            if commit:
                self.env.cr.commit()
        finally:
            shutil.rmtree(work, ignore_errors=True)

    @api.model
    def _delete_replaced_originals(self, older_than_minutes=70):
        """Delete recordings that were replaced by their MP4 over an hour ago (play links last 1 hour)."""
        limit = fields.Datetime.subtract(fields.Datetime.now(), minutes=older_than_minutes)
        for v in self.sudo().search([('original_key', '!=', False), ('processed_date', '<', limit)], limit=200):
            try:
                storage.delete(self.env, v.original_key)
            except Exception:  # noqa: BLE001 - an orphan file is not worth failing for
                _logger.warning('Could not delete original %s', v.original_key)
            v.original_key = False

    def thumb_url(self):
        self.ensure_one()
        if self.storage_backend == 's3' and self.thumb_key:
            return storage.presign(self.env, 'GET', self.thumb_key, public=True)
        if self.thumb_attachment_id:
            return f'/api/jabjob/videos/{self.id}/thumb'
        return None

    def action_analyze(self):
        for v in self.filtered(lambda x: x.kind != 'interview'):  # interviews are transcribed live
            try:
                v.write(ai.analyze_video(v))
            except Exception:  # never block a candidate because a hint failed
                _logger.exception('Communication check failed for video %s', v.id)

    def action_publish(self):
        for v in self:
            if v.kind == 'reply':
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
            for extra in (v.thumb_key, v.original_key) if v.storage_backend == 's3' else ():
                if not extra:
                    continue
                try:
                    storage.delete(self.env, extra)
                except Exception:
                    _logger.exception('Could not delete %s from storage', extra)
            if v.attachment_id:
                v.attachment_id.sudo().unlink()
            if v.thumb_attachment_id:
                v.thumb_attachment_id.sudo().unlink()
            v.write({'state': 'deleted', 'thumb_key': False, 'original_key': False, 'transcript': False, 'captions_vtt': False,
                     'script': False, 'storage_key': False})

    # ------------------------------------------------------------------
    def _reason_in(self, ui_lang):
        if ui_lang != 'ar' or not self.communication_reason:
            return self.communication_reason
        return ai.reason_text(self.language_level, self.language_code or 'en', self.words_per_minute,
                              self.filler_count, self.transcript_source or 'none', 'ar')

    def _feedback_in(self, ui_lang):
        if ui_lang != 'ar' or not self.feedback_private:
            return self.feedback_private
        return ai.private_feedback({'words_per_minute': self.words_per_minute, 'filler_count': self.filler_count,
                                    'quality_flags': self.quality_flags}, self.kind, 'ar')

    def to_api(self, for_candidate=False):
        self.ensure_one()
        ui_lang = 'ar' if (self.env.context.get('lang') or '').startswith('ar') else 'en'
        data = {
            'id': self.id,
            'kind': self.kind,
            'state': self.state,
            'role': self.role_id and {'id': self.role_id.id, 'name': self.role_id.name} or None,
            'question': self.question_text,
            'question_id': self.question_id.id or None,
            'clip': self.kind == 'clip' and {
                'type': self.clip_type, 'label': self.clip_label or '',
                'language_id': self.clip_language_id.id or None, 'language_code': self.clip_language_id.code or None,
                'skill_id': self.clip_skill_id.id or None} or None,
            'duration': self.duration,
            'play_url': self.play_url() if self.state in ('uploaded', 'published') else None,
            'thumb_url': self.thumb_url() if self.state in ('uploaded', 'published') else None,
            'mime_type': self.mime_type,
            'processing': self.processing_state or None,
            'captions_vtt': self.captions_vtt,
            'transcript': self.transcript,
            'script_ai': bool(self.script and self.script_ai_tidied),
            'hints': {
                'score': self.communication_score,
                'reason': self._reason_in(ui_lang),
                'language_level': self.language_level,
                'words_per_minute': self.words_per_minute,
                'filler_count': self.filler_count,
                'quality_flags': [f for f in (self.quality_flags or '').split(',') if f],
            },
            'created': fields.Datetime.to_string(self.create_date),
        }
        if for_candidate:
            data['script'] = self.script
            data['feedback'] = self._feedback_in(ui_lang)
            data['take_count'] = self.take_count
            data['suggested_skills'] = [{'id': s.id, 'name': s.name} for s in self.suggested_skill_ids]
        return data
