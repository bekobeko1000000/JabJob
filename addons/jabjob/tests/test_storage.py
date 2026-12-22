import datetime
import os
from unittest.mock import patch

from odoo.tests import TransactionCase, tagged

from ..services import ai, storage


@tagged('post_install', '-at_install', 'jabjob')
class TestStorageAndHints(TransactionCase):

    def test_presign_matches_aws_reference(self):
        # AWS documentation example for a presigned GET (SigV4 query auth).
        url = storage.presign_url(
            'GET', 'https://examplebucket.s3.amazonaws.com', '', 'test.txt', 'us-east-1',
            'AKIAIOSFODNN7EXAMPLE', 'wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY', 86400,
            now=datetime.datetime(2013, 5, 24, 0, 0, 0, tzinfo=datetime.timezone.utc))
        self.assertTrue(url.endswith(
            'X-Amz-Signature=aeeed9bbccd4d02ee5c0109b86d86835f995330da4c265957d157751f604d404'), url)

    def test_presign_reference_signature(self):
        url = storage.presign_url(
            'GET', 'https://examplebucket.s3.amazonaws.com', 'x', 'test.txt', 'us-east-1',
            'AKIAIOSFODNN7EXAMPLE', 'wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY', 86400,
            now=datetime.datetime(2013, 5, 24, 0, 0, 0, tzinfo=datetime.timezone.utc))
        self.assertTrue(url.startswith('https://examplebucket.s3.amazonaws.com/x/test.txt?X-Amz-Algorithm=AWS4-HMAC-SHA256'))
        self.assertIn('X-Amz-Credential=AKIAIOSFODNN7EXAMPLE%2F20130524%2Fus-east-1%2Fs3%2Faws4_request', url)

    def test_media_link_signed_and_stable(self):
        # Same link for a whole hour (phones cache it), valid 1-2 hours, signed with the
        # shared key exactly as cdn/media-worker.js checks it.
        a = storage.media_link('https://media.example.com/', 'k3y', 'videos/12/a b.mp4', now=7200)
        b = storage.media_link('https://media.example.com', 'k3y', 'videos/12/a b.mp4', now=10799)
        self.assertEqual(a, b)
        self.assertTrue(a.startswith('https://media.example.com/videos/12/a%20b.mp4?exp=14400&sig='), a)
        import hashlib, hmac
        sig = hmac.new(b'k3y', b'videos/12/a b.mp4:14400', hashlib.sha256).hexdigest()
        self.assertTrue(a.endswith(sig))
        # Uploads still go straight to the bucket; playback uses the CDN when it is set
        with patch.dict(os.environ, {'JABJOB_STORAGE': 's3', 'JABJOB_S3_ENDPOINT': 'https://acc.r2.cloudflarestorage.com',
                                     'JABJOB_S3_ACCESS_KEY': 'ak', 'JABJOB_S3_SECRET_KEY': 'sk', 'JABJOB_S3_REGION': 'auto',
                                     'JABJOB_MEDIA_URL': 'https://media.example.com', 'JABJOB_MEDIA_KEY': 'k3y'}):
            self.assertTrue(storage.presign(self.env, 'GET', 'v/1.mp4').startswith('https://media.example.com/v/1.mp4?exp='))
            put = storage.presign(self.env, 'PUT', 'v/1.webm')
            self.assertTrue(put.startswith('https://acc.r2.cloudflarestorage.com/jabjob-videos/v/1.webm?'), put)
            self.assertIn('%2Fauto%2Fs3%2F', put)

    def test_share_links_use_the_live_app(self):
        from ..services import links
        with patch.dict(os.environ, {'JABJOB_APP_ORIGIN': 'https://app.jabjobs.com'}):
            os.environ.pop('JABJOB_SHARE_ORIGIN', None)
            self.assertEqual(links.app_base(self.env), 'https://app.jabjobs.com')
            self.assertEqual(links.share_base(self.env), 'https://app.jabjobs.com')
        with patch.dict(os.environ, {'JABJOB_APP_ORIGIN': 'http://localhost:8080/'}):
            self.assertEqual(links.share_base(self.env), 'http://localhost:8080')
        with patch.dict(os.environ, {'JABJOB_APP_ORIGIN': 'https://app.jabjobs.com', 'JABJOB_SHARE_ORIGIN': 'https://jj.example/'}):
            self.assertEqual(links.share_base(self.env), 'https://jj.example')

    def test_hints_from_script(self):
        script = ' '.join(['word'] * 120)
        hints = ai.communication_hints(script, 50, lang='en', source='script')
        self.assertLessEqual(hints['communication_score'], 85)
        self.assertEqual(hints['words_per_minute'], 144)
        self.assertIn('teleprompter', hints['communication_reason'])

    def test_fillers_and_flags(self):
        text = 'um so I uh worked like at a hotel um you know ' * 3
        hints = ai.communication_hints(text, 12, lang='en', source='stt')
        self.assertGreater(hints['filler_count'], 5)
        self.assertIn('too_short', hints['quality_flags'])

    def test_vtt(self):
        vtt = ai.to_vtt(ai.segments_from_script('Hello my name is Sara and I love guests', 6))
        self.assertTrue(vtt.startswith('WEBVTT'))
        self.assertIn('-->', vtt)
