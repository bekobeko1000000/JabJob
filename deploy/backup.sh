#!/usr/bin/env bash
# Back up the database and the videos to /var/backups/jabjob (kept 7 days).
# Copy that folder off the server too (e.g. rclone to S3, R2 or Google Drive).
set -euo pipefail
cd "$(dirname "$0")"
COMPOSE="docker compose -f $PWD/docker-compose.prod.yml --env-file $PWD/.env"
DEST=${BACKUP_DIR:-/var/backups/jabjob}
STAMP=$(date +%Y%m%d-%H%M)
mkdir -p "$DEST"
$COMPOSE exec -T db pg_dump -U odoo -Fc jabjob > "$DEST/db-$STAMP.dump"
$COMPOSE exec -T odoo tar -C /var/lib/odoo -czf - . > "$DEST/odoo-files-$STAMP.tgz"
$COMPOSE exec -T storage tar -C /data -czf - . > "$DEST/videos-$STAMP.tgz"
find "$DEST" -type f -mtime +7 -delete
echo "$(date) backup ok: $(du -sh "$DEST" | cut -f1)"
