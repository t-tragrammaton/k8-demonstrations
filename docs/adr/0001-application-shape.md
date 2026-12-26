# ADR 0001: Keep a two-service application

## Status

Accepted

## Context

The platform needs to demonstrate asynchronous work, retries, and independent scaling. A larger microservice split would add operational surface without improving the learning goals.

## Decision

Use one FastAPI API and one Python worker. PostgreSQL stores job records. Redis stores the queue and short-lived locks.

## Consequences

- The API stays available for reads while workers process jobs.
- Queue depth becomes a useful scaling signal later.
- There is no separate result service, auth service, or object store in the first slice.
- Document content is stored in PostgreSQL because the first slice limits payload size. A later object-store path would be justified only if payloads grow.
