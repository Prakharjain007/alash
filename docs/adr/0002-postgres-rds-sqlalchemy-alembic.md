# ADR 0002 — PostgreSQL on AWS RDS (Mumbai), SQLAlchemy 2 async, Alembic

**Status:** Accepted (2026-11-09)

## Context
Studios, bookings, billing, selections and faceprints are relational data with strong integrity needs. Faceprints need vector search (pgvector). Guest biometric data should stay in India, close to the app servers.

## Alternatives
| Option | For | Against |
| --- | --- | --- |
| **AWS RDS PostgreSQL, ap-south-1** | Managed backups, point-in-time recovery, Multi-AZ when needed, private VPC networking next to the app, pgvector supported | Fixed monthly cost even when idle |
| Supabase (plain Postgres) | Managed, Mumbai region, good tooling | Public endpoint by default; platform features we would not use |
| Neon | Branching for tests, scale to zero | India region availability must be checked; cold starts |
| Postgres on the app server | Cheapest | No managed PITR or failover; not production grade |

## Decision
Use AWS RDS for PostgreSQL in Mumbai, in a private subnet with no public access, reachable only from the API and worker security groups. Automated backups and PITR are on. Turn on Multi-AZ once paying studios exist.

Application access is SQLAlchemy 2.x async over asyncpg: one `AsyncEngine` connection pool per process and one `AsyncSession` per request. Every schema change is an Alembic migration; there is no manual DDL. Local development and tests use any PostgreSQL 16 or later through `DATABASE_URL`.

## Why
It's the most production-grade option for keeping data in India. The code doesn't depend on the provider, so moving to Supabase or Neon is a connection-string change.

## Trade-offs
It costs more than self-hosting. Test branches aren't free as they are on Neon, so tests use a disposable local database instead.

## Security and performance
No public endpoint, TLS required, and credentials come from AWS Secrets Manager in production. Pool size is tuned per process (`DB_POOL_SIZE`). Indexes follow real query patterns (docs/DATABASE_DESIGN.md).

## Revisit when
Database cost is a large share of revenue at low load (consider Neon or Supabase), or write load needs read replicas.
