#!/usr/bin/env bash
# Routine code update. Never removes data or changes the public vhost.
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
[[ $(id -u) == 0 ]] || { echo "Run with sudo bash deploy/redeploy-app.sh" >&2; exit 1; }
exec 9>/run/lock/jspl-fleet-deploy.lock
flock -n 9 || { echo "Another deployment is running." >&2; exit 1; }
compose=(docker compose --env-file .env.fleet -p jspl-fleet -f docker-compose.fleet.yml)
"${compose[@]}" config --quiet
old=$(docker inspect jspl-fleet-garage-1 --format '{{.Image}}')
rollback="jspl-fleet-garage:rollback-$(date +%Y%m%d%H%M%S)"
docker tag "$old" "$rollback"
"${compose[@]}" build garage
restore() {
  echo "Deployment failed; restoring previous Garage image." >&2
  docker tag "$rollback" jspl-fleet-garage:clean
  "${compose[@]}" up -d --no-build --force-recreate --wait --wait-timeout 120
}
trap restore ERR
"${compose[@]}" up -d --no-build --force-recreate --wait --wait-timeout 120
curl --retry 5 --retry-delay 2 -fsS --max-time 15 https://fleet.jayalakshmi.in/ >/dev/null
curl -fsS --max-time 15 https://fleet.jayalakshmi.in/app/ >/dev/null
[[ $(curl -sS -o /dev/null -w '%{http_code}' --max-time 15 https://fleet.jayalakshmi.in/garage/) == 401 ]]
trap - ERR
echo "Deployment verified. Existing Fleet data retained."
git --no-pager log -1 --format='Revision: %h %s'
