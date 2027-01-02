#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
# Existing live Garage container and port only; never create another service.
container=jspl-garage-public-garage-1
project=jspl-garage-public
docker inspect "$container" >/dev/null
compose=$(docker inspect "$container" --format '{{index .Config.Labels "com.docker.compose.project.config_files"}}')
if [[ "$compose" != "$PWD/docker-compose.garage-public.yml" ]]; then
  echo "Unexpected deployment configuration; stopped." >&2
  exit 1
fi
docker compose -p "$project" -f "$compose" config --quiet
old_image=$(docker inspect "$container" --format '{{.Image}}')
rollback="jspl-garage-public-garage:rollback-$(date +%Y%m%d%H%M%S)"
docker tag "$old_image" "$rollback"
docker compose -p "$project" -f "$compose" build garage
docker compose -p "$project" -f "$compose" up -d --no-deps garage
if curl --retry 15 --retry-connrefused --retry-delay 2 --max-time 15 -fsS https://fleet.jayalakshmi.in/app -o /dev/null; then
  echo "Live /app preview verified. Revision: $(git rev-parse HEAD)"
else
  image=$(docker compose -p "$project" -f "$compose" config --images | head -1)
  docker tag "$rollback" "$image"
  docker compose -p "$project" -f "$compose" up -d --no-deps --force-recreate garage
  echo "Verification failed; previous image restored." >&2
  exit 1
fi
