#!/usr/bin/env bash
# Fill the app with demo data, or take it away again.
#   sudo deploy/demo-data.sh load [your phone]   e.g. sudo deploy/demo-data.sh load 01020036611
#   sudo deploy/demo-data.sh remove
# With a phone, that account also gets demo jobs in its company and demo applications as a
# candidate. Demo accounts never receive WhatsApp, SMS, push or email.
set -euo pipefail
cd "$(dirname "$0")"
DEPLOY="$PWD"; . ./lib.sh
case "${1:-}" in
  load)
    PHONE="${2:-}"
    [[ "$PHONE" =~ ^[0-9+\ ]*$ ]] || { echo "The phone may only have digits, + and spaces."; exit 1; }
    CODE="print(env['jabjob.demo'].action_load(phone='$PHONE' or None)); env.cr.commit()" ;;
  remove)
    CODE="print(env['jabjob.demo'].action_remove()); env.cr.commit()" ;;
  *)
    echo "Usage: sudo deploy/demo-data.sh load [your phone]  |  sudo deploy/demo-data.sh remove"; exit 1 ;;
esac
echo "$CODE" | $COMPOSE run --rm -T odoo odoo shell -d jabjob --no-http --log-level=warn
