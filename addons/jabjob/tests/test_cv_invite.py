import io
import json
import os
import shutil
import zipfile
from datetime import timedelta
from unittest import skipUnless
from unittest.mock import patch

from odoo import fields
from odoo.tests import HttpCase, TransactionCase, tagged

from ..services import cv, email as mailer
from .common import chat_job, make_candidate, make_employer


def make_pdf(*lines, link=None):
    """A small one-page PDF with real text."""
    from reportlab.pdfgen import canvas
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    for i, line in enumerate(lines):
        c.drawString(60, 780 - i * 20, line)
    if link:
        c.linkURL(link, (60, 700, 200, 720))
    c.save()
    return buf.getvalue()


def make_docx(*lines):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        z.writestr('word/document.xml', '<w:document><w:body>%s</w:body></w:document>' % ''.join(
            '<w:p>%s</w:p>' % ''.join(f'<w:r><w:t>{part}</w:t></w:r>' for part in line.split('|')) for line in lines))
    return buf.getvalue()


def make_photo(*lines):
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new('RGB', (1400, 700), 'white')
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=44)
    for i, line in enumerate(lines):
        draw.text((80, 80 + i * 90), line, fill='black', font=font)
    buf = io.BytesIO()
    img.save(buf, 'PNG')
    return buf.getvalue()


@tagged('post_install', '-at_install', 'jabjob')
class TestReadCv(TransactionCase):

    def test_emails(self):
        for text, want in [
            ('Mail: Ahmed.Hassan@Gmail.com, ref: boss@hotel.eg', ['ahmed.hassan@gmail.com', 'boss@hotel.eg']),
            ('ahmed@gmail.comPhone 0100', ['ahmed@gmail.com']),
            ('01001234567ahmed@gmail.com', ['ahmed@gmail.com']),
            ('mona.ali @ gmail . com', ['mona.ali@gmail.com']),
            ('mona.ali@\ngmail.com', ['mona.ali@gmail.com']),
            ('no email here @ all', []),
        ]:
            self.assertEqual(cv.find_emails(text), want, text)
        self.assertEqual(cv.clean_email('a@b.com\r\nBcc: x@y.com'), '')
        self.assertEqual(cv.clean_email(' A@B.com '), 'a@b.com')

    def test_names(self):
        self.assertEqual(cv.find_name('CURRICULUM VITAE\nMONA EL SAYED\nSales Manager\nCairo, Egypt', 'mona.sayed@x.com'),
                         'Mona El Sayed')
        self.assertEqual(cv.find_name('Senior Accountant\nJohn Smith', 'jsmith@x.com'), 'John Smith')
        self.assertEqual(cv.find_name('', '', 'Ahmed_Hassan_CV-final(2).pdf'), 'Ahmed Hassan')
        self.assertEqual(cv.find_name('منى السيد\nالقاهرة', 'm@x.com'), 'منى السيد')
        self.assertEqual(cv.find_name('Work Experience\n2019', '', 'scan001.pdf'), '')

    def test_files(self):
        out = cv.read_cv(make_pdf('Ahmed Hassan', 'Receptionist', 'ahmed.hassan@example.com'), 'x.pdf')
        self.assertEqual(out, {'email': 'ahmed.hassan@example.com', 'name': 'Ahmed Hassan', 'several': False})
        # the address only behind a link
        out = cv.read_cv(make_pdf('Ahmed Hassan', 'Email me', link='mailto:ahmed@example.com?subject=hi'), 'x.pdf')
        self.assertEqual(out['email'], 'ahmed@example.com')
        # Word splits one address over several runs; the person's own address wins over the referee's
        out = cv.read_cv(make_docx('Mona Ali', 'Referee: boss@hotel.com', 'mona|.ali@|example.com'), 'x.docx')
        self.assertEqual(out, {'email': 'mona.ali@example.com', 'name': 'Mona Ali', 'several': True})
        out = cv.read_cv(b'\xd0\xcf\x11\xe0' + 'mona@example.com'.encode('utf-16-le'), 'Mona Ali.doc')
        self.assertEqual((out['email'], out['name']), ('mona@example.com', 'Mona Ali'))

    def test_bad_files(self):
        for data, code in [(b'hello', 'cv_bad_type'), (b'', 'cv_unreadable'), (b'PK\x03\x04junk', 'cv_unreadable'),
                           (b'%PDF' + b'x' * cv.MAX_BYTES, 'cv_too_big'), (b'\x89PNGjunk', 'cv_unreadable')]:
            with self.assertRaises(cv.CvError) as err:
                cv.read_cv(data, 'x')
            self.assertEqual(err.exception.code, code)
        self.assertEqual(cv.read_cv(b'%PDF-1.4 broken', 'x.pdf')['email'], '')

    @skipUnless(shutil.which('tesseract'), 'tesseract is in the JabJob image')
    def test_photo_and_scan(self):
        photo = make_photo('Karim Adel', 'Barista', 'karim.adel@example.com')
        self.assertEqual(cv.read_cv(photo, 'IMG_1.png'),
                         {'email': 'karim.adel@example.com', 'name': 'Karim Adel', 'several': False})
        from PIL import Image
        buf = io.BytesIO()
        Image.open(io.BytesIO(photo)).convert('RGB').save(buf, 'PDF')
        self.assertEqual(cv.read_cv(buf.getvalue(), 'scan.pdf')['email'], 'karim.adel@example.com')


