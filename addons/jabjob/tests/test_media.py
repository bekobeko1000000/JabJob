import os
import subprocess
import tempfile
import unittest

from odoo.tests import TransactionCase, tagged

from ..services import media
from .common import make_candidate


@tagged('post_install', '-at_install')
class TestVideoProcessing(TransactionCase):

    def setUp(self):
        super().setUp()
        _user, self.candidate = make_candidate(self.env, '+201000000777', 'Media Test')

    def _sample_webm(self):
        path = os.path.join(tempfile.mkdtemp(), 'in.webm')
        subprocess.run(
            ['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=size=1280x1920:rate=25:duration=3',
             '-f', 'lavfi', '-i', 'sine=frequency=440:duration=3', '-c:v', 'libvpx', '-b:v', '4M',
             '-c:a', 'libopus', path], check=True, capture_output=True, timeout=120)
        with open(path, 'rb') as f:
            return f.read()

    def test_compress_local_video(self):
        if not media.available():
            raise unittest.SkipTest('ffmpeg not installed')
        data = self._sample_webm()
        video = self.env['jabjob.video'].create({
            'candidate_id': self.candidate.id, 'kind': 'vesume', 'storage_backend': 'local'})
        video.store_local(data, 'video/webm')
        video.mark_uploaded(duration=3)
        self.assertEqual(video.processing_state, 'pending')
        self.env['jabjob.video']._cron_process_videos()
        self.assertEqual(video.processing_state, 'done')
        self.assertEqual(video.mime_type, 'video/mp4')
        self.assertEqual(video.attachment_id.mimetype, 'video/mp4')
        self.assertEqual(video.original_size_bytes, len(data))
        self.assertTrue(video.thumb_attachment_id)
        self.assertEqual(video.thumb_url(), f'/api/jabjob/videos/{video.id}/thumb')
        api = video.to_api()
        self.assertEqual(api['mime_type'], 'video/mp4')
        self.assertTrue(api['thumb_url'])
        # Portrait shape kept, height capped at 720
        mp4 = os.path.join(tempfile.mkdtemp(), 'o.mp4')
        with open(mp4, 'wb') as f:
            f.write(video.attachment_id.raw)
        out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                              'stream=width,height,codec_name', '-of', 'csv=p=0', mp4],
                             capture_output=True, text=True, check=True).stdout.strip()
        codec, width, height = out.split(',')
        self.assertEqual(codec, 'h264')
        self.assertEqual(int(height), 720)
        self.assertEqual(int(width), 480)
        thumb = video.thumb_attachment_id
        video.action_delete()
        self.assertFalse(thumb.exists())

    def test_broken_video_keeps_original(self):
        if not media.available():
            raise unittest.SkipTest('ffmpeg not installed')
        video = self.env['jabjob.video'].create({
            'candidate_id': self.candidate.id, 'kind': 'vesume', 'storage_backend': 'local'})
        video.store_local(b'not a video', 'video/webm')
        video.mark_uploaded(duration=3)
        self.env['jabjob.video']._cron_process_videos()
        self.assertEqual(video.processing_state, 'failed')
        self.assertEqual(video.attachment_id.raw, b'not a video')
