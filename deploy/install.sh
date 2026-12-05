#!/usr/bin/env bash
# Install or re-configure JabJob on a fresh Ubuntu/Debian server.
#
#   git clone https://github.com/bekobeko1000000/jabjob.git && cd jabjob
#   sudo deploy/install.sh api.jabjobs.com https://app.jabjobs.com you@example.com
#
# Arguments: <api-domain> <app-origin> [letsencrypt-email]. Safe to run again: existing secrets
# in deploy/.env are kept, and only a new database gets a new admin password.
set -euo pipefail
cd "$(dirname "$0")"
DEPLOY="$PWD"
COMPOSE="docker compose -f $DEPLOY/docker-compose.prod.yml --env-file $DEPLOY/.env"

[ "$(id -u)" = 0 ] || { echo "Run as root (sudo deploy/install.sh ...)"; exit 1; }

# 1. Docker
if ! command -v docker >/dev/null || ! docker compose version >/dev/null 2>&1; then
  echo "==> Installing Docker"
  curl -fsSL https://get.docker.com | sh
fi

# Small servers: add 2 GB of swap so image builds and Odoo don't run out of memory
if [ "$(awk '/MemTotal/{print int($2/1024)}' /proc/meminfo)" -lt 3500 ] && [ "$(awk '/SwapTotal/{print $2}' /proc/meminfo)" = 0 ]; then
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
set -a; . ./.env; set +a
: "${JABJOB_API_DOMAIN:?Usage: sudo deploy/install.sh api.jabjobs.com https://app.jabjobs.com you@example.com}"
: "${JABJOB_APP_ORIGIN:?Usage: sudo deploy/install.sh api.jabjobs.com https://app.jabjobs.com you@example.com}"

# 3. Config files generated from .env (not committed)
sed -e "s|__DB_PASSWORD__|$DB_PASSWORD|" -e "s|__MASTER_PASSWORD__|$ODOO_MASTER_PASSWORD|" \
  odoo.conf.template > odoo.conf
cat > s3.json <<JSON
{"identities": [{"name": "jabjob", "credentials": [{"accessKey": "jabjob", "secretKey": "$S3_SECRET_KEY"}],
  "actions": ["Admin", "Read", "Write", "List", "Tagging"]}]}
JSON
{
  [ -n "${ACME_EMAIL:-}" ] && printf '{\n\temail %s\n}\n\n' "$ACME_EMAIL"
  cat <<CADDY
$JABJOB_API_DOMAIN {
	encode gzip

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
	handle /jabjob-videos/* {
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
} > Caddyfile
# Readable by the containers (Odoo runs as uid 100), not by other users on the server.
chown 100:101 odoo.conf && chmod 640 odoo.conf
chmod 644 s3.json   # only used inside the private Docker network

# 4. DNS check (HTTPS certificates need the domain to point here)
IP=$(curl -fsS4 https://api.ipify.org 2>/dev/null || true)
for d in $JABJOB_API_DOMAIN; do
  got=$(getent ahostsv4 "$d" | awk 'NR==1{print $1}' || true)
  if [ -n "$IP" ] && [ "$got" != "$IP" ]; then
    echo "!! DNS: $d points to '${got:-nothing}', this server is $IP. Add an A record $d -> $IP."
  fi
done

# 5. Build and start
echo "==> Building and starting (the first build takes a few minutes)"
$COMPOSE up -d --build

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

echo
echo "==> JabJob API is running at https://$JABJOB_API_DOMAIN (app: $JABJOB_APP_ORIGIN)"
[ -z "${JABJOB_OTP_TEST_PHONES:-}" ] && \
  echo "   No SMS gateway yet: add your test phone numbers to JABJOB_OTP_TEST_PHONES in deploy/.env and run this script again."
exit 0
