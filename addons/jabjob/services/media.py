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
    # Even width, height at most 720; keep the phone's portrait/landscape shape.
    # A steady 30 frames a second: phones stamp frames in milliseconds, which ffmpeg can take for 1000
    # frames a second and fill up with copies. Phones can't play that. Normal (tv) colour range too.
    scale = f"fps={FPS},scale=-2:'min({MAX_HEIGHT},trunc(ih/2)*2)':out_range=tv,format=yuv420p,setsar=1"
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
