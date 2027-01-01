# FLT-GAR-001 — Jayalakshmi Garage

Pilot version 0.1.0 · route `/garage/` · source of truth: [PRD](PRD.md).

## What is available

- Vehicle master with registration normalization, type, make, model, powertrain, ownership, assigned showroom, custodian, identifiers and lifecycle status.
- Append-only RC, insurance, PUC, fitness, permits, road tax, warranty, purchase/finance, hypothecation, NOC, repair, service, claim and other record entries. Each entry supports a reference number, provider, issue/effective and expiry dates, amount, IDV, notes and an optional file.
- PDF, PNG and JPEG attachments (8 MiB max), downloadable after authentication. No inline preview. File and media signature are validated; this is not malware scanning.
- Current renewal entry = latest submitted record per renewable category. Enter older history before current renewal; correct mistakes by submitting an explicitly labelled replacement record. The old entry remains available. Future-dated current records are shown as not yet valid rather than silently counted as valid.
- Days calculated using Asia/Kolkata: expired before today; due 0–60 days including today; valid beyond 60; missing or unknown dates flagged. RC/insurance tracked for all profiles, other applicability explicitly selected by operator. The dashboard excludes inactive/disposed profiles from renewal counts.
- Expenditure is the sum of all logged insurance premiums and service/repair amounts, not a finance ledger, deduplicated expense report, or period-specific actual spend. Do not use for accounting without reconciliation.
- History records vehicle creation, field edits and appended records under the configured pilot administrator identity.
- Garage is isolated from the transport PoC. Existing bus, trip, device and dispatch registrations are not imported or synchronized automatically; matching registrations need operator reconciliation before a future master-data integration.

## Local development test (synthetic data only)

```sh
cd garage
python -m pip install -r requirements.txt httpx==0.28.1
python -m unittest discover -s tests -v
```

For a temporary isolated preview, set `GARAGE_ADMIN_USER` and a **unique, random ASCII password of at least 24 characters** through the shell environment, set `GARAGE_DB_PATH` to a temporary SQLite path, then run `uvicorn app:app --host 127.0.0.1 --port 8000` from `garage/`. Open `http://127.0.0.1:8000/garage/`. Never use actual company records on a non-TLS test instance.

## One-command local preview (no login, port 3007)

On the existing Linux server, from the checked-out repository:

```sh
bash install-garage.sh
```

The installer builds only Garage, uses a dedicated project and preview-only SQLite volume, and binds 127.0.0.1:3007. It verifies the preview page loads and a non-loopback Host is rejected. Re-running it preserves preview data and will not start, delete or reconfigure the legacy transport stack. No login or admin/admin is needed. The preview is only for synthetic records; do not expose the port or reverse-proxy it, or upload real vehicle/insurance documents. To view from another computer, use an authorized SSH tunnel to the server:
```sh
ssh -L 3007:127.0.0.1:3007 root@YOUR_SERVER
```
Open http://127.0.0.1:3007/garage/ in the local browser. The normal authenticated Garage remains unchanged and uses a separate database.

## Docker deployment preparation

Garage is part of both existing Compose configurations. It has no directly published host port; the dashboard Nginx container proxies `/garage/` to the Garage service. Existing transport endpoint and firmware paths are unchanged.

