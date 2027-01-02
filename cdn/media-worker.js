// JabJob media CDN: a Cloudflare Worker in front of the R2 bucket that holds the videos.
//
// Odoo (addons/jabjob/services/storage.py, media_link) hands the app links like
//   https://<this worker>/<key>?exp=<unix time>&sig=<hex HMAC-SHA256 of "<key>:<exp>">
// signed with MEDIA_KEY (a Worker secret, the same value as JABJOB_MEDIA_KEY on the server).
// The Worker checks the link and streams the video or thumbnail from R2 at Cloudflare's edge,
// with Range support so phones can seek. Videos stay private: no valid link, no video.
// On a custom domain (e.g. media.jabjobs.com) it also caches at the edge; on *.workers.dev the
// cache is skipped by Cloudflare and every request reads R2 (still at the edge, no egress fees).
//
// Deploy: deploy/move-videos-to-r2.sh (or `npx wrangler deploy` in this folder).

const EDGE_CACHE_SECONDS = 6 * 3600; // keep short: deleted videos must disappear (PDPL)

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (url.pathname === '/health') return new Response('ok');
    if (request.method === 'OPTIONS') return new Response(null, { status: 204, headers: cors(request, env) });
    if (request.method !== 'GET' && request.method !== 'HEAD') return text('Method not allowed', 405, request, env);

    const key = decodeURIComponent(url.pathname.slice(1));
    const exp = Number(url.searchParams.get('exp') || 0);
    const sig = url.searchParams.get('sig') || '';
    if (!key || !env.MEDIA_KEY) return text('Not found', 404, request, env);
    if (!exp || exp < Date.now() / 1000) return text('Link expired', 403, request, env);
    if (!(await validSignature(env.MEDIA_KEY, `${key}:${exp}`, sig))) return text('Bad link', 403, request, env);

    // The cache key is the object, not the signed link (links change every hour).
    const cacheUrl = `${url.origin}/${url.pathname.slice(1)}`;
    const cache = caches.default;
    const range = request.headers.get('range');
    if (request.method === 'GET') {
      const hit = await cache.match(new Request(cacheUrl, { headers: range ? { range } : {} }));
      if (hit) return withCors(hit, request, env);
    }

    if (request.method === 'HEAD') {
      const head = await env.VIDEOS.head(key);
      if (!head) return text('Not found', 404, request, env);
      return new Response(null, { headers: objectHeaders(head, request, env, head.size) });
    }

    const obj = await env.VIDEOS.get(key, range ? { range: request.headers } : {});
    if (!obj) return text('Not found', 404, request, env);
    const headers = objectHeaders(obj, request, env);
    if (range && obj.range) {
      const { offset, length } = resolveRange(obj.range, obj.size);
      headers.set('Content-Range', `bytes ${offset}-${offset + length - 1}/${obj.size}`);
      headers.set('Content-Length', String(length));
      // Fill the edge cache with the whole file in the background, so the next viewer is fast.
      ctx.waitUntil(fillCache(env, cache, cacheUrl, key));
      return new Response(obj.body, { status: 206, headers });
    }
    headers.set('Content-Length', String(obj.size));
    const [toCache, toClient] = obj.body.tee();
    ctx.waitUntil(cache.put(cacheUrl, new Response(toCache, { headers: cacheHeaders(headers) })).catch(() => {}));
    return new Response(toClient, { headers });
  },
};

function resolveRange(r, size) {
  if ('suffix' in r && r.suffix !== undefined) return { offset: size - r.suffix, length: r.suffix };
  const offset = r.offset || 0;
  const length = r.length !== undefined ? r.length : size - offset;
  return { offset, length };
}

async function fillCache(env, cache, cacheUrl, key) {
  try {
    if (await cache.match(cacheUrl)) return;
    const full = await env.VIDEOS.get(key);
    if (!full) return;
    const h = new Headers();
    full.writeHttpMetadata(h);
    h.set('Content-Length', String(full.size));
    h.set('ETag', full.httpEtag);
    await cache.put(cacheUrl, new Response(full.body, { headers: cacheHeaders(h) }));
  } catch (e) { /* cache is best effort */ }
}

function cacheHeaders(h) {
  const out = new Headers(h);
  for (const k of ['access-control-allow-origin', 'vary']) out.delete(k);
  out.set('Cache-Control', `public, max-age=${EDGE_CACHE_SECONDS}`);
  return out;
}

function objectHeaders(obj, request, env, size) {
  const h = new Headers();
  obj.writeHttpMetadata(h);
  h.set('ETag', obj.httpEtag);
  h.set('Accept-Ranges', 'bytes');
  // Only ever a video: a file stored as a web page must not run on this address.
  h.set('X-Content-Type-Options', 'nosniff');
  h.set('Content-Security-Policy', "default-src 'none'; media-src 'self'; sandbox");
  if (size !== undefined) h.set('Content-Length', String(size));
  // The phone may keep it until the link expires; the edge copy is managed above.
  h.set('Cache-Control', 'private, max-age=3600');
  for (const [k, v] of Object.entries(corsObject(request, env))) h.set(k, v);
  return h;
}

function withCors(res, request, env) {
  const out = new Response(res.body, res);
  out.headers.set('Cache-Control', 'private, max-age=3600');
  for (const [k, v] of Object.entries(corsObject(request, env))) out.headers.set(k, v);
  return out;
}

function corsObject(request, env) {
  const origin = request.headers.get('origin');
  const allowed = (env.ALLOWED_ORIGINS || '').split(',').map((s) => s.trim()).filter(Boolean);
  if (!origin || !(allowed.includes(origin) || allowed.includes('*'))) return {};
  return {
    'Access-Control-Allow-Origin': origin,
    'Access-Control-Allow-Methods': 'GET, HEAD, OPTIONS',
    'Access-Control-Allow-Headers': 'Range',
    'Access-Control-Expose-Headers': 'Content-Length, Content-Range, Accept-Ranges, ETag',
    'Access-Control-Max-Age': '86400',
    Vary: 'Origin',
  };
}

function cors(request, env) {
  return new Headers(corsObject(request, env));
}

function text(body, status, request, env) {
  return new Response(body, { status, headers: { 'Content-Type': 'text/plain', ...corsObject(request, env) } });
}

async function validSignature(secret, message, sig) {
  if (!/^[0-9a-f]{64}$/.test(sig)) return false;
  const key = await crypto.subtle.importKey('raw', new TextEncoder().encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['verify']);
  const bytes = new Uint8Array(sig.match(/../g).map((b) => parseInt(b, 16)));
  // crypto.subtle.verify compares in constant time
  return crypto.subtle.verify('HMAC', key, bytes, new TextEncoder().encode(message));
}
