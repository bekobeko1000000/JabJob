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

    def _shape(self, path):
        out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                              'stream=width,height', '-of', 'csv=p=0', path],
                             capture_output=True, text=True, check=True).stdout.strip()
        return tuple(int(x) for x in out.split(','))

    def test_camera_turns_after_start(self):
        """The first moments are landscape, the rest portrait: the video is portrait, not stretched wide."""
        if not media.available():
            raise unittest.SkipTest('ffmpeg not installed')
        work = tempfile.mkdtemp()
        for name, size, seconds in (('a', '1280x720', 0.5), ('b', '720x1280', 3)):
            # A white square in the middle: it must stay a square
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i',
                            f'color=black:s={size}:r=30:d={seconds},drawbox=x=(iw-360)/2:y=(ih-360)/2:w=360:h=360:c=white:t=fill',
                            '-c:v', 'libvpx', '-b:v', '2M', os.path.join(work, name + '.webm')], check=True, timeout=120)
        with open(os.path.join(work, 'list'), 'w') as f:
            f.write('file a.webm\nfile b.webm\n')
        src = os.path.join(work, 'in.webm')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-i', os.path.join(work, 'list'),
                        '-c', 'copy', src], check=True, timeout=120)
        mp4, jpg, _duration = media.transcode(src, work)
        self.assertEqual(self._shape(mp4), (404, 720))
        self.assertEqual(self._shape(jpg)[0], 480)
        self.assertGreater(self._shape(jpg)[1], 800)
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', '2', '-i', mp4, '-frames:v', '1', '-f', 'rawvideo',
                              '-pix_fmt', 'gray', '-'], capture_output=True, check=True, timeout=120).stdout
        wide = sum(p > 128 for p in raw[360 * 404:361 * 404])
        tall = sum(p > 128 for p in raw[202::404])
        self.assertAlmostEqual(wide, tall, delta=6)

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

    def test_uneven_phone_frames_become_30_a_second(self):
        # Millisecond time stamps made ffmpeg write 1000 frames a second, which no iPhone plays
        if not media.available():
            raise unittest.SkipTest('ffmpeg not installed')
        work = tempfile.mkdtemp()
        src = os.path.join(work, 'in.webm')
        subprocess.run(
            ['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc=size=360x640:rate=30:duration=3',
             '-vf', "settb=1/1000,setpts='N*33+mod(N*7919,31)'", '-fps_mode', 'passthrough', '-enc_time_base', '1/1000',
             '-c:v', 'libvpx', src], check=True, capture_output=True, timeout=120)
        # Phones don't write the frame rate in the file: blank that field (DefaultDuration)
        with open(src, 'rb') as f:
            data = bytearray(f.read())
        at = data.find(b'\x23\xe3\x83')
        self.assertGreater(at, 0)
        size = (data[at + 3] & 0x7f) + 4
        data[at:at + size] = bytes([0xEC, 0x80 | (size - 2)]) + b'\0' * (size - 2)
        with open(src, 'wb') as f:
            f.write(data)
        mp4, _jpg, duration = media.transcode(src, work)
        out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                              'stream=pix_fmt,r_frame_rate,nb_frames', '-of', 'csv=p=0', mp4],
                             capture_output=True, text=True, check=True).stdout.strip().split(',')
        self.assertEqual(out[:2], ['yuv420p', '30/1'])
        self.assertLess(int(out[2]), 100)
        self.assertAlmostEqual(duration, 3, delta=0.2)

    def test_old_video_without_state_is_compressed(self):
        # Videos recorded before compression existed have no processing state
        if not media.available():
            raise unittest.SkipTest('ffmpeg not installed')
        video = self.env['jabjob.video'].create({
            'candidate_id': self.candidate.id, 'kind': 'vesume', 'storage_backend': 'local'})
        video.store_local(self._sample_webm(), 'video/webm')
        video.mark_uploaded(duration=3)
        video.processing_state = False
        self.env['jabjob.video']._cron_process_videos()
        self.assertEqual(video.processing_state, 'done')
        self.assertEqual(video.mime_type, 'video/mp4')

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

    def test_replaced_originals_deleted_after_an_hour(self):
        from datetime import timedelta
        from unittest.mock import patch
        from odoo import fields
        now = fields.Datetime.now()
        old = self.env['jabjob.video'].create({
            'candidate_id': self.candidate.id, 'kind': 'vesume', 'storage_backend': 's3',
            'storage_key': 'v/1.mp4', 'original_key': 'v/1.webm', 'processed_date': now - timedelta(hours=2)})
        fresh = self.env['jabjob.video'].create({
            'candidate_id': self.candidate.id, 'kind': 'vesume', 'storage_backend': 's3',
            'storage_key': 'v/2.mp4', 'original_key': 'v/2.webm', 'processed_date': now})
        with patch('odoo.addons.jabjob.services.storage.delete') as delete:
            self.env['jabjob.video']._delete_replaced_originals()
        delete.assert_called_once_with(self.env, 'v/1.webm')
        self.assertFalse(old.original_key)
        self.assertEqual(fresh.original_key, 'v/2.webm')
