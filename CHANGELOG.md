# Changelog

All notable changes to JSPL Transport Management are documented here.

The project follows Semantic Versioning (`MAJOR.MINOR.PATCH`).

## [Unreleased]

### Added
- Optional HTTPS LAN-only Garage preview with trusted-proxy checks and dedicated certificate.
- Dedicated no-login, loopback-only Garage preview installer on port 3007 with separate sample-data storage.
- FLT-GAR-001: isolated, administrator-protected Garage vehicle register at `/garage/`.
- Vehicle profile editing with revision checks, append-only document/record history,
  renewal status, PDF/JPEG/PNG downloads, site filtering and logged expenditure.
- Dedicated persistent Garage data volume and same-dashboard reverse proxy route.

### Fixed
- Restored compatibility with the current ESP32 SHA-256 API used by the firmware OTA integrity check.

### CI
- Added PostgreSQL service provisioning for backend test validation.

## [0.1.2] - 2026-08-23

### Added
- Added a FastAPI `/health` smoke test as a regression guard for the backend service lifecycle.

## [0.1.1] - 2026-08-20

### Fixed
- Aligned the documented Docker configuration with `.env` so deployments can change database and MQTT settings without editing `docker-compose.yml`.

### Documentation
- Established a canonical changelog and release baseline for incremental releases.

## [0.1.0]

### Added
- Initial Palarivattom ESP32 staff-readiness counter prototype.
- Local device configuration, event-based transport workflow, and OTA-capable firmware foundation.
- Initial Docker deployment structure for the future backend, MQTT, database, and dashboard stack.
