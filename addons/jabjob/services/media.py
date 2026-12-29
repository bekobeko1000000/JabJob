"""Video processing with ffmpeg: every recording becomes an H.264/AAC MP4 (plays on every
phone, iPhone included, and starts fast because the index is at the front) of at most 720p,
plus a JPEG thumbnail. Browsers record WebM (Android/Chrome) or MP4 (iPhone) at a high bitrate;
the result is typically 3 to 8 times smaller.
"""
import json
import logging
import os
import resource
import shutil
import subprocess
import tempfile

_logger = logging.getLogger(__name__)

MAX_HEIGHT = 720
FPS = 30
CRF = os.environ.get('JABJOB_VIDEO_CRF', '26')  # 23 = better, 28 = smaller


def available():
    return bool(shutil.which('ffmpeg') and shutil.which('ffprobe'))


def probe_duration(path):
    out = subprocess.run(
        ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'json', path],
        capture_output=True, text=True, timeout=60, check=False)
    try:
        return float(json.loads(out.stdout or '{}').get('format', {}).get('duration') or 0)
    except (ValueError, TypeError):
        return 0.0


def _probe(path, *args):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', *args, '-of', 'json', path],
                         capture_output=True, text=True, timeout=120, check=False)
    try:
        return json.loads(out.stdout or '{}')
    except ValueError:
        return {}


def _time(entry):
    try:
        return float(entry.get('pts_time') or 0)
    except ValueError:
        return 0.0


def main_shape(path):
    """(width, height) the picture has for most of the video, or None when that can't be read.

    A phone camera can turn from landscape to portrait just after recording starts. The size only
    changes at a key frame, so those are enough to know how long each size lasts.
    """
    out = _probe(path, '-skip_frame', 'nokey', '-show_entries',
                 'frame=pts_time,width,height,sample_aspect_ratio:stream_side_data=rotation')
    frames = [f for f in out.get('frames', []) if f.get('width') and f.get('height')]
    if not frames:
        return None
    # Phone recordings often carry no duration: the last packet says where the video ends
    end = max((_time(p) for p in _probe(path, '-show_entries', 'packet=pts_time').get('packets', [])), default=0)
    lasts = {}
    for frame, after in zip(frames, [_time(f) for f in frames[1:]] + [end]):
        num, _sep, den = (frame.get('sample_aspect_ratio') or '1:1').partition(':')
        sar = int(num) / int(den) if num.isdigit() and den.isdigit() and int(num) and int(den) else 1
        shape = (frame['width'] * sar, frame['height'])
        lasts[shape] = lasts.get(shape, 0) + max(0, after - _time(frame))
    width, height = max(lasts, key=lasts.get)
    streams = out.get('streams') or [{}]
    rotation = next((d['rotation'] for d in streams[0].get('side_data_list', []) if 'rotation' in d), 0)
    # ffmpeg turns the picture upright before our filters see it
    return (height, width) if round(abs(float(rotation))) % 180 == 90 else (width, height)


THREADS = os.environ.get('JABJOB_VIDEO_THREADS', '2')  # leave CPU for the web app (shared server)


def _lift_memory_limit():
    # Odoo workers cap their address space (limit_memory_hard); ffmpeg inherits it and x264 needs
    # more. Lift the soft cap in the child only, to the hard cap the system allows.
    _soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    resource.setrlimit(resource.RLIMIT_AS, (hard, hard))
    os.nice(10)


def _run(cmd, timeout):
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False,
                         stdin=subprocess.DEVNULL, preexec_fn=_lift_memory_limit)  # noqa: PLW1509
    if out.returncode:
        raise RuntimeError(f'ffmpeg failed ({out.returncode}): {(out.stderr or "").strip()[-500:]}')


def transcode(src, workdir):
    """Return (mp4_path, jpg_path, duration) for the video at src."""
    mp4 = os.path.join(workdir, 'out.mp4')
    jpg = os.path.join(workdir, 'thumb.jpg')
    # Even width, height at most 720; keep the phone's portrait/landscape shape. The whole video gets
    # one shape: ffmpeg would otherwise stretch everything to the size of the very first frame. Moments
    # with another shape are cropped to fill it.
    # A steady 30 frames a second: phones stamp frames in milliseconds, which ffmpeg can take for 1000
    # frames a second and fill up with copies. Phones can't play that. Normal (tv) colour range too.
    shape = main_shape(src)
    if shape:
        height = min(MAX_HEIGHT, int(shape[1] / 2) * 2)
        width = max(2, round(shape[0] * height / shape[1] / 2) * 2)
        size = (f"scale='max(2,trunc(iw*sar/2)*2)':ih,setsar=1,"
                f'scale={width}:{height}:force_original_aspect_ratio=increase:out_range=tv,crop={width}:{height}')
    else:
        size = f"scale=-2:'min({MAX_HEIGHT},trunc(ih/2)*2)':out_range=tv"
    scale = f'fps={FPS},{size},format=yuv420p,setsar=1'
    _run(
        ['ffmpeg', '-nostdin', '-v', 'error', '-y', '-i', src, '-vf', scale, '-c:v', 'libx264', '-preset', 'veryfast',
         '-crf', CRF, '-threads', THREADS, '-color_range', 'tv', '-c:a', 'aac', '-b:a', '96k', '-ac', '1',
         '-movflags', '+faststart', mp4],
        timeout=900)
    duration = probe_duration(mp4)
    at = '1' if duration > 2 else '0'
    _run(
        ['ffmpeg', '-nostdin', '-v', 'error', '-y', '-ss', at, '-i', mp4, '-frames:v', '1',
         '-vf', 'scale=480:-2', '-q:v', '4', jpg],
        timeout=120)
    return mp4, jpg, duration


def workdir():
    return tempfile.mkdtemp(prefix='jabjob-video-')
