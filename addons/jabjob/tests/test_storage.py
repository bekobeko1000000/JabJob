import datetime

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
