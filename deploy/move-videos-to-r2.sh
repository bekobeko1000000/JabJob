#!/usr/bin/env bash
# Move JabJob's videos off this server to Cloudflare R2, served through the Worker in cdn/.
#
#   sudo deploy/move-videos-to-r2.sh          set up R2 + the media Worker, copy every video,
#                                             switch the app over, copy again (safe to re-run)
#   sudo deploy/move-videos-to-r2.sh check    show what is where, change nothing
#   sudo deploy/move-videos-to-r2.sh back     undo: copy R2 back to this server and switch back
#   sudo deploy/move-videos-to-r2.sh domain media.jabjobs.com
#                                             serve videos from your own address (needs the
#                                             jabjobs.com DNS on Cloudflare); adds edge caching
#
# Needs these four lines in deploy/.env first (README "Videos on Cloudflare R2"):
#   CLOUDFLARE_ACCOUNT_ID=     Cloudflare dashboard > R2 > Account ID (right-hand side)
#   CLOUDFLARE_API_TOKEN=      My Profile > API Tokens > "Edit Cloudflare Workers" template
#   R2_ACCESS_KEY_ID=          R2 > Manage API tokens > Create (Object Read & Write)
#   R2_SECRET_ACCESS_KEY=      shown once with the key above
# The videos on this server are not deleted; the old store keeps running until you remove it.
set -euo pipefail
cd "$(dirname "$0")"
DEPLOY="$PWD"; ROOT="$(dirname "$DEPLOY")"; . ./lib.sh
[ -f .env ] || { echo "deploy/.env is missing. Run deploy/install.sh first."; exit 1; }
set -a; . ./.env; set +a
MODE=${1:-move}
BUCKET=${R2_BUCKET:-jabjob-videos}
NET=jabjob-prod_default

need() {
  local missing=()
  for v in CLOUDFLARE_ACCOUNT_ID CLOUDFLARE_API_TOKEN R2_ACCESS_KEY_ID R2_SECRET_ACCESS_KEY; do
    [ -n "${!v:-}" ] || missing+=("$v")
  done
  if [ ${#missing[@]} -gt 0 ]; then
    echo "Add these to deploy/.env first: ${missing[*]}  (README \"Videos on Cloudflare R2\")"; exit 1
  fi
}

# set_env NAME VALUE: add or replace one line in deploy/.env
set_env() {
  local tmp; tmp=$(mktemp)
  grep -v "^$1=" .env > "$tmp" || true
  echo "$1=$2" >> "$tmp"
  cat "$tmp" > .env; rm -f "$tmp"
}

R2_ENDPOINT() { echo "https://${CLOUDFLARE_ACCOUNT_ID}.r2.cloudflarestorage.com"; }

wrangler() {
  docker run --rm -i -v "$ROOT/cdn:/w" -w /w \
    -e CLOUDFLARE_API_TOKEN -e CLOUDFLARE_ACCOUNT_ID -e WRANGLER_SEND_METRICS=false \
    node:22-slim npx -y wrangler@4 "$@"
}

# rclone with two remotes: "here" (SeaweedFS in the compose network) and "r2"
rc() {
  docker run --rm --network "$NET" \
    -e RCLONE_CONFIG_HERE_TYPE=s3 -e RCLONE_CONFIG_HERE_PROVIDER=SeaweedFS \
    -e RCLONE_CONFIG_HERE_ENDPOINT=http://storage:8333 -e RCLONE_CONFIG_HERE_ACCESS_KEY_ID=jabjob \
    -e RCLONE_CONFIG_HERE_SECRET_ACCESS_KEY="$S3_SECRET_KEY" \
    -e RCLONE_CONFIG_R2_TYPE=s3 -e RCLONE_CONFIG_R2_PROVIDER=Cloudflare \
    -e RCLONE_CONFIG_R2_ENDPOINT="$(R2_ENDPOINT)" -e RCLONE_CONFIG_R2_ACCESS_KEY_ID="$R2_ACCESS_KEY_ID" \
    -e RCLONE_CONFIG_R2_SECRET_ACCESS_KEY="$R2_SECRET_ACCESS_KEY" -e RCLONE_CONFIG_R2_NO_CHECK_BUCKET=true \
    rclone/rclone:1 "$@"
}

case "$MODE" in
check)
  need
  echo "On this server:"; rc size "here:jabjob-videos" || true
  echo "On R2:";          rc size "r2:$BUCKET" || true
  echo "App reads videos from: ${JABJOB_S3_ENDPOINT:-this server (SeaweedFS)}"
  echo "Videos are played from: ${JABJOB_MEDIA_URL:-the same place}"
  ;;

move)
  need
  echo "1/6 Creating the R2 bucket $BUCKET (fine if it exists)..."
  wrangler r2 bucket create "$BUCKET" 2>&1 | grep -v "^$" | tail -2 || true
  echo "2/6 Letting the app upload to it (CORS), and a bucket for nightly backups..."
  wrangler r2 bucket cors set "$BUCKET" --file r2-cors.json --force | tail -1
  if [ -z "${BACKUP_S3_BUCKET:-}" ]; then
    wrangler r2 bucket create jabjob-backups 2>&1 | grep -v "^$" | tail -1 || true
    set_env BACKUP_S3_BUCKET jabjob-backups
    set_env BACKUP_S3_PROVIDER Cloudflare
    set_env BACKUP_S3_ENDPOINT "$(R2_ENDPOINT)"
    set_env BACKUP_S3_ACCESS_KEY "$R2_ACCESS_KEY_ID"
    set_env BACKUP_S3_SECRET_KEY "$R2_SECRET_ACCESS_KEY"
    echo "   Nightly backups now also go to R2 bucket jabjob-backups (30 days)."
  fi
  echo "3/6 Publishing the media Worker that plays the videos..."
  [ -n "${JABJOB_MEDIA_KEY:-}" ] || { JABJOB_MEDIA_KEY=$(openssl rand -hex 32); set_env JABJOB_MEDIA_KEY "$JABJOB_MEDIA_KEY"; }
  out=$(wrangler deploy 2>&1) || { echo "$out"; echo "Worker deploy failed (see above)."; exit 1; }
  url=$(echo "$out" | grep -Eo 'https://[a-zA-Z0-9.-]+\.workers\.dev' | head -1)
  [ -n "$url" ] || url=${JABJOB_MEDIA_URL:-}
  if [ -z "$url" ]; then
    echo "$out"; echo "Could not read the Worker address. Open Cloudflare > Workers & Pages once (it asks for a"
    echo "workers.dev name), then run this again."; exit 1
  fi
  printf '%s' "$JABJOB_MEDIA_KEY" | wrangler secret put MEDIA_KEY >/dev/null
  echo "   Worker: $url"
  echo "4/6 Copying videos to R2 (first pass, the app keeps working)..."
  rc copy "here:jabjob-videos" "r2:$BUCKET" --transfers 8 --stats-one-line --stats 30s
  echo "5/6 Switching the app to R2..."
  set_env JABJOB_S3_ENDPOINT "$(R2_ENDPOINT)"
  set_env JABJOB_S3_PUBLIC_URL "$(R2_ENDPOINT)"
  set_env JABJOB_S3_REGION auto
  set_env JABJOB_S3_BUCKET "$BUCKET"
  set_env JABJOB_S3_ACCESS_KEY "$R2_ACCESS_KEY_ID"
  set_env JABJOB_S3_SECRET_KEY "$R2_SECRET_ACCESS_KEY"
  set_env JABJOB_MEDIA_URL "$url"
  $COMPOSE up -d odoo
  echo "6/6 Copying anything uploaded during the switch..."
  rc copy "here:jabjob-videos" "r2:$BUCKET" --transfers 8 --stats-one-line --stats 30s
  echo
  echo "Done. On this server: $(rc size here:jabjob-videos --json 2>/dev/null | grep -o '"count":[0-9]*')"
  echo "      On R2:          $(rc size "r2:$BUCKET" --json 2>/dev/null | grep -o '"count":[0-9]*')"
  echo "Open the app and play a Vesume. To undo: sudo deploy/move-videos-to-r2.sh back"
  ;;

