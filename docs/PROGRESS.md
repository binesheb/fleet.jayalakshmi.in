# Jayalakshmi DRIVE — Progress Tracker

## Current scope override — 2027-01-02

Booking implementation increment: isolated `/app/api` with SQLite durability,
three synthetic pilot credentials, role checks, manual offers, decline/accept,
en-route/arrival/start/complete without OTP, timestamped history and duplicate
open-booking prevention. Web UI uses these endpoints; no credentials are stored
in browser storage. Shared defaults are disabled unless the service explicitly
sets DRIVE_SYNTHETIC_PILOT=1; restrict the perimeter before enabling. Default
database is /data/drive-pilot.sqlite3 on the existing named volume. No new ports.
APK, HTTP/browser integration, production authentication/rate limits and live
verification remain pending. This increment is not a production release.

BASIC-01A implementation added: `/app` preview shell, Booker/Dispatch/Driver
views, Nginx subpath routing and Docker packaging. Static checks passed;
browser/container checks blocked by missing browser CLI and stopped Docker
daemon. No live data/API integration; no server deployment. Acceptance remains
open in BASIC-01-CHECKLIST.md. This update supersedes the implementation-pending
wording below for the shell only.

Owner approved BASIC-01: very basic responsive app at `/app`, manual booking
and assignment, no trip-start OTP, usernames later. The older phase table and
physical-mobile-test next action below are historical context, not the active
delivery order. Follow [ROADMAP.md](ROADMAP.md) and
[BASIC-01-CHECKLIST.md](BASIC-01-CHECKLIST.md). Documentation updated; app
implementation, browser verification and deployment remain pending. Existing
security blockers and synthetic-only pilot boundary remain in force.

**Tracker version:** 0.3.1  
**Last updated:** 2026-09-19

> This tracker is deliberately incremental. A phase is not complete merely because code exists; it must meet its exit criteria and have evidence recorded.

## Overall status

**Current phase:** Field PoC acceleration (parallel to Phase 02)  
**Overall completion:** 12% (foundation + field-test implementation)

| Phase | Name | Status | Target outcome |
|---|---|---|---|
| 00 | Product discovery / inspiration | 🟢 Complete | Requirements and reference patterns collected |
| 01 | Product foundation | 🟢 Complete | Living PRD, roadmap, architecture principles, tracker |
| 02 | Base design system | 🟡 In progress | Shared visual language and reusable components |
| 03 | Rider app base UI | 🟡 Field PoC slice active | Manager/booker flow implemented for first real test |
| 04 | Driver app base UI | 🟡 Field PoC slice active | Driver online, offer, accept and trip-state flow implemented |
| 05 | Web booking base UI | ⚪ Not started | Responsive booking journey |
| 06 | Operations dashboard base UI | 🟡 Foundation exists | Existing dashboard foundation plus requirements; full control room pending |
| 07 | Map provider abstraction | ⚪ Not started | OSM-first mapping with swappable provider contract |
| 08 | Booking simulation | 🟡 Field PoC implementation | Real API-backed manager-to-driver booking lifecycle |
| 09 | Backend foundation | 🟡 Field PoC API slice active | API endpoints supporting driver presence, booking and dispatch |
| 10 | Real authentication | ⚪ Not started | Employee/driver/admin identity and roles |
| 11 | Real GPS tracking | 🟡 Field PoC foreground slice active | Driver phone GPS sent to backend while app is active |
| 12 | Dispatch MVP | 🟡 Single-driver slice active | First available driver receives an offer and can accept/decline |
| 13 | Scheduled/future driver dispatch | ⚪ Not started | Driver-after-current-trip and scheduled rides |
| 14 | Notifications / safety | 🟡 Basic alert slice active | In-app offer + vibration; FCM/OTP/SOS later |
| 15 | Fleet/vehicle management | ⚪ Not started | Vehicles, drivers, branches and documents |
| 16 | HRONE / JSPL integrations | ⚪ Not started | Employee and existing transport integration |
| 17 | Advanced dashboard / analytics | ⚪ Not started | Operational intelligence and reporting |
| 18 | AI dispatch intelligence | ⚪ Not started | ETA prediction, demand and positioning |
| 19 | Production deployment | 🟡 Portable foundation | Docker-based Windows/Linux deployment foundation |

## Field PoC milestone

### Implemented on `main`

- [x] Manager/booker mobile screen.
- [x] Driver mobile screen.
- [x] Driver online/offline presence API.
- [x] Driver foreground GPS upload API.
- [x] Manager creates a booking.
- [x] Manager offers booking to an available driver.
- [x] Driver receives the offer through polling and vibration.
- [x] Driver accepts or declines.
- [x] Manager observes assignment state through polling.
- [x] Driver advances trip through en-route, arrived, start and complete states.
- [x] Driver becomes available again after completion.
- [x] Mobile PoC server URL can be configured and health-checked on the phone.
- [x] Android CI workflow builds a release APK artifact.
- [x] Backend lifecycle test added for the manager → driver → completed trip flow.

### Not yet field-test complete

- [x] Successful Arduino/ESP32 CI build verified on `main`.
- [x] Successful Android CI build produced a release APK artifact.
- [ ] APK artifact downloaded and installed on a physical Android phone.
- [ ] Laptop backend deployed and reachable from the phone over LAN/tunnel.
- [ ] Real two-device manager/driver test completed.
- [ ] Foreground GPS verified during movement.
- [ ] Background/locked-screen GPS reliability hardened.
- [ ] Real map tiles/navigation integrated.

## Phase 02 — Base design system

### Completed

- [x] Define Phase 02 design brief.
- [x] Define screen inventory.
- [x] Establish destination-first rider interaction as the primary pattern.
- [x] Establish shared mobile + web component direction.
- [x] Preserve map-provider independence in UI components.

### In progress

- [ ] Brand tokens
- [ ] Typography
- [ ] Color and surface tokens
- [ ] Spacing and sizing
- [ ] Buttons and inputs
- [ ] Cards and bottom sheets
- [ ] Map surfaces and controls
- [ ] Driver cards
- [ ] Booking status cards
- [ ] Loading/empty/error states
- [ ] Rider shell
- [ ] Driver shell
- [ ] Web booking shell
- [ ] Operations dashboard shell
- [ ] Responsive rules
- [ ] Light/dark theme decision

## Deployment

The same `main` repository remains the source of truth. The intended PoC deployment is the Docker stack on the user's Windows laptop, with the same stack later deployable to Linux/VPS/cloud infrastructure. Production target remains `fleet.jayalakshmi.in`.

## Progress update rule

Whenever a phase changes:

1. Update this file.
2. Update `docs/PRD.md` if requirements change.
3. Add/close related GitHub issues.
4. Record test/build evidence where applicable.
5. Keep implementation on `main` while the single-branch development policy is active.

## Current next action

**Download and install the existing Android PoC APK on a physical Android phone, connect it to the laptop PoC backend, and validate the real two-device Manager + Driver flow before expanding the dispatch or design-system scope.**
