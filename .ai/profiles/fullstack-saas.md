# Profile: full-stack SaaS

Use this profile for authenticated products with a database, tenants, and a client that talks to HTTP APIs.

- Read `.ai/architecture/` before scaffolding or reshaping resources. That folder is the layering contract (repository → service → controller → route; FE controller → cache → queries → component).
- Default stack: Next.js App Router (Node), postgres-js, Zod, TanStack Query. Keep the **layers** if PROJECT.md names a different framework; do not collapse them.
- Tenant column defaults to `org_id`. Rename in one pass if the product uses workspace/team/account.
- Make tenant scope and permission checks visible in every protected data path. Forbidden = not found.
- Require populated-data migration tests, idempotent jobs/webhooks, auditability, and integration tests for critical flows.
- Verify authentication persistence across navigation, reload, expiry, and account switching.
- New entities follow `.ai/architecture/00-overview.md` (file list) and `.ai/architecture/05-bootstrap-for-agents.md`.
