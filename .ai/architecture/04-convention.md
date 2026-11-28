# 04 — Conventions: types, SQL, security, jobs, tests

Rules that apply across layers. Layer-specific detail stays in [01](./01-backend.md)–[03](./03-schema.md).

## TypeScript

- Strict. **No `any`.** Boundaries use `unknown` + Zod.
- More than two parameters → one named interface, destructured.
- No inline `{ key: type }` for exported params or returns.
- Discriminated unions for state, not boolean soup (`idle | loading | error | ready`).
- Explicit return types on exported functions.
- `as` casts need a one-line why.

## Naming

| Style | Use |
|---|---|
| `camelCase` | variables, functions, most files |
| `PascalCase` | classes, types, components, enums |
| `UPPER_SNAKE` | constants, error code maps |
| kebab-case | folders, App Router segments |

Slice files: `{resource}.repository.ts`, `{resource}.service.ts`, `{resource}.controller.ts`, `{resource}.errors.ts`, `container.ts`. Frontend: `{resource}.controller.ts`, `{resource}.cache.ts`, `{resource}.queries.ts`.

Booleans: `is*`, `has*`, `should*`, `can*`. Functions: verb-first. Hooks: `use*`.

## Imports

Path aliases only across `@/server`, `@/client`, `@/shared`, `@/lib`. Group: external → internal → relative-in-slice. No unused imports.

## SQL and migrations

- Parameterized `` sql`... ${x}` `` only.
- Transactions: `sql.begin(async (tx) => { ... })`.
- No N+1: `WHERE id = ANY(${ids})` or a join.
- Index every production `WHERE` / `ORDER BY` / FK column. Postgres does not auto-index foreign keys.
- **Forward-only migrations** in `src/db/migrations/NNNN_name.sql`. Never edit an applied file.
- One concern per file. `ADD COLUMN NOT NULL` needs `DEFAULT` or an in-file backfill.
- Prefer a dumped `db/schema.sql` (or equivalent) as the current-shape source of truth; CI should fail on dump drift.
- Destructive SQL (`DROP TABLE`, `DROP COLUMN`) needs explicit authority and a coordinated code deploy.

## Errors and HTTP

`StandardException({ reason, code, status })`. Codes: `{resource}.{snake_case}`.

`runHandler`:

| Thrown | HTTP |
|---|---|
| `StandardException` | `status` + `{ reason, code }` |
| `ZodError` | 400 `{ reason: "invalid", code: "invalid_request" }` |
| anything else | 500 + `notifyError` |

Do not duplicate this in routes. Do not `try/catch` empty.

## Auth and security

- Identity from `getSession()`, not from a body field.
- Re-check org ownership or membership in the service. Middleware headers are not enough.
- Magic-link / invite tokens are separate signing paths from the session JWT.
- Rate-limit auth; generic success on “we emailed you” to avoid account enumeration.
- Never log tokens, secrets, or raw PII in `notifyError`.
- User-provided HTML goes through an escaper / sanitizer.

## Jobs

Services do not send email or call slow third parties inline if the work can fail or run long.

1. Service enqueues (`src/lib/jobs/queue.ts` or equivalent).
2. Row lands in `jobs`.
3. Cron or `pnpm worker` runs due rows.
4. Handler Zod-parses payload, does the work, is idempotent.

Do not put HTTP or React in a handler.

## App surfaces

| Surface | Who | Folder |
|---|---|---|
| Authenticated product | User | `src/app/(app)/` or `src/app/admin/` |
| Public | Anyone | `src/app/(public)/` |
| Platform ops | `platform_admin` | `src/app/superadmin/` (optional) |
| Auth | Sign-in | `src/app/auth/` |

Collapse to `(app)` + `api` if there is one audience.

## UI discipline

- shadcn in `src/components/ui/` — CLI only.
- Toasts for user feedback.
- Loading, empty, error, and permission-denied states on every data screen.

## Tests

- Integration over unit for services: real Postgres.
- Stub email / LLM / object storage at the edge, not inside the service graph.
- Frontend: Query client + router + network mocks, or browser tests against a running app.
- Never use production data to “just check.”

## Checks

```bash
pnpm lint          # or the repo's linter
pnpm tsc --noEmit
# plus migration dump check if you touched SQL
```

Match the file you are in. Do not impose a formatter the repo does not use.

## SRP cheat sheet

| Concern | Layer |
|---|---|
| `Request` / `Response` | Route + `runHandler` |
| Zod parse of HTTP input | BE controller |
| Session present? | BE controller |
| Ownership, rules, mapping | Service |
| SQL | Repository |
| Error codes | `{resource}.errors.ts` |
| URL + fetch | FE controller |
| Query keys | `cache.ts` |
| Server state | `queries.ts` |
| Pixels | Component |
| Form state | RHF + shared Zod schema |

## Next

[Bootstrap for agents](./05-bootstrap-for-agents.md)
