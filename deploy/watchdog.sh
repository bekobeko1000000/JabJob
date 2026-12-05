#!/usr/bin/env bash
# Every 5 minutes (cron set by install.sh): check the app, the API and disk space. If Odoo or
# the web app stops answering, restart it; send an alert when JABJOB_ALERT_URL is set
# (e.g. https://ntfy.sh/<your-secret-topic>: install the ntfy app and subscribe to that topic).
set -uo pipefail
cd "$(dirname "$0")"
DEPLOY="$PWD"; . ./lib.sh
set -a; . ./.env; set +a
STATE=/var/lib/jabjob-watchdog; mkdir -p "$STATE"
alert() {
  echo "$(date) $1"
  [ -n "${JABJOB_ALERT_URL:-}" ] && curl -fsS -m 10 -H "Title: JabJob server" -d "$1" "$JABJOB_ALERT_URL" >/dev/null 2>&1
  return 0
}
check() {  # check <name> <command...>: restart <name> after 2 failed checks in a row
  local name=$1; shift
  if "$@" >/dev/null 2>&1; then
    [ -f "$STATE/$name" ] && alert "$name is answering again."
    rm -f "$STATE/$name"
    return
  fi
  local n=$(( $(cat "$STATE/$name" 2>/dev/null || echo 0) + 1 )); echo $n > "$STATE/$name"
  if [ "$n" = 2 ]; then
    $COMPOSE restart "$name" >/dev/null 2>&1
    alert "$name stopped answering; restarted it."
  elif [ "$n" -ge 4 ] && [ $(( n % 12 )) = 4 ]; then
    alert "$name is still down after a restart. Check: docker logs --tail 50 jabjob-prod-$name-1"
  fi
}
check odoo $COMPOSE exec -T odoo curl -fsS -m 10 http://localhost:8069/web/health
check web $COMPOSE exec -T web wget -q -T 10 -O /dev/null http://localhost/
used=$(df --output=pcent / | tail -1 | tr -dc 0-9)
if [ "$used" -ge 85 ] && [ ! -f "$STATE/disk" ]; then alert "Disk is ${used}% full."; touch "$STATE/disk"; fi
[ "$used" -lt 80 ] && rm -f "$STATE/disk"
exit 0
