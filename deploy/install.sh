#!/usr/bin/env bash
# Install or re-configure JabJob on a fresh Ubuntu/Debian server.
#
#   git clone https://github.com/bekobeko1000000/jabjob.git && cd jabjob
#   sudo deploy/install.sh api.jabjobs.com https://app.jabjobs.com you@example.com
#
# Arguments: <api-domain> <app-origin> [letsencrypt-email]. Safe to run again: existing secrets
# in deploy/.env are kept, and only a new database gets a new admin password.
#
# Server already hosting another site on ports 80/443? The script notices, leaves that web
# server alone, runs JabJob on 127.0.0.1:8480 and prints the few lines to add to it.
# Force either way with JABJOB_BEHIND_PROXY=1 or 0 in deploy/.env. Check first (changes
# nothing): sudo deploy/check-server.sh
set -euo pipefail
cd "$(dirname "$0")"
DEPLOY="$PWD"

[ "$(id -u)" = 0 ] || { echo "Run as root (sudo deploy/install.sh ...)"; exit 1; }

# 1. Docker
if ! command -v docker >/dev/null || ! docker compose version >/dev/null 2>&1; then
  echo "==> Installing Docker"
  curl -fsSL https://get.docker.com | sh
fi

# Small servers: add 2 GB of swap so image builds and Odoo don't run out of memory
if [ "$(awk '/MemTotal/{print int($2/1024)}' /proc/meminfo)" -lt 3500 ] && [ "$(awk '/SwapTotal/{print $2}' /proc/meminfo)" = 0 ] && [ ! -e /swapfile ]; then
  echo "==> Adding 2 GB swap"
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

# 2. Settings and secrets (deploy/.env)
rand() { openssl rand -hex 24; }
if [ ! -f .env ]; then
  cp env.example .env
  chmod 600 .env
fi
setenv() {  # setenv KEY VALUE: set only if empty in .env
  local k=$1 v=$2
  if grep -q "^$k=$" .env; then sed -i "s|^$k=$|$k=$v|" .env;
  elif ! grep -q "^$k=" .env; then echo "$k=$v" >> .env; fi
}
[ -n "${1:-}" ] && sed -i "s|^JABJOB_API_DOMAIN=.*|JABJOB_API_DOMAIN=$1|" .env
[ -n "${2:-}" ] && sed -i "s|^JABJOB_APP_ORIGIN=.*|JABJOB_APP_ORIGIN=${2%/}|" .env
[ -n "${3:-}" ] && sed -i "s|^ACME_EMAIL=.*|ACME_EMAIL=$3|" .env
setenv DB_PASSWORD "$(rand)"
setenv S3_SECRET_KEY "$(rand)"
setenv ODOO_MASTER_PASSWORD "$(rand)"

# Another web server (another site) already on port 80/443? Then sit behind it.
. ./lib.sh
if ! grep -q '^JABJOB_BEHIND_PROXY=[01]' .env; then
  sed -i '/^JABJOB_BEHIND_PROXY=/d' .env
  if docker ps --format '{{.Names}}' 2>/dev/null | grep -q '^jabjob-prod-caddy'; then
    echo "JABJOB_BEHIND_PROXY=0" >> .env
  elif port_busy 80 || port_busy 443; then
    p=80; port_busy 80 || p=443
    echo "==> Port $p is already used by $(who_listens $p) (another site)."
    echo "    JabJob will run behind it and leave it untouched."
    echo "JABJOB_BEHIND_PROXY=1" >> .env
  else
    echo "JABJOB_BEHIND_PROXY=0" >> .env
  fi
fi
set -a; . ./.env; set +a
. ./lib.sh   # again: picks the compose files for the mode chosen above
LOCAL="${JABJOB_LOCAL_BIND:-127.0.0.1}:${JABJOB_LOCAL_PORT:-8480}"
if [ "${JABJOB_BEHIND_PROXY:-0}" = 1 ] && port_busy "${JABJOB_LOCAL_PORT:-8480}" \
   && ! docker ps --format '{{.Names}}' | grep -q '^jabjob-prod-caddy'; then
  echo "!! Port ${JABJOB_LOCAL_PORT:-8480} is in use. Set JABJOB_LOCAL_PORT=<free port> in deploy/.env and run again."
  exit 1
