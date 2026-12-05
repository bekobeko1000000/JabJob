#!/usr/bin/env bash
# Deploy the latest code: pull, rebuild, upgrade the Odoo module, restart.
#   sudo deploy/update.sh [branch]
set -euo pipefail
cd "$(dirname "$0")"
COMPOSE="docker compose -f $PWD/docker-compose.prod.yml --env-file $PWD/.env"
git -C .. fetch origin
git -C .. checkout "${1:-$(git -C .. rev-parse --abbrev-ref HEAD)}"
git -C .. pull --ff-only
./backup.sh
$COMPOSE build
$COMPOSE stop odoo
$COMPOSE run --rm odoo odoo -d jabjob -u jabjob --stop-after-init --no-http
$COMPOSE up -d
echo "Updated to $(git -C .. log --oneline -1)"
