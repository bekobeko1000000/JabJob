#!/bin/bash
# Run the Odoo module tests inside the compose stack (db must be up).
# Uses a throwaway database jabjob_test. Usage: scripts/runtests.sh [test-tags]
set -e
cd "$(dirname "$0")/.."
docker compose exec -T db dropdb -U odoo --if-exists jabjob_test
docker compose run --rm --no-deps odoo odoo -d jabjob_test -i jabjob \
  --db-filter "^jabjob_test$" --test-tags "${1:-/jabjob}" --stop-after-init --http-port=8070