fi
: "${JABJOB_API_DOMAIN:?Usage: sudo deploy/install.sh api.jabjobs.com https://app.jabjobs.com you@example.com}"
: "${JABJOB_APP_ORIGIN:?Usage: sudo deploy/install.sh api.jabjobs.com https://app.jabjobs.com you@example.com}"

# 3. Config files generated from .env (not committed)
# Odoo workers: 2 per CPU, at most 6 (each needs ~250 MB); JABJOB_ODOO_WORKERS overrides.
WORKERS=${JABJOB_ODOO_WORKERS:-$(( $(nproc) * 2 > 6 ? 6 : $(nproc) * 2 ))}
sed -e "s|__DB_PASSWORD__|$DB_PASSWORD|" -e "s|__MASTER_PASSWORD__|$ODOO_MASTER_PASSWORD|" \
  -e "s|__WORKERS__|$WORKERS|" odoo.conf.template > odoo.conf
cat > s3.json <<JSON
{"identities": [{"name": "jabjob", "credentials": [{"accessKey": "jabjob", "secretKey": "$S3_SECRET_KEY"}],
  "actions": ["Admin", "Read", "Write", "List", "Tagging"]}]}
JSON
# Hosts this server answers: the API, the web app (unless JABJOB_SERVE_APP=0) and the bare
# domain + www (JABJOB_REDIRECT_DOMAINS, default derived): the landing page (web/site) on the first
# of them; job, invite and all other links there redirect to the app.
APP_HOST=${JABJOB_APP_ORIGIN#*://}; APP_HOST=${APP_HOST%%/*}
SERVE_APP=${JABJOB_SERVE_APP:-1}
if [ -z "${JABJOB_REDIRECT_DOMAINS+x}" ] && [ "${APP_HOST#app.}" != "$APP_HOST" ]; then
  JABJOB_REDIRECT_DOMAINS="${APP_HOST#app.} www.${APP_HOST#app.}"
fi
[ "$SERVE_APP" = 1 ] || JABJOB_REDIRECT_DOMAINS=""
HOSTS="$JABJOB_API_DOMAIN"
if [ "$SERVE_APP" = 1 ]; then HOSTS="$HOSTS $APP_HOST ${JABJOB_REDIRECT_DOMAINS:-}"; fi
if [ "${JABJOB_BEHIND_PROXY:-0}" = 1 ]; then
  addr() { local a=""; for h in "$@"; do a="$a${a:+, }http://$h"; done; echo "$a"; }  # the server's own web server does HTTPS
  # trust the server's own web server for the visitor's address (X-Forwarded-For)
  GLOBAL=$'{\n\tauto_https off\n\tservers {\n\t\ttrusted_proxies static private_ranges\n\t}\n}\n\n'
else
  addr() { local a=""; for h in "$@"; do a="$a${a:+, }$h"; done; echo "$a"; }
  GLOBAL=""
  if [ -n "${ACME_EMAIL:-}" ]; then GLOBAL=$'\temail '"$ACME_EMAIL"$'\n'; fi
  if [ "${JABJOB_LOCAL_CERTS:-0}" = 1 ]; then GLOBAL="$GLOBAL"$'\tlocal_certs\n'; fi   # testing without real DNS
  if [ -n "$GLOBAL" ]; then GLOBAL=$'{\n'"$GLOBAL"$'}\n\n'; fi
fi
SITE=$(addr "$JABJOB_API_DOMAIN")
{
  printf '%s' "$GLOBAL"
  cat <<'CADDY'
# Security headers for every JabJob address
(security) {
	header {
		Strict-Transport-Security "max-age=31536000; includeSubDomains"
		X-Content-Type-Options "nosniff"
		Referrer-Policy "strict-origin-when-cross-origin"
		X-Frame-Options "SAMEORIGIN"
		-Server
	}
}

CADDY
  cat <<CADDY
$SITE {
	import security
	encode gzip

	# Odoo's database manager is off (list_db = False); refuse it here too.
	@dbmanager path /web/database /web/database/*
	handle @dbmanager {
		respond 404
	}

	# Odoo live updates (bus) run on their own port when Odoo uses several workers
	handle /websocket* {
		reverse_proxy odoo:8072
	}

	# The web app on $JABJOB_APP_ORIGIN calls the API and uploads videos here.
	@cors path /api/* /jabjob-videos/*
	header @cors {
		Access-Control-Allow-Origin "$JABJOB_APP_ORIGIN"
		Access-Control-Allow-Credentials "true"
		Access-Control-Allow-Headers "Content-Type, X-JabJob"
		Access-Control-Allow-Methods "GET, POST, PUT, DELETE, OPTIONS"
		Access-Control-Max-Age "86400"
		Vary "Origin"
	}
	@preflight {
		method OPTIONS
		path /api/* /jabjob-videos/*
	}
	handle @preflight {
		respond 204
	}

	# Videos: presigned S3 URLs; the Host header is part of the signature.
	# Only ever a video: a file stored as a web page must not run on this address.
	handle /jabjob-videos/* {
		header X-Content-Type-Options nosniff
		header Content-Security-Policy "default-src 'none'; media-src 'self'; sandbox"
		reverse_proxy storage:8333 {
			header_down -Access-Control-Allow-Origin
			header_down -Access-Control-Allow-Credentials
			header_down -Access-Control-Allow-Methods
			header_down -Access-Control-Allow-Headers
			header_down -Access-Control-Expose-Headers
		}
	}

	# Odoo: JabJob API and the back office
	handle {
		reverse_proxy odoo:8069 {
			header_up X-Forwarded-Proto https
		}
	}
}
CADDY
  if [ "$SERVE_APP" = 1 ]; then
    cat <<CADDY

# The web app (also opened by the Android and iOS app). It reaches the API on its own
# address (/api, /jabjob-videos), so no CORS is needed there.
$(addr "$APP_HOST") {
	import security
	encode gzip
	reverse_proxy web:80 {
		header_up X-Forwarded-Proto https
	}
}
CADDY
    if [ -n "${JABJOB_REDIRECT_DOMAINS:-}" ]; then
      SITE_HOST=${JABJOB_REDIRECT_DOMAINS%% *}
      cat <<CADDY

$(addr $JABJOB_REDIRECT_DOMAINS) {
	import security
	encode gzip

	# Invite links (/?ref=CODE) belong to the app, which remembers who invited the person
	@invite {
		path /
		query ref=*
	}
	handle @invite {
		redir https://$APP_HOST{uri}
	}

	# The landing page
	@site path / /index.html /ar /ar/* /assets/* /robots.txt /sitemap.xml
	handle @site {
		@alias not host $SITE_HOST
		redir @alias https://$SITE_HOST{uri} permanent
		reverse_proxy web:8081
	}

	# Everything else (/j/..., /card/..., /c/..., /privacy) opens in the app
	handle {
		redir https://$APP_HOST{uri} permanent
	}
}
CADDY
    fi
  fi
} > Caddyfile
if [ -f Caddyfile.extra ]; then cat Caddyfile.extra >> Caddyfile; fi
# Readable by the containers (Odoo runs as uid 100), not by other users on the server.
chown 100:101 odoo.conf && chmod 640 odoo.conf
chmod 644 s3.json   # only used inside the private Docker network

# 4. DNS check (HTTPS certificates need the domain to point here)
IP=$(curl -fsS4 https://api.ipify.org 2>/dev/null || true)
for d in $HOSTS; do
  got=$(getent ahostsv4 "$d" | awk 'NR==1{print $1}' || true)
  if [ -n "$IP" ] && [ "$got" != "$IP" ]; then
    echo "!! DNS: $d points to '${got:-nothing}', this server is $IP. Add an A record $d -> $IP."
  fi
done

# 5. Build and start
echo "==> Building and starting (the first build takes a few minutes)"
$COMPOSE up -d --build
# A running Caddy does not notice a rewritten Caddyfile by itself
$COMPOSE exec -T caddy caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile || $COMPOSE restart caddy

echo "==> Waiting for Odoo to finish installing JabJob"
for i in $(seq 1 120); do
  if $COMPOSE exec -T odoo curl -fsS http://localhost:8069/web/health >/dev/null 2>&1; then break; fi
  sleep 5
done

# 6. Replace Odoo's default admin/admin password on a new database
if [ ! -f .admin-password-set ]; then
  ADMIN_PASSWORD=$(openssl rand -base64 18 | tr -d '/+=' | cut -c1-20)
  echo "env.ref('base.user_admin').password = '$ADMIN_PASSWORD'; env.cr.commit()" | \
    $COMPOSE exec -T odoo odoo shell -d jabjob --no-http >/dev/null 2>&1
  touch .admin-password-set
  echo
  echo "   Odoo back office: https://$JABJOB_API_DOMAIN/odoo   user: admin   password: $ADMIN_PASSWORD"
  echo "   (shown once; change it in Odoo after signing in)"
fi

# 7. Nightly backups at 03:00
cat > /etc/cron.d/jabjob-backup <<CRON
0 3 * * * root $DEPLOY/backup.sh >> /var/log/jabjob-backup.log 2>&1
CRON
# Health checks every 5 minutes (restart + alert, see deploy/watchdog.sh)
cat > /etc/cron.d/jabjob-watchdog <<CRON
*/5 * * * * root $DEPLOY/watchdog.sh >> /var/log/jabjob-watchdog.log 2>&1
CRON
if [ "${JABJOB_OTP_DEBUG:-0}" = 1 ]; then
  echo "!! JABJOB_OTP_DEBUG=1 shows every sign-in code on screen. Remove it from deploy/.env for real users."
fi

if [ "${JABJOB_BEHIND_PROXY:-0}" = 1 ]; then
  UP="http://$LOCAL"
  echo
  echo "==> JabJob is running on $UP. Your existing web server must now forward"
  echo "    $HOSTS to it (keep the Host header: video links are signed with it)."
  echo
  echo "    nginx: add /etc/nginx/sites-available/jabjob, link it into sites-enabled, then"
  echo "    nginx -t && systemctl reload nginx && certbot --nginx$(for h in $HOSTS; do printf ' -d %s' "$h"; done)"
  cat <<NGINX
      server {
          listen 80;
          server_name $HOSTS;
          client_max_body_size 300m;          # video uploads
          proxy_request_buffering off;
          proxy_read_timeout 300s;
          location / {
              proxy_pass $UP;
              proxy_set_header Host \$host;
              proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
              proxy_set_header X-Forwarded-Proto https;
          }
      }
NGINX
  echo "    Caddy: add to the Caddyfile, then reload Caddy"
  printf '      %s {\n          reverse_proxy %s\n      }\n' "$(echo $HOSTS | sed 's/ /, /g')" "$LOCAL"
  echo "    If that web server runs inside Docker, it can't reach 127.0.0.1 on the host: set"
  echo "    JABJOB_LOCAL_BIND=172.17.0.1 in deploy/.env, run this script again, and forward to"
  echo "    http://172.17.0.1:${JABJOB_LOCAL_PORT:-8480}."
fi
echo
echo "==> JabJob app: $JABJOB_APP_ORIGIN$([ "$SERVE_APP" = 1 ] || echo ' (hosted elsewhere)')"
echo "    API and Odoo back office: https://$JABJOB_API_DOMAIN/odoo"
[ -z "${JABJOB_OTP_TEST_PHONES:-}" ] && \
  echo "   No SMS gateway yet: add your test phone numbers to JABJOB_OTP_TEST_PHONES in deploy/.env and run this script again."
exit 0
