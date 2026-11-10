# ADR 0008 — Multi-tenancy by studio_id with the active studio on the session

**Status:** Accepted (2026-11-09)

## Context
Each studio's data must be invisible to every other studio. One user can belong to several studios (owner of one, staff in another).

## Decision
- Every tenant-owned table has a non-null, indexed `studio_id` foreign key, usually as the first column of composite indexes.
- The session stores `active_studio_id`. The `StudioContext` dependency loads the caller's membership and role in that studio, or fails with 403.
- Repositories take `studio_id` as a required argument and always filter by it. A resource belonging to another studio returns 404, not 403, so its existence isn't leaked.
- Roles are owner, manager, photographer and editor. Permissions are checked by named capability (`app/core/permissions.py`), never by comparing roles inline.
- Clients never send `studio_id` in request bodies.

## Trade-offs
Shared tables need careful indexing. Postgres row-level security is not used in V1: isolation is enforced in the application layer and covered by cross-tenant tests.

## Revisit when
A tenant-isolation incident happens, or enterprise customers require isolation enforced by the database (add Postgres RLS).
