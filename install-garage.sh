#!/usr/bin/env bash
# Install or update Garage's isolated local preview on the JSPL Linux server.
# Real documents and public network access are prohibited in this preview.
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
compose=(docker compose -p jspl-garage-preview -f docker-compose.garage-preview.yml)
command -v docker >/dev/null || { echo "Docker is required." >&2; exit 1; }
command -v curl >/dev/null || { echo "curl is required." >&2; exit 1; }
docker info >/dev/null
"${compose[@]}" config --quiet
if command -v ss >/dev/null && ss -H -ltn 'sport = :3007' | grep -q .; then
  # Permit reruns only if this exact preview is the existing running service.
  if ! "${compose[@]}" ps --status running --services | grep -qx garage; then
    echo "Port 3007 is already used by another service; no changes made." >&2
    exit 1
  fi
fi
"${compose[@]}" up -d --build garage
for attempt in $(seq 1 40); do
  if curl --fail --silent --show-error --max-time 3 http://127.0.0.1:3007/garage/ | grep -q 'Private preview'; then
    # Non-loopback Host must not access even the local demo database.
    status="$(curl --silent --max-time 3 --output /dev/null --write-out '%{http_code}' \
      -H 'Host: fleet.jayalakshmi.in' http://127.0.0.1:3007/garage/api/vehicles)"
    if [ "$status" != "403" ]; then
      echo "Preview isolation check failed; stopping preview." >&2
      "${compose[@]}" stop garage
      exit 1
    fi
    echo "Garage local preview ready: http://127.0.0.1:3007/garage/"
    echo "No login required. Sample data only; do not reverse-proxy publicly."
    echo "Use an authorized SSH tunnel to open from a separate computer."
    "${compose[@]}" ps
    exit 0
  fi
  sleep 2
done
echo "Garage did not become healthy; inspect preview logs." >&2
"${compose[@]}" logs --tail=80 garage
exit 1
