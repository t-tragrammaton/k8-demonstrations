# ADR 0002: PostgreSQL is the source of truth

## Status

Accepted

## Context

A Redis-only queue is fast but loses durable job state if Redis is flushed or a worker crashes after dequeue.

## Decision

Write the job row before enqueueing. Workers load content and status from PostgreSQL. Redis messages contain only the job id.

## Consequences

- Clients can poll job status even if a worker is down.
- Recovery can find stale `processing` rows and requeue them.
- Enqueue failure is visible: the API marks the job failed and returns 503.
- Redis remains replaceable as a broker without changing the job record model.
