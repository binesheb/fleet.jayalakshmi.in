# Fleet platform roadmap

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
Requested changes may be deployed directly to jsplserver without separate deployment approval. Work on main only. Implement, test, update docs and semantic version (major breaking/major changes, minor features, patch fixes), commit, push, deploy, verify and fix failures. Preserve existing UI, private data and unrelated services. Never expose real records through public preview. Back up affected persistent data and maintain rollback before deployment. Report actual test results and blockers. Do not mark a release complete until verified.
