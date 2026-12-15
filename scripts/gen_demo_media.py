#!/usr/bin/env python3
"""Make the demo videos, thumbnails and company logos in addons/jabjob/demo/media/.

The demo Vesumes are not real people: each "video" is a portrait card with the candidate's
initials, name and role, a DEMO badge, and the script shown line by line as captions, so
the app has something to play. Needs Pillow (with raqm for Arabic) and ffmpeg.

    python3 scripts/gen_demo_media.py
"""
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEMO = os.path.join(ROOT, 'addons', 'jabjob', 'demo')
OUT = os.path.join(DEMO, 'media')
W, H = 360, 640
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
FONT_B = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
PALETTE = ['#17202B', '#1D3557', '#264653', '#3A0CA3', '#6A4C93', '#0F4C5C', '#7A4B2A', '#BC4749']
RED = '#D6272C'


def load_content():
    spec = importlib.util.spec_from_file_location('demo_content', os.path.join(DEMO, 'content.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def is_ar(text):
    return bool(re.search(r'[؀-ۿ]', text or ''))


def font(size, bold=False):
    return ImageFont.truetype(FONT_B if bold else FONT, size)


def initials(name):
    parts = [p for p in re.split(r'\s+', name) if p]
    if is_ar(name):  # Arabic letters join and run right to left: one letter reads better
        return parts[0][0]
    return ''.join(p[0] for p in parts[:2]).upper()


def wrap(draw, text, fnt, width):
    words, lines, line = text.split(), [], ''
    for w in words:
        trial = (line + ' ' + w).strip()
        if draw.textlength(trial, font=fnt) <= width:
            line = trial
        else:
            if line:
                lines.append(line)
            line = w
    if line:
        lines.append(line)
    return lines


def draw_text(draw, xy, text, fnt, fill, anchor='mm'):
    kw = {'direction': 'rtl', 'language': 'ar'} if is_ar(text) else {}
    draw.text(xy, text, font=fnt, fill=fill, anchor=anchor, **kw)


def card(name, subtitle, color, caption=None, badge='DEMO VESUME'):
    img = Image.new('RGB', (W, H), color)
    d = ImageDraw.Draw(img)
    # soft lighter band at the top
    top = Image.new('RGB', (W, 270), '#FFFFFF')
    img.paste(Image.blend(Image.new('RGB', (W, 270), color), top, 0.08), (0, 0))
    d.ellipse((W / 2 - 70, 110, W / 2 + 70, 250), fill='#FFFFFF')
    draw_text(d, (W / 2, 180), initials(name), font(54, True), color)
    draw_text(d, (W / 2, 290), name, font(24, True), 'white')
    for i, line in enumerate(wrap(d, subtitle, font(16), W - 40)[:2]):
        draw_text(d, (W / 2, 322 + i * 22), line, font(16), '#E8E8E8')
    if caption:
        fnt = font(18)
        lines = wrap(d, caption, fnt, W - 56)[:5]
        y0 = 470 - 13 * len(lines)
        box = Image.new('RGBA', (W, H))
        bd = ImageDraw.Draw(box)
        bd.rounded_rectangle((16, y0 - 22, W - 16, y0 + 26 * len(lines) + 4), 14, fill=(0, 0, 0, 110))
        img = Image.alpha_composite(img.convert('RGBA'), box).convert('RGB')
        d = ImageDraw.Draw(img)
        for i, line in enumerate(lines):
            draw_text(d, (W / 2, y0 + i * 26), line, fnt, 'white')
    d.rounded_rectangle((W / 2 - 68, 66, W / 2 + 68, 94), 14, fill=RED)
    d.text((W / 2, 80), badge, font=font(13, True), fill='white', anchor='mm')
    d.text((W / 2, H - 28), 'Jab Job · sample video, not a real person', font=font(12), fill='#BBBBBB', anchor='mm')
    return img


def sentences(text):
    parts = re.split(r'(?<=[.!?؟،])\s+', text.strip())
    out = []
    for p in parts:
        if out and len(out[-1]) + len(p) < 70:
            out[-1] += ' ' + p
        else:
            out.append(p)
    return [p for p in out if p]


def make_video(frames, path):
    """frames: [(PIL image, seconds)] -> small H.264 MP4."""
    tmp = tempfile.mkdtemp()
    try:
        lst = os.path.join(tmp, 'list.txt')
        with open(lst, 'w') as f:
            for i, (img, secs) in enumerate(frames):
                p = os.path.join(tmp, f'{i:03d}.png')
                img.save(p)
                f.write(f"file '{p}'\nduration {secs:.2f}\n")
            f.write(f"file '{p}'\n")
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst,
                        '-f', 'lavfi', '-i', 'anullsrc=r=22050:cl=mono', '-shortest',
                        '-vf', 'fps=10,format=yuv420p', '-c:v', 'libx264', '-preset', 'slow', '-crf', '30',
                        '-tune', 'stillimage', '-c:a', 'aac', '-b:a', '16k', '-movflags', '+faststart', path],
                       check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def timed(lines, min_total=30.0):
    words = [max(3, len(line.split())) for line in lines]
    secs = [w / 2.3 for w in words]
    scale = max(1.0, min_total / sum(secs))
    return [s * scale for s in secs]


def main():
    c = load_content()
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    sys.path.insert(0, DEMO)
    from script import vesume_script  # noqa: E402  (demo/script.py, shared with the loader)
    for i, cand in enumerate(c.CANDIDATES):
        color = PALETTE[i % len(PALETTE)]
        role = cand['roles'][0]
        text = vesume_script(c, cand)
        lines = sentences(text)
        frames = [(card(cand['name'], cand['headline'], color, caption=line), s)
                  for line, s in zip(lines, timed(lines))]
        make_video(frames, os.path.join(OUT, f"{cand['key']}-vesume.mp4"))
        card(cand['name'], cand['headline'], color).save(os.path.join(OUT, f"{cand['key']}-vesume.jpg"), quality=82)
        answer = card(cand['name'], role, color, caption='Video answer' if cand['lang'] == 'en' else 'رد بالفيديو',
                      badge='DEMO ANSWER')
        make_video([(answer, 20)], os.path.join(OUT, f"{cand['key']}-answer.mp4"))
        answer.save(os.path.join(OUT, f"{cand['key']}-answer.jpg"), quality=82)
        for kind, _code, label in cand.get('clips', []):
            clip = card(cand['name'], label, color, caption=f'Proof clip: {label}', badge='DEMO CLIP')
            make_video([(clip, 15)], os.path.join(OUT, f"{cand['key']}-clip.mp4"))
            clip.save(os.path.join(OUT, f"{cand['key']}-clip.jpg"), quality=82)
    # A neutral answer for the person loading the demo (their own demo applications)
    you = card('Your answer', 'Sample video answer', PALETTE[0], caption='Demo video answer', badge='DEMO ANSWER')
    make_video([(you, 20)], os.path.join(OUT, 'you-answer.mp4'))
    you.save(os.path.join(OUT, 'you-answer.jpg'), quality=82)
    for comp in c.COMPANIES:
        logo = Image.new('RGB', (256, 256), comp['color'])
        d = ImageDraw.Draw(logo)
        d.text((128, 128), initials(comp['name']), font=font(96, True), fill='white', anchor='mm')
        logo.save(os.path.join(OUT, f"logo-{comp['key']}.png"))
    total = sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT))
    print(f'{len(os.listdir(OUT))} files, {total / 1024:.0f} KB in {OUT}')


if __name__ == '__main__':
    main()
