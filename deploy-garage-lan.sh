#!/usr/bin/env bash
# Deploy isolated LAN-only preview and a dedicated Let's Encrypt certificate.
set -Eeuo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
[[ $(id -u) == 0 ]] || { echo "Run as root." >&2; exit 1; }
mailcow=/opt/mailcow-dockerized
proxy=mailcowdockerized-nginx-mailcow-1
conf="$mailcow/data/conf/nginx/fleet.conf"
certdir="$mailcow/data/assets/ssl/fleet-private"
domain=fleet.jayalakshmi.in
image=certbot/certbot:v4.0.0
certbot() {
    docker run --rm -v "$mailcow/data/web:/webroot" \
        -v "$certdir/letsencrypt:/etc/letsencrypt" \
        -v "$certdir/work:/var/lib/letsencrypt" \
        -v "$certdir/log:/var/log/letsencrypt" "$image" "$@"
}
reload() {
    docker exec "$proxy" nginx -t && docker exec "$proxy" nginx -s reload
}
if [[ ${1:-} == renew ]]; then
    certbot renew --quiet
    reload
    exit
fi
export GARAGE_LAN_CIDR="${1:?Supply approved private LAN CIDR}"
export GARAGE_LAN_PROXY_IP="$(docker inspect --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$proxy")"
export GARAGE_LAN_BIND_IP="$(docker inspect --format '{{range .NetworkSettings.Networks}}{{.Gateway}}{{end}}' "$proxy")"
python3 - <<'PY'
import os,ipaddress
network=ipaddress.ip_network(os.environ["GARAGE_LAN_CIDR"],strict=True)
proxy=ipaddress.ip_address(os.environ["GARAGE_LAN_PROXY_IP"])
bridge=ipaddress.ip_address(os.environ["GARAGE_LAN_BIND_IP"])
assert network.version==4 and network.is_private and network.prefixlen>=24, "Require specific private IPv4 LAN"
assert proxy.version==4 and proxy.is_private and bridge.version==4 and bridge.is_private
PY
[[ -d "$mailcow/data/conf/nginx" && -d "$mailcow/data/web/.well-known/acme-challenge" ]]
if [[ -e "$conf" ]] && ! grep -q '^# Managed by JSPL Fleet' "$conf"; then
    echo "Existing unmanaged fleet vhost: refusing to overwrite." >&2
    exit 1
fi
compose=(docker compose -p jspl-garage-lan -f docker-compose.garage-lan.yml)
"${compose[@]}" config --quiet
"${compose[@]}" up -d --build garage
for i in $(seq 1 30); do
    if curl -fsS --max-time 3 "http://$GARAGE_LAN_BIND_IP:3007/health" >/dev/null; then break; fi
    [[ $i != 30 ]] || { "${compose[@]}" logs --tail=30 garage; exit 1; }
    sleep 2
done
status="$(curl -sS -o /dev/null -w '%{http_code}' -H "Host: $domain" "http://$GARAGE_LAN_BIND_IP:3007/garage/")"
[[ "$status" == 403 ]] || { echo "Direct access was not denied." >&2; exit 1; }
backup="$(mktemp -d)"
if [[ -e "$conf" ]]; then cp -a "$conf" "$backup/previous.conf"; fi
rollback() {
    if [[ -e "$backup/previous.conf" ]]; then cp -a "$backup/previous.conf" "$conf"; else rm -f "$conf"; fi
    reload || true
    rm -rf "$backup"
}
trap rollback ERR
if [[ ! -s "$certdir/letsencrypt/live/$domain/fullchain.pem" ]]; then
    install -m 644 deploy/nginx/fleet-http.conf "$conf"
    reload
    install -d -m 700 "$certdir" "$certdir/letsencrypt" "$certdir/work" "$certdir/log"
    certbot certonly --non-interactive --agree-tos --register-unsafely-without-email \
        --webroot -w /webroot -d "$domain" --cert-name "$domain" --keep-until-expiring
fi
{
    cat deploy/nginx/fleet-http.conf
    sed -e "s|__LAN_CIDR__|$GARAGE_LAN_CIDR|g" \
        -e "s|__BRIDGE_IP__|$GARAGE_LAN_BIND_IP|g" deploy/nginx/fleet-https.conf.template
} > "$backup/fleet.conf"
install -m 644 "$backup/fleet.conf" "$conf"
reload
trap - ERR
rm -rf "$backup"
echo "Garage LAN preview configured: https://$domain/garage/"
echo "Only $GARAGE_LAN_CIDR may access. Synthetic data only."
echo "Certificate renewal: bash deploy-garage-lan.sh renew"
"${compose[@]}" ps
