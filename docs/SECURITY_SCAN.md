# Security scan - 2026-11-29

Trivy 0.76.2, freshly downloaded vulnerability database. These are scan findings, not proof of exploitability or absence of all vulnerabilities. Gate blocks CRITICAL findings; HIGH findings are recorded for remediation rather than silently ignored.

| Selected image | Critical | High |
|---|---|---|
| PostgreSQL | 0 | 7 |
| Redis | 0 | 2 |
| Qdrant | 0 | 54 |

Initial pins had critical/high counts of PostgreSQL 7/103, Redis 6/78, Qdrant 12/128. Updated same-major Postgres/Redis and Qdrant v1.20.2 were scanned. Redis and Qdrant now use immutable digests. PostgreSQL derives from a digest-pinned image, removes unused gosu (critical Go stdlib CVE-2025-68121) and runs as postgres directly. No vulnerability suppression was added. The remaining high findings require package-level remediation review and periodic rescanning; this is not production security approval.

Source secret scan returned no findings in publishable files. Ignored .env, .git, virtual environment and local report directories were excluded. Detailed JSON reports and the temporary image archive live under ignored output/security; they are not published.

PR/main CI now builds the Postgres image, scans all configured infrastructure images for critical findings and scans source secrets. Future service images require the same gates. Dependency/license review and application security tests belong to implementation.
