# 00 — Overview: layered, schema-first SaaS

One app process. No separate frontend and backend deploys required. Boundaries are folders and types, not extra services.

Default tenancy: **users own orgs**; most tables are scoped by `org_id`. Single-tenant product: drop `org_id` from repository `WHERE` clauses and skip ownership checks. Rename `org_id` in one pass if the product word is `workspace`, `team`, or `account`.

## Default stack (`fullstack-saas`)

| Layer | Choice | Why |
|---|---|---|
| App | Next.js App Router, Node runtime | API routes and pages in one deploy |
| UI | React, Tailwind, shadcn/ui | Primitives in `src/components/ui/` — CLI only, no hand-edits |
| Server state | TanStack Query | Cache keys from a factory, never inline arrays |
| Validation | Zod, one file per resource | Same schema validates HTTP and types the client |
| DB | PostgreSQL + **postgres-js** | Hand-written SQL. No ORM unless `.ai/PROJECT.md` says otherwise |
| Auth | JWT httpOnly cookie (`jose` or equivalent) | Session on the server; the client never invents identity |
| Jobs | `jobs` table + handlers | Services enqueue; worker or cron runs handlers |
| Storage | Object store (Blob, S3, …) | Files not in Postgres |
| AI | Optional SDK behind a service | Not a CRUD slice |

Route handlers: `export const runtime = "nodejs"` when using postgres-js (not Edge-safe).

If the target already uses Nest, Remix, or Prisma, **keep these layers** and swap implementations. Do not collapse service into repository or put SQL in routes.

## Core principle: one job per layer

```
Component
  → Query hook          (TanStack; keys from cache.ts)
    → FE controller     (typed fetch via apiRequest)
      → HTTP
        → Route         (runHandler + Request/Response only)
          → BE controller  (Zod.parse + getSession)
            → Service      (auth, ownership, business rules)
              → Repository (SQL, rows or null)
                → Postgres
```

The **schema** sits beside the pipeline. Both FE and BE import `src/shared/domain/{resource}/{resource}.schema.ts`. That file is the contract.

| Layer | Owns | Forbidden |
|---|---|---|
| Schema | Zod shapes + DTOs + `toXDTO(row)` | Side effects, SQL |
| Repository | One table, parameterized SQL | Throws, auth, mapping to wire JSON |
| Service | Business rules, ownership, transactions | `Request`, SQL on unrelated tables, raw `Error` |
| BE controller | `Schema.parse`, `getSession`, call service | SQL, business rules |
| Route | `runHandler`, parse URL/body into `unknown` | Validation, auth, DB |
| FE controller | URL + DTO in/out | React, query keys |
| Cache | Query key factory | Fetch, UI |
| Queries | React Query hooks | `fetch`, inline keys |
| Component | Render | `fetch`, controller imports, inline keys |

If a change in layer A always forces a change in layer B, they are mixed. Split.

## Folder layout

```
src/
  app/
    (app)/                    # authenticated product UI (or admin/)
    (public)/                 # optional marketing / tenant public pages
    api/{resource}/route.ts   # thin HTTP glue
    auth/                     # sign-in pages
  auth/                       # getSession, magic-link or password issuance
  client/
    api/{resource}/           # FE controller + cache + queries
    components/               # feature UI
  components/                 # shared UI (ui/ = shadcn)
  db/
    client.ts                 # postgres-js singleton
    migrate.ts
    migrations/NNNN_name.sql
  lib/                        # cross-cutting helpers, grouped by theme
  server/{resource}/          # repository + service + controller + container
  shared/
    common/                   # pagination, coerce helpers
    domain/{resource}/        # Zod contract
```

Auth in three places on purpose:

- `src/auth/` — read/write the session cookie
- `src/app/auth/` — pages and route handlers for sign-in
- `src/server/auth/` — only if auth itself is a resource slice (credentials, sessions)

Jobs in two places:

- `src/lib/jobs/` — enqueue + run-due loop
- `src/server/jobs/handlers/` — one file per job type

Non-CRUD server folders (`email/`, `audit-log/`, platform admin, AI) may skip controller + route. Do not force four files onto a service with no HTTP surface.

## Multi-tenancy

- Tenant root is **org**. Users may own or belong to many orgs.
- Tenant tables: `org_id uuid NOT NULL REFERENCES orgs(id) ON DELETE CASCADE` plus an index on `(org_id, ...)`.
- Every repository query on those tables includes `WHERE org_id = ${orgId}`.
- Ownership is checked in the **service** (org belongs to `session.user_id`, or membership exists). Never trust a client-supplied `org_id` alone.
- Unauthorized access returns **not found** (same 404). Do not leak that the row exists.

Typical surfaces: product UI under `/app` or `/admin`; optional platform ops under `/superadmin` with `role: platform_admin`.

## Adding a resource

Singular kebab-case name (`org`, `project`, `invoice`):

```
src/db/migrations/NNNN_create_{resource}.sql
src/shared/domain/{resource}/{resource}.schema.ts
src/server/{resource}/{resource}.repository.ts
src/server/{resource}/{resource}.service.ts
src/server/{resource}/{resource}.controller.ts
src/server/{resource}/{resource}.errors.ts
src/server/{resource}/container.ts
src/app/api/{resource}/route.ts
src/app/api/{resource}/[id]/route.ts
src/client/api/{resource}/{resource}.controller.ts
src/client/api/{resource}/{resource}.cache.ts
src/client/api/{resource}/{resource}.queries.ts
```

Then a page that imports **only** the query hooks.

## When not to split

- Single-table CRUD with one ownership check: a short service wrapping the repo is enough.
- Date formatting, slugify, env: `src/lib/`. No repository.
- Multi-statement writes that must be atomic: one service method inside `sql.begin`.
- Three similar lines beat a premature helper.

## Path aliases

| Alias | Maps to |
|---|---|
| `@/*` | `src/*` |
| `@/server/*` | `src/server/*` |
| `@/client/*` | `src/client/*` |
| `@/shared/*` | `src/shared/*` |
| `@/lib/*` | `src/lib/*` |

Never relative-import across those boundaries.

## Next

1. [Backend layers](./01-backend.md)
2. [Frontend layers](./02-frontend.md)
3. [Schemas](./03-schema.md)
4. [Conventions](./04-convention.md)
5. [Bootstrap for agents](./05-bootstrap-for-agents.md)
