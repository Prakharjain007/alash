# ADR 0009 — Money as integer paise; time stored in UTC, shown in IST

**Status:** Accepted (2026-11-09)

## Context
Billing needs exact amounts and GST. Event dates must not shift with server timezones.

## Alternatives
Decimal rupees (`NUMERIC(12,2)`) or floats for money; `timestamptz` for event times.

## Decision
- All amounts are `BIGINT` paise (₹1 = 100). Pydantic schemas expose `*_paise` integers, and only the UI formats them as rupees. GST is computed in integer arithmetic, rounded half up per line.
- System timestamps are `timestamptz` in UTC. Calendar facts (function date, start and end time) are stored as `date` and `time` in the studio's timezone (`Asia/Kolkata` by default), because a 7 pm sangeet is 7 pm local time whatever the server's clock says.

## Why
No floating-point errors in billing, and no timezone shifts on event dates.

## Trade-offs
The UI must always format paise. A studio's events outside its timezone need the timezone stored per studio (it already is).

## Revisit when
Multi-currency support is needed.
