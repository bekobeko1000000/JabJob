"""Video storage.

Two backends:

* ``s3``: any S3-compatible object store (AWS S3, Cloudflare R2, MinIO...).
  The browser uploads straight to the bucket with a presigned PUT URL and
  plays videos from presigned GET URLs, so video bytes never pass through
  Odoo. Put a CDN in front of the bucket in production.
* ``local``: bytes are kept as Odoo attachments. Development only.

Settings come from environment variables first, then system parameters:

=====================  ==============================  =======================
Env var                System parameter                Meaning
=====================  ==============================  =======================
JABJOB_STORAGE         jabjob.storage                  ``s3`` or ``local``
JABJOB_S3_ENDPOINT     jabjob.s3_endpoint              URL Odoo uses (internal)
JABJOB_S3_PUBLIC_URL   jabjob.s3_public_url            URL browsers use, or ``same-origin``
JABJOB_S3_BUCKET       jabjob.s3_bucket
JABJOB_S3_REGION       jabjob.s3_region                default us-east-1
JABJOB_S3_ACCESS_KEY   jabjob.s3_access_key
JABJOB_S3_SECRET_KEY   jabjob.s3_secret_key
JABJOB_MEDIA_URL       jabjob.media_url                CDN that serves videos (cdn/media-worker.js)
JABJOB_MEDIA_KEY       jabjob.media_key                secret shared with that CDN for signed links
=====================  ==============================  =======================

With Cloudflare R2 (deploy/move-videos-to-r2.sh sets this up): the app uploads
straight to R2 with presigned PUT URLs, and plays videos from the Cloudflare
Worker in cdn/, which checks a signed, expiring link (JABJOB_MEDIA_KEY) and
serves from the bucket at Cloudflare's edge. Videos stay private: no link, no video.

Presigning uses AWS Signature Version 4 implemented with the standard
library, so the Odoo image needs no extra Python packages.
"""
import datetime
import hashlib
import hmac
import os
import urllib.error
import urllib.parse
import urllib.request

UPLOAD_TTL = 15 * 60
PLAY_TTL = 60 * 60


def _setting(env, name, default=None):
    value = os.environ.get('JABJOB_' + name.upper())
    if value:
        return value
    return env['ir.config_parameter'].sudo().get_param('jabjob.' + name, default)


def backend(env):
    return _setting(env, 'storage', 'local')


def _config(env, public=False):
    endpoint = _setting(env, 's3_endpoint')
    if public:
        public_url = _setting(env, 's3_public_url')
        if public_url == 'same-origin':
            # The web front end proxies /<bucket>/ to the store (see web/nginx.conf),
            # so browsers and the mobile app reach videos on the address they used.
            public_url = _request_origin() or endpoint
        endpoint = public_url or endpoint
    cfg = {
        'endpoint': (endpoint or '').rstrip('/'),
        'bucket': _setting(env, 's3_bucket', 'jabjob-videos'),
        'region': _setting(env, 's3_region', 'us-east-1'),
        'access_key': _setting(env, 's3_access_key'),
        'secret_key': _setting(env, 's3_secret_key'),
    }
    if not (cfg['endpoint'] and cfg['access_key'] and cfg['secret_key']):
        raise RuntimeError('Object storage is not configured (JABJOB_S3_* settings).')
    return cfg


def _request_origin():
    try:
        from odoo.http import request
        return request.httprequest.host_url.rstrip('/') if request else None
    except RuntimeError:
        return None


def _sign(key, msg):
    return hmac.new(key, msg.encode('utf-8'), hashlib.sha256).digest()


