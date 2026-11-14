#!/usr/bin/env bash
# Dumps the beta database and stores it in R2 under backups/db/<UTC time>.dump.
# Cron (03:00 IST):  30 21 * * * /home/ubuntu/studioslate/deploy/backup.sh >> /home/ubuntu/backup.log 2>&1
# An R2 lifecycle rule deletes backups/ after 7 days (keeps deleted guests' faceprints out of old copies).
# Restore: docs/DEPLOYMENT.md -> Backups.
set -euo pipefail
cd "$(dirname "$0")"
docker compose exec -T db pg_dump -U studio -d studio --format=custom --no-owner \
  | docker compose run --rm -T backup
