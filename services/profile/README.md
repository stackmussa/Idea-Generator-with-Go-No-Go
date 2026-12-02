# M2 Profile, account and session foundation

Owner: Mussa Raza, Step 2 / IG-02 (GitHub issue #4). The user reports the M1/M2
contracts have been reviewed and accepted by both teammates. GitHub review/merge
is a separate workflow step; this branch does not modify main.

## Database and migrations

SQLAlchemy models and repositories store users, profiles, ideas and append-only
idea versions in PostgreSQL. Services own transaction commits; repositories do
not open their own connections. User rows serialize concurrent profile writes;
idea row locks serialize version allocation. Unique keys/check constraints back
up request validation. No schema is silently created at application startup.

In Python 3.12, configure DATABASE_URL or POSTGRES_HOST, POSTGRES_PORT,
POSTGRES_DB, POSTGRES_USER and POSTGRES_PASSWORD, then run:

```text
python -m alembic -c services/profile/alembic.ini upgrade head
python -m alembic -c services/profile/alembic.ini current
```

Expect revision 0001_m2. Passwords are environment configuration, never committed
URLs. For future changes use `revision --autogenerate -m ...`, review generated
operations, then upgrade. Never downgrade real data without a reviewed backup
and migration plan. No reset/delete command is provided.

Unit tests migrate isolated SQLite databases. TEST_DATABASE_URL enables real
PostgreSQL with a generated schema per test; only that schema is removed. Tests
never recreate a developer database. Distinguish this from Redis/container tests.

## Accounts, profiles and sessions

M2 now implements the reviewed contracts in shared/contracts.py. Register/login
accept JSON email/password; GET/PUT /profile use the authenticated user, never a
body user_id. POST /auth/logout revokes the current bearer session. /health is
process liveness; /ready checks the actual migration head, DB query and Redis.
SQL/Redis failures return safe 503 errors; no in-memory production fallback.

The user's 2026-12-01 revision adopts `m1-m2.v1.1`: new registration passwords
must be 8–128 characters and include a non-alphanumeric, non-whitespace special
character. Existing password hashes/logins stay compatible. New profile writes
require 5–20 unique skills; interests remain optional up to 30. Legacy profiles
remain readable so owners can update them. Custom labels use the existing
per-student JSON arrays; there is no global catalog insertion or migration.

Passwords use salted Argon2id (19 MiB, 2 iterations, 1 lane), following the
[OWASP guidance](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).
At most two hashes run concurrently per process to bound laptop memory. Redis
stores a SHA-256 token key and expiry/user record, never the raw token. Session
TTL defaults to 3600 seconds, configurable 1-86400. Login/registration limits
use atomic Redis counters per normalized account (default 10 per minute).

Profile cache keys include user, current database profile_version and rubric
version; default TTL 300 seconds (1-3600). GET /profile exposes X-Cache HIT/MISS.
Versions change atomically under the user-row lock, so stale-version entries
are not reused. Cache-write failure does not turn a committed profile update
into an error; session checks still fail closed if Redis is unavailable.

POST /ideas creates an owned idea with version 1. GET /ideas is owner-scoped
and paginated (limit 1-100, default 20; offset >=0). GET/POST /ideas/{id}/versions
reads/appends immutable text versions under an idea-row lock. A version POST
accepts IdeaVersionInput {"text":"..."}. Missing/other-user ideas return 404;
public source=generated writes return 403 until trusted workflow integration.
These routes do not run scoring, generation or what-if calculations.

## Start the application

From the root with an existing ignored .env containing POSTGRES_PASSWORD:

```text
docker compose --profile app up -d --build --wait gateway
```

The one-shot profile-migrate service runs first, then profile becomes ready,
then gateway starts. Only gateway publishes the API (127.0.0.1:8000); M2 has no
host-published port. Postgres and Redis reuse existing named volumes. This
command does not start Qdrant, Nisar's services or an orchestrator. Use
`docker compose --profile app stop gateway profile redis postgres` to stop the
application without deleting data. Minikube was stopped for verification to
conserve RAM; avoid running both stacks simultaneously on this laptop.

## Tests and limitations

`python -m pytest tests -q` runs isolated fast tests; real dependency tests skip
unless TEST_DATABASE_URL/TEST_REDIS_URL are supplied. TEST_DATABASE_URL must
identify a development/test database whose role can create test schemas.
GATEWAY_TEST_URL=http://127.0.0.1:8000 enables the real stack test, which stops/
starts only the test stack's Redis and restarts profile to verify recovery.
It removes only its generated smoke account/records; no whole-table reset or
Redis FLUSHDB is used. Do not enable this test against a production/shared stack.

Verification on 2026-11-29: all 73 tests passed with real PostgreSQL and Redis,
including concurrent version updates, TTL/revocation, controlled Redis outage,
profile restart persistence, gateway validation and user isolation. Ruff, strict
mypy and pip check passed. GitHub CI execution/review is separate from local tests.
Session refresh, password reset/email verification, a full web UI, Nisar's
services and joint Discover/Validate workflows are not implemented in this stage.
