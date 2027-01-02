# Fleet platform roadmap

## Current approved sequence (2027-01-02)

Owner revision: first usable delivery now includes one Android APK with user,
manager and driver logins. Follow the PRD single-APK revision and checklist
account/build gates; this supersedes the no-username constraint below. Keep
the existing Flutter codebase as the initial implementation candidate. Demo
credentials are restricted-pilot-only. GitHub build/pull delivery remains mandatory.

This sequence supersedes the older FLT-001 bundle below for the next delivery.
The broader milestones remain backlog, not first-release commitments.

| Increment | Scope | Exit gate |
|---|---|---|
| BASIC-01A | Responsive Booker/Dispatch/Driver shell at `/app` | `/app`, `/app/`, reload and mobile layout verified; no usernames or OTP |
| BASIC-01B | Pickup/destination, Ride Now, booking status | Validation, failure handling and restart persistence tested |
| BASIC-01C | Manual offer, accept/decline, en route, arrived, start, complete | Full no-OTP lifecycle and conflict/duplicate-action tests pass |
| BASIC-01D | Restricted synthetic pilot release | Perimeter, regression tests, backup/restore and rollback verified |
| Later, separately approved | Accounts/roles, cancellation/history UI, scheduling, maps/GPS, assisted dispatch and driver queues | Add one option at a time with explicit acceptance evidence |

Implementation details and release gates remain in
[IMPLEMENTATION-ROADMAP.md](IMPLEMENTATION-ROADMAP.md).
The executable acceptance register is [BASIC-01-CHECKLIST.md](BASIC-01-CHECKLIST.md).
All BASIC increments are planned, not deployed or verified.

Approved direction: basic working platform first; expand incrementally. FLT-001 scope approved; subsequent phases proposed. Versions are target milestones, not released versions; reconcile against actual tags before release.

| ID | Target | Scope | Acceptance gate |
|---|---|---|---|
| FLT-001 | 0.1.0 | Landing, secure admin, existing Garage, ride and driver web portals, manual dispatch | End-to-end request, assign, accept, start, complete; role isolation; HTTPS; persistent data |
| FLT-002 | 0.2.0 | Vehicle and driver availability, scheduling, showroom allocation | No conflicting allocations; existing Garage UI preserved |
| FLT-003 | 0.3.0 | Trip history, cancellation, kilometres, expenses and basic reports | Auditable trip history and accurate totals |
| FLT-004 | 0.4.0 | Responsive installable web apps and notifications | Passenger and driver workflows verified on mobile |
| FLT-005 | 0.5.0 | GPS tracking, map and ETA | Consent, access controls, location retention and tracking verified |
| FLT-006 | 0.6.0 | Assisted dispatch and scheduled rides | Manual override and availability checks |
| FLT-007 | 0.7.0 | Native Android/iOS apps and push notifications | Secure login, delivery and update testing |
| FLT-008 | 0.8.0 | Staff buses, hostel shuttles, goods transport | Route, capacity and allocation checks |
| FLT-009 | 0.9.0 | HRONE and central IAM integration, analytics | Authorized directory sync, SSO and reporting |
| FLT-010 | 1.0.0 | Production hardening and operational readiness | Security review, backups, restore drill, monitoring and acceptance |

## Current state
Garage preview deployed; public sample database isolated. FLT-001 requirements committed, implementation pending. Later phases are not yet approved for implementation.

## Delivery policy

Owner instruction (2027-01-02): GitHub is the delivery source of truth. Commit
and push every approved change to the repository before deployment. Deploy on
the server only by pulling the pushed GitHub revision (fast-forward only), then
building/restarting from that checkout. Never deploy local-only changes or copy
application files directly to the server. Record the deployed commit and verify
it matches GitHub. Stop on remote divergence or local server modifications;
do not overwrite them. Keep secrets and runtime data outside Git.
Requested changes may be deployed directly to jsplserver without separate deployment approval. Work on main only. Implement, test, update docs and semantic version (major breaking/major changes, minor features, patch fixes), commit, push, deploy, verify and fix failures. Preserve existing UI, private data and unrelated services. Never expose real records through public preview. Back up affected persistent data and maintain rollback before deployment. Report actual test results and blockers. Do not mark a release complete until verified.