@tagged('post_install', '-at_install', 'jabjob')
class TestCvInvite(HttpCase):

    def setUp(self):
        super().setUp()
        self.env['ir.config_parameter'].sudo().set_param('jabjob.otp_debug', 'True')
        env_patch = patch.dict(os.environ, {'JABJOB_STORAGE': 'local', 'JABJOB_SMTP_HOST': 'smtp.test',
                                            'JABJOB_APP_ORIGIN': 'https://app.jabjobs.com'})
        env_patch.start()
        self.addCleanup(env_patch.stop)
        self.emp_user, self.org = make_employer(self.env, '+201001120001')
        self.job, _r = chat_job(self.env, self.emp_user, self.org, [
            'I need 2 English speaking receptionists for our hotel in Dubai Marina, full time, fluent English, '
            'salary 8000 to 10000 AED'])
        self.job.action_jabjob_publish()
        self.path = f'/employer/jobs/{self.job.id}/cv'
        self.Invite = self.env['jabjob.cv.invite']

    def call(self, path, data=None, status=200, method=None):
        res = self.url_open('/api/jabjob' + path, data=json.dumps(data) if data is not None else None,
                            headers={'Content-Type': 'application/json', 'X-JabJob': '1'},
                            method=method or ('POST' if data is not None else 'GET'))
        self.assertEqual(res.status_code, status, res.text)
        return res.json()

    def login(self, phone):
        code = self.call('/auth/otp/request', {'phone': phone})['debug_code']
        return self.call('/auth/otp/verify', {'phone': phone, 'code': code})

    def upload(self, data, name='cv.pdf', status=200):
        res = self.url_open('/api/jabjob' + self.path, files={'file': (name, data)}, headers={'X-JabJob': '1'})
        self.assertEqual(res.status_code, status, res.text)
        return res.json()

    def cron(self, ok=True):
        """Run the sender; returns the arguments of every email."""
        with patch.object(mailer, 'send_invite', return_value=ok) as send:
            self.Invite._cron_send(commit=False)
        return send.call_args_list

    def invite(self, email='mona.ali@example.com', name='Mona Ali', send=True):
        inv = self.Invite.create({'job_id': self.job.id, 'user_id': self.emp_user.id, 'name': name, 'email': email})
        if send:
            inv.jabjob_send(self.emp_user)
            self.cron()
        return inv

    def test_upload_check_send_answer(self):
        self.login('+201001120001')
        before = self.env['ir.attachment'].search_count([])
        self.upload(make_pdf('Mona Ali', 'mona.ali@example.com'))
        self.assertTrue(self.upload(make_pdf('Mona Ali', 'mona.ali@example.com'))['already'])
        self.upload(make_docx('Omar Said', 'no address'), 'omar.docx')
        self.assertEqual(self.upload(b'nothing', 'x.txt', 400)['error']['code'], 'cv_bad_type')
        self.assertEqual(self.env['ir.attachment'].search_count([]), before)  # the CVs are not kept
        rows = {r['name']: r for r in self.call(self.path)['invites']}
        self.assertEqual(set(rows), {'Mona Ali', 'Omar Said'})
        omar = rows['Omar Said']
        self.call(f"{self.path}/{omar['id']}", {'name': 'Omar Said', 'email': 'nope'}, 400, 'PUT')
        self.call(f"{self.path}/{omar['id']}", {'name': 'Omar Said', 'email': 'mona.ali@example.com'}, 400, 'PUT')
        self.call(f"{self.path}/{omar['id']}", {'name': 'Omar Said', 'email': 'Omar@Example.com'}, method='PUT')
        ids = [r['id'] for r in rows.values()]
        self.call(self.path + '/send', {'ids': ids}, 400)  # must confirm they may be contacted
        out = self.call(self.path + '/send', {'ids': ids, 'allowed': True, 'lang': 'en'})
        self.assertEqual({r['status'] for r in out['invites']}, {'queued'})
        calls = self.cron()
        self.assertEqual({c.args[1] for c in calls}, {'mona.ali@example.com', 'omar@example.com'})
        self.assertFalse(self.cron())  # nobody is emailed twice
        inv = self.Invite.search([('email', '=', 'mona.ali@example.com')])
        link = next(c.args[4] for c in calls if c.args[1] == inv.email)
        self.assertEqual(link, f'https://app.jabjobs.com/j/{self.job.screen_token}?inv={inv.token}')

        make_candidate(self.env, '+201001120002', 'Mona Ali')
        self.login('+201001120002')
        self.assertTrue(self.call(f'/public/jobs/{self.job.screen_token}?inv={inv.token}')['job']['screening'])
        inv.invalidate_recordset()
        self.assertEqual(inv.progress(), 'opened')
        app = self.call('/candidate/apply', {'share_token': self.job.screen_token, 'cv_invite': inv.token})['application']
        inv.invalidate_recordset()
        self.assertEqual((inv.applicant_id.id, inv.progress()), (app['id'], 'started'))
        inv.applicant_id.answers_date = fields.Datetime.now()
        self.assertEqual(inv.progress(), 'done')

    def test_other_company(self):
        inv = self.invite(send=False)
        make_employer(self.env, '+201001120003', company='Other Hotel')
        self.login('+201001120003')
        self.call(self.path, status=404)
        self.call(self.path + '/send', {'ids': [inv.id], 'allowed': True}, 404)

    def test_no_mail_server(self):
        inv = self.invite(send=False)
        self.login('+201001120001')
        with patch.dict(os.environ, {'JABJOB_SMTP_HOST': ''}):
            self.assertFalse(self.call(self.path)['email_ready'])
            self.call(self.path + '/send', {'ids': [inv.id], 'allowed': True}, 400)
        self.assertEqual(inv.state, 'draft')

    def test_mail_refused(self):
        inv = self.invite(send=False)
        inv.jabjob_send(self.emp_user)
        for _i in range(3):
            self.cron(ok=False)
        self.assertEqual(inv.state, 'failed')
        inv.jabjob_send(self.emp_user)  # can be tried again
        self.assertEqual(inv.state, 'queued')

    def test_day_limit(self):
        with patch.dict(os.environ, {'JABJOB_CV_INVITES_PER_DAY': '1'}):
            self.invite()
            with self.assertRaisesRegex(Exception, 'up to 1 people a day'):
                self.invite('b@example.com', 'B')

    def test_stop(self):
        inv = self.invite()
        res = self.url_open(f'/api/jabjob/public/cv-invite/{inv.token}/unsubscribe', data={'List-Unsubscribe': 'One-Click'})
        self.assertEqual(res.status_code, 200)
        inv.invalidate_recordset()
        self.assertEqual((inv.state, inv.email, inv.name), ('stopped', False, False))
        again = self.invite('MONA.ali@example.com'.lower(), send=False)
        again.jabjob_send(self.emp_user)
        self.assertEqual(again.state, 'stopped')
        self.assertFalse(self.cron())

    def test_message_and_mail(self):
        inv = self.invite(name='<b>Mona</b>', send=False)
        sent = []
        Mail = type(self.env['mail.mail'])

        def fake_send(mail, **kw):
            sent.append((mail.subject, mail.body_html, mail.email_from, mail.headers))
            mail.state = 'sent'
        with patch.object(Mail, 'send', fake_send):
            self.assertTrue(inv._deliver())
            self.job.confidential = True
            inv.lang = 'ar'
            self.assertTrue(inv._deliver())
        subject, body, sender, headers = sent[0]
        self.assertIn('Marina Hotel', subject)
        self.assertNotIn('<b>Mona', body)
        self.assertIn(f'/stop/{inv.token}', body)
        self.assertIn('Marina Hotel via JabJob', sender)
        self.assertIn('One-Click', headers)
        self.assertNotIn('Marina Hotel', ''.join(sent[1]))  # a confidential company stays hidden
        self.assertFalse(self.env['mail.mail'].search([('email_to', '=', inv.email)]))

    def test_retention(self):
        old, new = self.invite(send=False), self.invite('n@example.com', send=False)
        sent = self.invite('s@example.com')
        for rec, days in ((old, 8), (new, 2), (sent, 60)):
            self.env.cr.execute('UPDATE jabjob_cv_invite SET create_date = %s WHERE id = %s',
                                [fields.Datetime.now() - timedelta(days=days), rec.id])
        self.env.invalidate_all()
        self.env['jabjob.retention']._clean_cv_invites()
        self.assertEqual((old | new | sent).exists(), new | sent)