def presign_url(method, endpoint, bucket, key, region, access_key, secret_key, expires,
                now=None, extra_query=None):
    """Return a SigV4 presigned URL for a path-style S3 request."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    amz_date = now.strftime('%Y%m%dT%H%M%SZ')
    datestamp = now.strftime('%Y%m%d')
    parsed = urllib.parse.urlparse(endpoint)
    host = parsed.netloc
    base_path = parsed.path.rstrip('/')
    # path style (/bucket/key) for MinIO and most S3-compatible stores;
    # pass an empty bucket for virtual-hosted style (bucket in the host name)
    canonical_uri = base_path + (f'/{bucket}' if bucket else '') + '/' + urllib.parse.quote(key, safe='/~')
    scope = f'{datestamp}/{region}/s3/aws4_request'
    query = {
        'X-Amz-Algorithm': 'AWS4-HMAC-SHA256',
        'X-Amz-Credential': f'{access_key}/{scope}',
        'X-Amz-Date': amz_date,
        'X-Amz-Expires': str(expires),
        'X-Amz-SignedHeaders': 'host',
    }
    query.update(extra_query or {})
    canonical_query = '&'.join(
        f"{urllib.parse.quote(k, safe='~')}={urllib.parse.quote(str(v), safe='~')}"
        for k, v in sorted(query.items()))
    canonical_request = '\n'.join([
        method, canonical_uri, canonical_query, f'host:{host}\n', 'host', 'UNSIGNED-PAYLOAD'])
    string_to_sign = '\n'.join([
        'AWS4-HMAC-SHA256', amz_date, scope,
        hashlib.sha256(canonical_request.encode('utf-8')).hexdigest()])
    k_date = _sign(('AWS4' + secret_key).encode('utf-8'), datestamp)
    k_region = _sign(k_date, region)
    k_service = _sign(k_region, 's3')
    k_signing = _sign(k_service, 'aws4_request')
    signature = hmac.new(k_signing, string_to_sign.encode('utf-8'), hashlib.sha256).hexdigest()
    return f'{parsed.scheme}://{host}{canonical_uri}?{canonical_query}&X-Amz-Signature={signature}'


def media_link(base, secret, key, now=None, ttl=PLAY_TTL):
    """Signed link to the media CDN: valid PLAY_TTL to 2 x PLAY_TTL seconds. The expiry is
    rounded up to the hour, so a video keeps the same address for an hour and phones cache it."""
    now = int(now if now is not None else datetime.datetime.now(datetime.timezone.utc).timestamp())
    exp = (now // ttl + 2) * ttl
    sig = hmac.new(secret.encode('utf-8'), f'{key}:{exp}'.encode('utf-8'), hashlib.sha256).hexdigest()
    return f"{base.rstrip('/')}/{urllib.parse.quote(key, safe='/~')}?exp={exp}&sig={sig}"


def presign(env, method, key, content_type=None, public=True):
    """Presigned URL for the browser (public endpoint)."""
    if method == 'GET' and public:
        base, secret = _setting(env, 'media_url'), _setting(env, 'media_key')
        if base and secret:
            return media_link(base, secret, key)
    cfg = _config(env, public=public)
    ttl = UPLOAD_TTL if method == 'PUT' else PLAY_TTL
    return presign_url(method, cfg['endpoint'], cfg['bucket'], key, cfg['region'],
                       cfg['access_key'], cfg['secret_key'], ttl)


def fetch(env, key, max_bytes=50 * 1024 * 1024):
    """Download a video server-side (internal endpoint), e.g. for speech to text."""
    cfg = _config(env, public=False)
    url = presign_url('GET', cfg['endpoint'], cfg['bucket'], key, cfg['region'],
                      cfg['access_key'], cfg['secret_key'], 300)
    with urllib.request.urlopen(url, timeout=60) as resp:  # noqa: S310 - our own storage endpoint
        return resp.read(max_bytes)


def size_of(env, key):
    """Size in bytes of a stored file, 0 when there is none."""
    cfg = _config(env, public=False)
    url = presign_url('HEAD', cfg['endpoint'], cfg['bucket'], key, cfg['region'],
                      cfg['access_key'], cfg['secret_key'], 300)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method='HEAD'), timeout=15) as resp:  # noqa: S310
            return int(resp.headers.get('Content-Length') or 0)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return 0
        raise


def delete(env, key):
    cfg = _config(env, public=False)
    url = presign_url('DELETE', cfg['endpoint'], cfg['bucket'], key, cfg['region'],
                      cfg['access_key'], cfg['secret_key'], 300)
    req = urllib.request.Request(url, method='DELETE')
    with urllib.request.urlopen(req, timeout=30):  # noqa: S310
        return True


def download_to(env, key, path):
    """Download an object to a local file (no size cap), e.g. for compressing a video."""
    cfg = _config(env, public=False)
    url = presign_url('GET', cfg['endpoint'], cfg['bucket'], key, cfg['region'],
                      cfg['access_key'], cfg['secret_key'], 600)
    with urllib.request.urlopen(url, timeout=120) as resp, open(path, 'wb') as out:  # noqa: S310
        while True:
            chunk = resp.read(1024 * 1024)
            if not chunk:
                break
            out.write(chunk)


def upload_from(env, key, path, content_type):
    """Upload a local file to object storage."""
    cfg = _config(env, public=False)
    url = presign_url('PUT', cfg['endpoint'], cfg['bucket'], key, cfg['region'],
                      cfg['access_key'], cfg['secret_key'], 600)
    with open(path, 'rb') as data:
        req = urllib.request.Request(url, data=data, method='PUT', headers={
            'Content-Type': content_type, 'Content-Length': str(os.path.getsize(path))})
        with urllib.request.urlopen(req, timeout=300):  # noqa: S310
            return True
