"""Read a CV just far enough to invite the person: their name and email.

Everything runs on this server (poppler and tesseract), no CV is sent to an AI provider, and the
caller throws the file away after reading it. JabJob stays "no CV": the video is what counts.

PDF (text or scanned), Word (.docx, and the email only for the old .doc), and photos (JPG, PNG).
"""
import html
import io
import logging
import os
import re
import subprocess
import tempfile
import zipfile

_logger = logging.getLogger(__name__)

MAX_BYTES = 10 * 1024 * 1024
MAX_PAGES = 4          # contact details are at the top, sometimes at the very end of a short CV
OCR_PAGES = 2
MAX_XML = 20 * 1024 * 1024
EXTENSIONS = ('pdf', 'docx', 'doc', 'jpg', 'jpeg', 'png')


class CvError(Exception):
    """The file is not something we can read. ``code`` is translated by the app."""
    def __init__(self, code):
        super().__init__(code)
        self.code = code


# ----------------------------------------------------------------------
# File to text
# ----------------------------------------------------------------------
def _run(cmd, timeout):
    from .media import _lift_memory_limit
    return subprocess.run(cmd, capture_output=True, timeout=timeout, check=False,
                          stdin=subprocess.DEVNULL, preexec_fn=_lift_memory_limit)  # noqa: PLW1509


def kind_of(data):
    """By content, not by name: people rename files."""
    if data[:1024].lstrip().startswith(b'%PDF'):
        return 'pdf'
    if data.startswith(b'PK\x03\x04'):
        return 'docx'
    if data.startswith(b'\xd0\xcf\x11\xe0'):
        return 'doc'
    if data.startswith((b'\xff\xd8\xff', b'\x89PNG')):
        return 'image'
    raise CvError('cv_bad_type')


def _ocr(path):
    try:
        out = _run(['tesseract', path, '-', '-l', 'eng', '--psm', '3'], 60)
    except FileNotFoundError:
        _logger.warning('tesseract is not installed: scanned CVs cannot be read')
        return ''
    return out.stdout.decode('utf-8', 'ignore') if not out.returncode else ''


def _pdf_links(data):
    """Emails often sit behind an icon: the mailto: link has them, the page text does not."""
    try:
        from PyPDF2 import PdfReader
        found = []
        for page in list(PdfReader(io.BytesIO(data)).pages)[:MAX_PAGES]:
            for ref in page.get('/Annots') or []:
                uri = str(((ref.get_object().get('/A') or {}).get_object() or {}).get('/URI') or '')
                if uri.lower().startswith('mailto:'):
                    found.append(uri[7:].split('?')[0])
        return found
    except Exception:  # a broken link table must not stop the reading
        return []


def _pdf_text(data, workdir):
    path = os.path.join(workdir, 'cv.pdf')
    with open(path, 'wb') as f:
        f.write(data)
    out = _run(['pdftotext', '-enc', 'UTF-8', '-l', str(MAX_PAGES), path, '-'], 30)
    if out.returncode and b'assword' in out.stderr:
        raise CvError('cv_locked')
    text = out.stdout.decode('utf-8', 'ignore')
    links = _pdf_links(data)
    if not links and not find_emails(text) and len(text.strip()) < 200:  # a scan
        _run(['pdftoppm', '-r', '200', '-l', str(OCR_PAGES), '-scale-to', '2400', '-gray', '-png', path,
              os.path.join(workdir, 'page')], 60)
        for name in sorted(n for n in os.listdir(workdir) if n.startswith('page')):
            text += '\n' + _ocr(os.path.join(workdir, name))
    return text, links


def _docx_text(data):
    parts, links = [], []
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = [n for n in z.namelist() if re.fullmatch(r'word/(header\d*|document|footer\d*)\.xml', n)]
            if 'word/document.xml' not in names:
                raise CvError('cv_bad_type')
            order = {'h': 0, 'd': 1, 'f': 2}
            for name in sorted(names, key=lambda n: order[n[5]]):
                if z.getinfo(name).file_size > MAX_XML:
                    continue
                xml = z.read(name).decode('utf-8', 'ignore')
                # a text box is stored twice (new and old Word format)
                xml = re.sub(r'<mc:Fallback>.*?</mc:Fallback>', '', xml, flags=re.S)
                xml = re.sub(r'</w:p>|<w:br\b[^>]*>', '\n', xml)
                xml = re.sub(r'<w:tab\b[^>]*>', ' ', xml)
                parts.append(html.unescape(re.sub(r'<[^>]+>', '', xml)))
            rels = 'word/_rels/document.xml.rels'
            if rels in z.namelist() and z.getinfo(rels).file_size < MAX_XML:
                links = [html.unescape(m) for m in re.findall(r'"mailto:([^"?]+)', z.read(rels).decode('utf-8', 'ignore'))]
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError) as exc:
        raise CvError('cv_unreadable') from exc
    return '\n'.join(parts), links


