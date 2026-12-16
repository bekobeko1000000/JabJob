#!/usr/bin/env bash
# Back up the database, Odoo's files and the videos to /var/backups/jabjob (kept 7 days),
# then copy them off the server when BACKUP_S3_* is set in deploy/.env (kept 30 days there).
# Videos on Cloudflare R2 (deploy/move-videos-to-r2.sh) are not tarred here; with BACKUP_S3_*
# set they are mirrored to the backup bucket instead (deleted ones kept 30 days).
# Runs nightly at 03:00 (cron set by install.sh). Restore: README "Backups".
set -euo pipefail
cd "$(dirname "$0")"
DEPLOY="$PWD"; . ./lib.sh
set -a; . ./.env; set +a
DEST=${BACKUP_DIR:-/var/backups/jabjob}
STAMP=$(date +%Y%m%d-%H%M)
mkdir -p "$DEST"; chmod 700 "$DEST"
$COMPOSE exec -T db pg_dump -U odoo -Fc jabjob > "$DEST/db-$STAMP.dump"
$COMPOSE exec -T odoo tar -C /var/lib/odoo -czf - . > "$DEST/odoo-files-$STAMP.tgz"
ON_R2=0; case "${JABJOB_S3_ENDPOINT:-}" in *r2.cloudflarestorage.com*) ON_R2=1 ;; esac
[ "$ON_R2" = 1 ] || $COMPOSE exec -T storage tar -C /data -czf - . > "$DEST/videos-$STAMP.tgz"
find "$DEST" -type f -mtime +7 -delete
echo "$(date) backup ok: $(du -sh "$DEST" | cut -f1)"

# Off-site copy (any S3-compatible storage: Cloudflare R2, AWS S3, Backblaze B2, DigitalOcean Spaces)
if [ -n "${BACKUP_S3_BUCKET:-}" ]; then
  RC=(docker run --rm -v "$DEST:/backup:ro"
      -e RCLONE_CONFIG_OFF_TYPE=s3 -e RCLONE_CONFIG_OFF_PROVIDER="${BACKUP_S3_PROVIDER:-Other}" -e RCLONE_CONFIG_OFF_NO_CHECK_BUCKET=true
      -e RCLONE_CONFIG_OFF_ENDPOINT="${BACKUP_S3_ENDPOINT:-}" -e RCLONE_CONFIG_OFF_REGION="${BACKUP_S3_REGION:-auto}"
      -e RCLONE_CONFIG_OFF_ACCESS_KEY_ID="$BACKUP_S3_ACCESS_KEY" -e RCLONE_CONFIG_OFF_SECRET_ACCESS_KEY="$BACKUP_S3_SECRET_KEY"
      rclone/rclone:1)
  "${RC[@]}" copy /backup "off:$BACKUP_S3_BUCKET/jabjob" --max-age 25h
  "${RC[@]}" delete "off:$BACKUP_S3_BUCKET/jabjob" --min-age 30d || true
  echo "$(date) off-site copy ok: $BACKUP_S3_BUCKET"
  if [ "$ON_R2" = 1 ]; then
    # Mirror the live video bucket; anything deleted or replaced goes to videos-deleted/<date>
    RC2=(docker run --rm
      -e RCLONE_CONFIG_OFF_TYPE=s3 -e RCLONE_CONFIG_OFF_PROVIDER="${BACKUP_S3_PROVIDER:-Other}" -e RCLONE_CONFIG_OFF_NO_CHECK_BUCKET=true
      -e RCLONE_CONFIG_OFF_ENDPOINT="${BACKUP_S3_ENDPOINT:-}" -e RCLONE_CONFIG_OFF_REGION="${BACKUP_S3_REGION:-auto}"
      -e RCLONE_CONFIG_OFF_ACCESS_KEY_ID="$BACKUP_S3_ACCESS_KEY" -e RCLONE_CONFIG_OFF_SECRET_ACCESS_KEY="$BACKUP_S3_SECRET_KEY"
      -e RCLONE_CONFIG_LIVE_TYPE=s3 -e RCLONE_CONFIG_LIVE_PROVIDER=Cloudflare
      -e RCLONE_CONFIG_LIVE_ENDPOINT="$JABJOB_S3_ENDPOINT" -e RCLONE_CONFIG_LIVE_ACCESS_KEY_ID="$JABJOB_S3_ACCESS_KEY"
      -e RCLONE_CONFIG_LIVE_SECRET_ACCESS_KEY="$JABJOB_S3_SECRET_KEY"
      rclone/rclone:1)
    "${RC2[@]}" sync "live:${JABJOB_S3_BUCKET:-jabjob-videos}" "off:$BACKUP_S3_BUCKET/jabjob-videos" \
      --backup-dir "off:$BACKUP_S3_BUCKET/jabjob-videos-deleted/$STAMP" --transfers 8
    "${RC2[@]}" delete "off:$BACKUP_S3_BUCKET/jabjob-videos-deleted" --min-age 30d --rmdirs || true
    echo "$(date) video mirror ok: $BACKUP_S3_BUCKET/jabjob-videos"
  fi
fi
