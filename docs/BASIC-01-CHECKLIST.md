# BASIC-01 — First app release checklist

Approved scope: 2027-01-02. Status: PLANNED; runtime evidence pending.
Source of truth: [PRD.md](PRD.md), section 1. Sequence: [ROADMAP.md](ROADMAP.md).

## Evidence — 2027-01-02, BASIC-01A implementation
Added static `/app` shell with three switchable views, preview/empty states,
responsive CSS and no booking mutations. Nginx redirects `/app` to `/app/`
and supplies app fallback; Docker image includes the subdirectory. Node script
syntax and view-target checks passed; `git diff --check` passed. Docker daemon
is unavailable locally and browser CLI is not installed, so container route,
visual/mobile and real interaction checks remain pending. Not deployed.
Do not mark section A complete until those checks pass.

## A — App entry
- [ ] Generate one installable Android APK with user, manager and driver flows.
- [ ] Server validates pilot logins `user/user`, `manager/manager`, `driver/driver`.
- [ ] Hash passwords server-side; verify role/booking access isolation and denied actions.
- [ ] Demo defaults enabled only for restricted synthetic pilot; no public production defaults.
- [ ] Install APK and verify user booking → manager offer → driver accept/start/complete.
- [ ] Publish build revision, APK artifact and test evidence through GitHub.
- [ ] Serve app at `https://fleet.jayalakshmi.in/app` and `/app/`.
- [ ] Verify reload, subpath assets and API requests.
- [ ] Provide responsive Booker, Dispatch and Driver views with clear pilot labeling.
- [ ] Three pilot accounts only; no trip-start OTP or self-registration.

## B — Basic booking
- [ ] Required pickup and destination text; Ride Now only.
- [ ] Show booking reference and current status.
- [ ] Show loading, empty, validation and request-failure states.
- [ ] Prevent duplicate submissions/actions.
- [ ] Persist booking/history and verify exact state after service restart.

## C — Manual lifecycle
- [ ] Select an available pilot driver; manually offer booking.
- [ ] Accept assigns exactly one driver; decline returns booking to waiting.
- [ ] En route → arrived → Start Trip → Complete Trip, without OTP.
- [ ] Booker observes status; completed driver becomes available.
- [ ] Reject stale offers, conflicting assignments and invalid transitions.
- [ ] Verify duplicate actions, two-driver acceptance conflict and request failures.
- [ ] Record transition timestamps and pilot driver reference (not verified identity).

## D — Release and regression gates
- [ ] Restrict pilot with a verified network/perimeter policy; synthetic data only.
- [ ] View selection is not presented as authorization; real-use release remains gated.
- [ ] Check existing dashboard, Garage and ESP32/API regressions.
- [ ] Run lifecycle tests and browser/mobile-width checks; record exact results.
- [ ] Back up affected data, rehearse restore, record version and rollback procedure.
- [ ] Deploy one increment; verify HTTPS `/app` and rollback readiness.
- [ ] Record deployed revision, date, checks and limitations before marking complete.

## Deferred
Accounts/roles, scheduling, maps/GPS, automatic dispatch, future driver queues,
payments, chat, ratings, incentive calculations and native apps. Reassess and
approve one feature at a time. J-Ride/OpenRide are inspiration, not dependencies.
