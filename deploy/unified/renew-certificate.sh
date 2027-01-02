#!/usr/bin/env bash
set -Eeuo pipefail
[[ $(id -u) == 0 ]] || { echo "Run with sudo bash." >&2; exit 1; }
exec 9>/run/lock/jspl-fleet-certificate.lock
flock -n 9 || exit 0
base=/opt/mailcow-dockerized
certdir="$base/data/assets/ssl/fleet-private"
docker run --pull=never --rm \
  -v "$base/data/web:/webroot" \
  -v "$certdir/letsencrypt:/etc/letsencrypt" \
  -v "$certdir/work:/var/lib/letsencrypt" \
  -v "$certdir/log:/var/log/letsencrypt" \
  certbot/certbot:v4.0.0 renew --cert-name fleet.jayalakshmi.in --quiet "$@"
docker exec mailcowdockerized-nginx-mailcow-1 nginx -t
docker exec mailcowdockerized-nginx-mailcow-1 nginx -s reload