1. Back up existing data and review `docker-compose.yml` or the existing PoC compose file. Keep the original Compose project name/volume names.
2. Add `GARAGE_ADMIN_USER` and a unique high-entropy `GARAGE_ADMIN_PASSWORD` to the existing protected server `.env` (never commit it or put it in command history). Empty or short passwords disable Garage. Keep the secret in the approved vault and restrict host access. Rotate at handover.
3. On the private test network, run `docker compose config --quiet` and `docker compose up -d --build garage dashboard` using the same Compose file/project as the existing deployment. Do not remove existing volumes.
4. Verify `docker compose ps`, Garage health and dashboard access. Ensure `/garage/` is denied without credentials and that the existing transport dashboard still loads. Test one synthetic vehicle and attachment, then confirm expiry handling, authenticated download and a container restart.
5. Configure the existing HTTPS reverse proxy (valid Let's Encrypt certificate for fleet.jayalakshmi.in) to forward the Garage path to the dashboard port without stripping the prefix. Do not allow public HTTP or public access to the old unauthenticated API/MQTT. Prefer private VPN/allowlist and authentication rate limiting. Preserve credentials only over trusted ingress; explicitly test unauthenticated/invalid credentials and TLS.

**Production hold:** Existing transport findings in [security roadmap](SECURITY-REMEDIATION-ROADMAP.md) remain open. Garage's pilot uses one Basic-auth administrator, not individual role-based sessions. Do not expose on the public internet or load real records until the organization approves access policy, HTTPS, network isolation, rate limits, malware scanning, encrypted data/backup storage, tested recovery and named accountability. Basic auth doesn't provide a reliable web logout; close the browser session or clear stored credentials. No notification delivery, no IAM and no Android Garage app yet.

## Storage, backup and recovery

SQLite database and attachments share one transaction boundary, stored at `/data/garage.sqlite3` on named volume `garage_data`. Keep the volume on local, reliable storage, owned by container UID 10001; do not place the active SQLite WAL database on a network filesystem. Retain backups per corporate policy and encrypt them off-host. Do not copy just the SQLite main file while it is live: use the SQLite online backup API or stop Garage first and capture the volume including WAL/SHM files. Restore into an isolated test environment, verify `PRAGMA integrity_check`, counts and sampled document SHA-256 digests, then rehearse switching the volume back. Do not execute `docker compose down -v`.

## Access roadmap

The permission design is deliberately deferred. Replace the pilot single credential with named, role-based identities and showroom scope through central IAM before broad rollout. Add audit retention, tamper-resistant logging, notification scheduling (60/30/15/7/1 days), secure document scanning, and integration with transport/finance masters as subsequent work.


## Optional LAN HTTPS preview on fleet.jayalakshmi.in

After DNS resolves to the JSPL server, the server operator can run
`sudo bash deploy-garage-lan.sh APPROVED_PRIVATE_IPV4_CIDR`. It binds a separate
sample-data-only service to the Mailcow bridge port 3007 while preserving the
loopback preview. Both Nginx and Garage deny non-LAN requests; Garage also
requires the immediate trusted proxy address and an overwritten client-IP
header. No login is required from that selected LAN. Public clients get 403.
Do not enter real records in this preview. The script uses a dedicated Let's
Encrypt certificate via HTTP-01 and does not replace Mailcow's shared certificate.
It validates Nginx before reloading and restores its own vhost on failure.
Renew the dedicated certificate periodically using `sudo bash deploy-garage-lan.sh renew`.
If the proxy container IP changes, rerun deployment; until then the app denies
access rather than accepting requests from an unknown proxy.


## Staff-record durability qualification (synthetic only)

The owner clarified that the real staff Garage must retain records permanently; the separate no-login preview remains synthetic-only and does not establish real-data access policy. The existing test suite now rehearses SQLite online backup into an isolated file, checks integrity, restores registration, revision, record and history, compares attachment SHA-256 and rejects unauthorized read/write/download. Existing CI-only browser smoke re-creates the named disposable Garage and dashboard services with their retained volume, checks the same vehicle, history and uploaded document digest and verifies authentication again. Neither rehearsal permits real-record access or changes the production deployment. Production ingress/access, backup encryption/retention, named identities and actual recovery drill remain separate.

Verification 1 Jan 2027: [Garage tests 53124766218](https://github.com/binesheb/fleet.jayalakshmi.in/actions/runs/53124766218) on `b1276915bdd6f3ecbc0a6a4a441f0331ee5311b9` passed all three jobs. Nine unit tests, including online SQLite backup, integrity check, isolated restore, exact registration/revision/history/record/digest and rejected unauthenticated API actions. Disposable browser CI re-created Garage and dashboard, retained volume, and verified identical vehicle/record/history/attachment digest and authentication; existing browser/preview/Compose checks passed. **Verified synthetic durability only.** Actual production access decision, live persistence/restore, named accountability, HTTPS/perimeter, rate limits, scanning and encrypted backups remain open. No production systems or real documents accessed.