domain)
  need
  DOMAIN=${2:-media.jabjobs.com}
  [ -n "${JABJOB_MEDIA_KEY:-}" ] || { echo "Run sudo deploy/move-videos-to-r2.sh first."; exit 1; }
  echo "Publishing the media Worker on https://$DOMAIN ..."
  out=$(wrangler deploy --domain "$DOMAIN" 2>&1) || { echo "$out"
    echo "Failed. Is jabjobs.com active in Cloudflare (DNS moved there), and does the API token allow"
    echo "Zone > Workers Routes: Edit for it? (\"Edit Cloudflare Workers\" template, All zones)"; exit 1; }
  for i in 1 2 3 4 5 6 7 8 9 10 11 12; do
    curl -fsS -m 10 "https://$DOMAIN/health" >/dev/null 2>&1 && break
    echo "   waiting for the certificate ($i/12)..."; sleep 20
  done
  curl -fsS -m 10 "https://$DOMAIN/health" >/dev/null || { echo "https://$DOMAIN does not answer yet. Try again in a few minutes."; exit 1; }
  set_env JABJOB_MEDIA_URL "https://$DOMAIN"
  $COMPOSE up -d odoo
  echo "Videos now play from https://$DOMAIN (cached at Cloudflare's edge)."
  echo "Also set the GitHub variable JABJOB_MEDIA_URL to https://$DOMAIN for the uptime check."
  ;;

back)
  need
  echo "Copying videos uploaded to R2 back to this server..."
  rc copy "r2:$BUCKET" "here:jabjob-videos" --transfers 8 --stats-one-line --stats 30s
  for v in JABJOB_S3_ENDPOINT JABJOB_S3_PUBLIC_URL JABJOB_S3_REGION JABJOB_S3_BUCKET JABJOB_S3_ACCESS_KEY \
           JABJOB_S3_SECRET_KEY JABJOB_MEDIA_URL; do
    sed -i "/^$v=/d" .env
  done
  $COMPOSE up -d odoo
  echo "Back on this server's video store. R2 still has its copy."
  ;;

*) echo "Usage: $0 [move|check|back|domain <host>]"; exit 1 ;;
esac
