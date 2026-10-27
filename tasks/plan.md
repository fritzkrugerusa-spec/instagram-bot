# Implementation plan

1. Define the webhook, lead, locale, and security contracts.
2. Implement pure text normalization, locale selection, status transitions, and signature verification.
3. Implement SQLite persistence and idempotent lead collection.
4. Implement the Meta send adapter and optional admin notification adapter.
5. Expose GET verification, POST webhook, health check, and Render startup configuration.
6. Verify with standard-library unit/integration tests and a no-credential dry run.

Remaining production work is external account setup, Meta App Review/access decisions, HTTPS deployment, and a shared/persistent data store for more than one Render instance.