def _doc_text(data):
    """Old .doc: the text is stored as plain or two-byte characters. Enough to find the email."""
    return data.decode('latin-1') + '\n' + data[:len(data) // 2 * 2].decode('utf-16-le', 'ignore')


def _image_text(data, workdir):
    from PIL import Image, ImageOps
    try:
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert('L')
    except Exception as exc:
        raise CvError('cv_unreadable') from exc
    img.thumbnail((3000, 3000))
    path = os.path.join(workdir, 'cv.png')
    img.save(path)
    return _ocr(path)


def read_text(data):
    """(text, mailto addresses, kind) of the file."""
    kind = kind_of(data)
    with tempfile.TemporaryDirectory(prefix='jjcv') as workdir:
        try:
            if kind == 'pdf':
                text, links = _pdf_text(data, workdir)
            elif kind == 'docx':
                text, links = _docx_text(data)
            elif kind == 'doc':
                text, links = _doc_text(data), []
            else:
                text, links = _image_text(data, workdir), []
        except subprocess.TimeoutExpired as exc:
            raise CvError('cv_unreadable') from exc
    return text, links, kind


# ----------------------------------------------------------------------
# Text to email and name
# ----------------------------------------------------------------------
EMAIL = re.compile(r'[A-Za-z0-9][A-Za-z0-9._%+\-]{0,63}@(?:[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,24}')
VALID = re.compile(EMAIL.pattern + r'\Z')


def clean_email(value):
    """Lower-case address, or '' when it is not one."""
    value = (value or '').strip().lower()
    return value if len(value) <= 254 and VALID.match(value) and '..' not in value else ''


def _unglue(addr):
    """PDF text can run into the next word (name@gmail.comPhone) or the phone before it."""
    addr = re.sub(r'(\.(?:com|net|org|edu|eg|sa|ae|io|me|co|info))[A-Z][a-z]\w*$', r'\1', addr)
    return re.sub(r'^\+?\d{11,14}(?=[A-Za-z])', '', addr)


def find_emails(text):
    """Every email in the text, in order, without repeats."""
    found = [_unglue(m) for m in EMAIL.findall(text or '')]
    if not found:  # "name @ gmail . com", or the address broken over two lines
        near = re.sub(r'[ \t]*@[ \t]*', '@', text or '')
        near = re.sub(r'(@[\w\-]+)[ \t]*\.[ \t]*(?=(?:com|net|org|edu)\b)', r'\1.', near)
        near = re.sub(r'(@[\w\-]*)\r?\n[ \t]*(?=[\w\-]*\.(?:com|net|org|edu)\b)', r'\1', near)
        found = [_unglue(m) for m in EMAIL.findall(near)]
    out = []
    for addr in found:
        addr = clean_email(addr)
        if addr and addr not in out:
            out.append(addr)
    return out


NOT_A_NAME = set('''curriculum vitae resume cv profile summary objective career personal information info contact
contacts details data address email mail phone mobile tel cairo egypt giza alexandria dubai education experience work skills
languages about me name page senior junior engineer manager accountant specialist agent officer assistant executive
developer designer teacher sales marketing customer service call center centre representative receptionist nurse doctor
supervisor coordinator consultant analyst driver chef waiter barista cashier secretary administrator hr human resources
university faculty bachelor school of the and for in at with street st date birth nationality egyptian marital
status single married male female gender professional graduate fresh student team leader head technical support
سيرة ذاتية السيرة الذاتية بيانات شخصية الاسم العنوان الهاتف موبايل البريد الالكتروني الإلكتروني مهندس محاسب'''.split())


def _as_name(line):
    line = re.sub(r'^\s*(?:full\s+)?(?:name|الاسم)\s*[:\-]\s*', '', line, flags=re.I)
    line = re.sub(r'[|•·,/].*$', '', line).strip(' .:-_\t')
    words = line.split()
    if not 2 <= len(words) <= 5 or len(line) > 50:
        return ''
    for w in words:
        if not re.fullmatch(r"[^\W\d_]+(?:[.'’\-][^\W\d_]*)*", w) or w.lower().strip('.') in NOT_A_NAME:
            return ''
        if w[0].isascii() and not w[0].isupper() and w.lower() not in ('el', 'al', 'abd', 'abdel', 'abu', 'bin', 'ben', 'de'):
            return ''
    return ' '.join(w.capitalize() if w.isascii() and w.isupper() else w for w in words)


def _overlap(name, other):
    other = re.sub(r'[^a-z]', '', other.lower())
    return sum(1 for w in name.lower().split() if len(w) > 2 and w in other)


def name_from_file(filename):
    stem = re.sub(r'\.\w{2,5}$', '', os.path.basename(filename or ''))
    stem = re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', re.sub(r'[\W\d_]+', ' ', stem))
    words = [w for w in stem.split() if w.lower() not in NOT_A_NAME
             and w.lower() not in ('final', 'new', 'updated', 'copy', 'pdf', 'doc', 'docx', 'scan', 'img', 'image', 'whatsapp')]
    return _as_name(' '.join(w.capitalize() if w.islower() else w for w in words))


def find_name(text, email='', filename=''):
    lines = [ln.strip() for ln in (text or '').splitlines() if ln.strip()]
    from_file = name_from_file(filename)
    best, best_score = '', 0
    for i, line in enumerate(lines[:40]):
        name = _as_name(line)
        if not name:
            continue
        score = 3 * _overlap(name, email.split('@')[0]) + 2 * _overlap(name, from_file)
        score += 2 if i < 3 else 1 if i < 8 else 0
        if score > best_score:
            best, best_score = name, score
    return best or from_file


def read_cv(data, filename=''):
    """{'email', 'name', 'several'}: what the invitation needs, blank when not found."""
    if not data:
        raise CvError('cv_unreadable')
    if len(data) > MAX_BYTES:
        raise CvError('cv_too_big')
    text, links, kind = read_text(data)
    emails = find_emails(text)
    for link in map(clean_email, links):
        if link and link not in emails:
            emails.append(link)
    # Their own address comes first; a referee's or an old employer's comes later. One that
    # looks like the person's name wins over one that does not.
    source = '' if kind == 'doc' else text
    guess = find_name(source, '', filename)
    email = max(emails, key=lambda e: (min(_overlap(guess, e.split('@')[0]), 2), -emails.index(e))) if emails else ''
    return {'email': email, 'name': find_name(source, email, filename), 'several': len(emails) > 1}
