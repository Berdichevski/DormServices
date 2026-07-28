# DormServices architecture

DormServices starts as a modular monolith. This keeps deployment and local development simple while
preserving clear boundaries that can later be extracted into services if load or team ownership
requires it.

## Request path

```text
HTTP request
    |
    v
FastAPI router
    |
    +-- authentication and RBAC
    +-- tenant visibility rules
    +-- domain transition checks
    |
    v
SQLAlchemy async session
    |
    +-- PostgreSQL in Docker/production
    +-- SQLite for zero-configuration local development
```

## Main domain rules

- Every user and ticket belongs to one dormitory or guest-house organization.
- Managers can see all tickets in their organization.
- Requesters see tickets they created.
- Technicians see tickets assigned to them.
- Assignment and status changes are written to an immutable event log.
- A client can supply `expected_version` while updating a ticket. A stale version produces HTTP
  `409 Conflict`, preventing a silent lost update.
- Password changes increment the user's authentication version. Previously issued JWTs are rejected
  immediately, requiring a fresh sign-in on every device.
- Cross-organization access returns `404` so that resource existence is not disclosed.

## Planned components

The next iterations can add Redis-backed rate limiting, background SLA checks, email delivery, an
S3-compatible attachment store, metrics, and a transactional outbox. Those fit around the current
domain model without changing its public API.
