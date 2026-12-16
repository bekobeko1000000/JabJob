"""Shareable Vesume video: the candidate's own Vesume as a vertical 720x1280 MP4 for TikTok,
Instagram Reels/Stories and WhatsApp Status.

The recording itself is never changed: no filters, no retouching, no cuts, no AI. It is only fitted
into a 9:16 frame (bars when it was filmed sideways), marked with a small JabJob logo and the date it
was recorded, and followed by a 3-second end card with a QR code and the link to the candidate's
skill card, so whoever sees it on social media can watch the full profile and join.
"""
import json
import os
import subprocess

from PIL import Image, ImageDraw, ImageFont

from . import media

W, H = 720, 1280
END_SECONDS = 3
NAVY = (23, 32, 43)
RED = (214, 39, 44)
WHITE = (255, 255, 255)
ASSETS = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'share')

# Fonts in the Odoo image (DejaVu has Arabic glyphs; Pillow there shapes Arabic with raqm).
FONTS = {
    'bold': ['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'],
    'regular': ['/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'],
}

TEXT = {
    'en': {
        'hire_me': 'Want to see more?',
        'scan': 'Scan to watch my JabJob profile',
        'tag': 'No CV. Show your skill.',
        'recorded': 'Recorded {date}',
    },
    'ar': {
        'hire_me': 'عايز تشوف أكتر؟',
        'scan': 'امسح الكود وشوف البروفايل بتاعي على JabJob',
        'tag': 'من غير CV. وريني مهارتك.',
        'recorded': 'اتسجل {date}',
    },
}


def _font(kind, size):
    for path in FONTS[kind]:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


def _text(draw, xy_center, text, font, fill, max_width=W - 96):
    """Centred text, wrapped to max_width; returns the y below it."""
    x, y = xy_center
    words, lines, line = text.split(), [], ''
    for word in words:
        probe = (line + ' ' + word).strip()
        if draw.textlength(probe, font=font) <= max_width or not line:
            line = probe
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    rtl = any('؀' <= ch <= 'ۿ' for ch in text)
    for ln in lines:
        kw = {'direction': 'rtl', 'language': 'ar'} if rtl and _has_raqm() else {}
        box = draw.textbbox((0, 0), ln, font=font, **kw)
        draw.text((x - (box[2] - box[0]) / 2, y), ln, font=font, fill=fill, **kw)
        y += (box[3] - box[1]) + int(font.size * 0.45)
    return y


def _has_raqm():
    from PIL import features
    return features.check('raqm')


def watermark_png(path, recorded_date, lang='en'):
    """Transparent 720x1280 overlay: JabJob logo top-left, recording date bottom-left."""
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    logo = Image.open(os.path.join(ASSETS, 'watermark.png')).convert('RGBA')
    logo.thumbnail((220, 80))
    img.alpha_composite(logo, (28, 36))
    if recorded_date:
        draw = ImageDraw.Draw(img)
        font = _font('bold', 22)
        label = TEXT.get(lang, TEXT['en'])['recorded'].format(date=recorded_date)
        kw = {'direction': 'rtl', 'language': 'ar'} if lang == 'ar' and _has_raqm() else {}
        box = draw.textbbox((0, 0), label, font=font, **kw)
        w, h = box[2] - box[0], box[3] - box[1]
        pad = 12
        x, y = 28, H - 60 - h
        draw.rounded_rectangle((x, y - pad, x + w + 2 * pad, y + h + pad), radius=18, fill=(0, 0, 0, 120))
        draw.text((x + pad, y - box[1]), label, font=font, fill=WHITE, **kw)
    img.save(path)
    return path


def end_card_png(path, url, name='', roles='', lang='en'):
    """The closing frame: logo, the candidate's name and roles, QR code and link to their skill card."""
    import qrcode
    t = TEXT.get(lang, TEXT['en'])
    img = Image.new('RGB', (W, H), WHITE)
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, W, 14), fill=RED)
    logo = Image.open(os.path.join(ASSETS, 'logo.png')).convert('RGBA')
    logo.thumbnail((230, 200))
    img.paste(logo, ((W - logo.width) // 2, 110), logo)
    y = 110 + logo.height + 50
    if name:
        y = _text(draw, (W / 2, y), name, _font('bold', 46), NAVY)
    if roles:
        y = _text(draw, (W / 2, y), roles, _font('regular', 30), (90, 98, 110))
    y += 30
    y = _text(draw, (W / 2, y), t['hire_me'], _font('bold', 38), RED)
    qr = qrcode.QRCode(border=2, box_size=10, error_correction=qrcode.constants.ERROR_CORRECT_M)
    qr.add_data(url)
    qr.make(fit=True)
    code = qr.make_image(fill_color=NAVY, back_color='white').convert('RGB')
    code = code.resize((340, 340), Image.NEAREST)
    y += 20
    img.paste(code, ((W - 340) // 2, y))
    y += 340 + 26
    y = _text(draw, (W / 2, y), t['scan'], _font('regular', 28), NAVY)
    short = url.split('://', 1)[-1]
    y = _text(draw, (W / 2, y + 6), short, _font('bold', 26), NAVY, max_width=W - 60)
    _text(draw, (W / 2, H - 110), t['tag'], _font('regular', 26), (90, 98, 110))
    img.save(path)
    return path


def has_audio(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a', '-show_entries', 'stream=index',
                          '-of', 'json', path], capture_output=True, text=True, timeout=60, check=False)
    try:
        return bool(json.loads(out.stdout or '{}').get('streams'))
    except ValueError:
        return False


def compose(src, workdir, url, recorded_date='', name='', roles='', lang='en'):
    """Return the path of the shareable MP4 built from the Vesume at ``src``."""
    mark = watermark_png(os.path.join(workdir, 'mark.png'), recorded_date, lang)
    card = end_card_png(os.path.join(workdir, 'card.png'), url, name, roles, lang)
    out = os.path.join(workdir, 'share.mp4')
    audio = has_audio(src)
    inputs = ['-i', src, '-i', mark, '-loop', '1', '-framerate', '30', '-t', str(END_SECONDS), '-i', card,
              '-f', 'lavfi', '-t', str(END_SECONDS), '-i', 'anullsrc=channel_layout=mono:sample_rate=44100']
    if not audio:
        length = media.probe_duration(src) or 1
        inputs += ['-f', 'lavfi', '-t', f'{length:.3f}', '-i', 'anullsrc=channel_layout=mono:sample_rate=44100']
    main_audio = '[0:a]' if audio else '[4:a]'
    graph = (
        # fit the recording inside 9:16 as it is (no crop, no zoom), navy bars where it does not fill
        f'[0:v]scale={W}:{H}:force_original_aspect_ratio=decrease,'
        f'pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=0x17202B,setsar=1,fps=30,format=yuv420p[v0];'
        '[v0][1:v]overlay=0:0:shortest=0[vm];'
        f'[2:v]scale={W}:{H},setsar=1,fps=30,format=yuv420p[vc];'
        f'{main_audio}aresample=44100,aformat=channel_layouts=mono[a0];'
        '[3:a]aresample=44100,aformat=channel_layouts=mono[a1];'
        '[vm][a0][vc][a1]concat=n=2:v=1:a=1[v][a]'
    )
    cmd = ['ffmpeg', '-nostdin', '-v', 'error', '-y', *inputs, '-filter_complex', graph, '-map', '[v]', '-map', '[a]',
           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', media.CRF, '-threads', media.THREADS,
           '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '96k', '-movflags', '+faststart']
    media._run(cmd + [out], timeout=900)
    return out
