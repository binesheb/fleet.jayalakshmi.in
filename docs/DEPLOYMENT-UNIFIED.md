# Unified Fleet deployment

Source: `/mnt/storage/appdata/fleet`. Compose project: `jspl-fleet`.

## Routing

`fleet.jayalakshmi.in:443` -> Mailcow Nginx -> `172.22.1.1:3007`
-> Fleet gateway -> private Garage service on container port 8000.

- `/`: workspace menu. No automatic role redirect yet.
- `/app/`: current DRIVE UI from the Garage service; `/app/api/` goes to that same service.
- `/garage/`: vehicle register, protected by Basic authentication.
- `/admin/`: explicit not-implemented page. It is not an administration backend.

Port 3007 is bound only on the internal Docker bridge, not the public interface.
Garage has no published host port. Existing Mailcow and other applications are unchanged.
The older Fleet instances on 3017/3018 and the old Garage previews are retired.

## Security and credentials

`DRIVE_SYNTHETIC_PILOT=0` intentionally disables the test-only booking logins
(`user/user`, `manager/manager`, `driver/driver`) on the public deployment.
Real booking access and future role-based routing require a separate authentication implementation.
Do not enable those sample credentials for production data.

Garage username: `garage-admin`. The generated password is stored only in root-owned
mode-0600 `.env.fleet`, excluded by the repository's `.env.*` rule. Read it locally
with `sudo cat /mnt/storage/appdata/fleet/.env.fleet`; do not paste it in chat or commit it.
Basic authentication is retained pending named identities. No real records should be loaded
until the documented production security and backup controls are approved.

## Data

Fresh installation uses the named volume `jspl-fleet_fleet_clean_garage_data`.
SQLite databases and uploaded files live under `/data` in Garage.
Routine redeployment must retain this volume: never use `docker compose down -v`.
The one-time clean migration removes the three specifically approved old Garage
data volumes only after successful live checks. It does not erase source code,
certificates, system logs, unrelated applications, or backups held elsewhere.

## Update code and deploy

```bash
cd /mnt/storage/appdata/fleet
sudo git fetch origin main
sudo git merge --ff-only origin/main
sudo bash deploy/redeploy-app.sh
```

The regular build uses `garage/Dockerfile` and may fetch the declared base image and
Python dependencies. The initial migration used the existing local dependency image
and `deploy/unified/Dockerfile`, without downloading or installing packages.
The deployment script checks container health, verifies live routes, and restores
the previous Garage image if rollout verification fails. It never clears user data.

## Certificate renewal

The dedicated Fleet certificate remains separate from Mailcow's shared mail certificate.
`fleet-certificate-renew.timer` checks twice daily with a randomized delay.
The installed local `certbot/certbot:v4.0.0` image performs HTTP-01 webroot renewal;
the public HTTP challenge path remains served by Mailcow. Successful runs validate
and reload Mailcow Nginx. Missing local images cause a failure instead of a download.

```bash
sudo systemctl status fleet-certificate-renew.timer
sudo journalctl -u fleet-certificate-renew.service --no-pager -n 40
sudo bash deploy/unified/renew-certificate.sh --dry-run
```

Monitor the timer/service for failures and retain external DNS pointing at this server.
Future host migrations must update the bridge bind address, reverse-proxy upstream,
systemd paths, and webroot mounts together.
