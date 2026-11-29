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
