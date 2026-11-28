# 05 — Bootstrap for agents

This is the instruction to follow on a **new repo**. Do not summarize the architecture into a different shape. Implement the glue, then the first two slices (`org`, `project`).

## 1. Read first

1. `.ai/PROJECT.md` — facts for *this* repo (names, commands, auth).
2. `.ai/architecture/00-overview.md` through `04-convention.md`.
3. Active profile `.ai/profiles/fullstack-saas.md`.

If PROJECT.md says the tenant column is `workspace_id`, use that everywhere instead of `org_id`. Do not mix names.

## 2. Implement glue — do not invent a parallel stack

Create these (or copy from a known-good kit implementation). Behavior must match the contracts below. Do not replace them with tRPC, server actions for CRUD, Prisma, or inline `fetch` in components unless PROJECT.md explicitly overrides.

| File | Contract |
|---|---|
| `src/db/client.ts` | postgres-js `sql` export; Node only |
| `src/db/migrate.ts` | Applies `src/db/migrations/*.sql` forward-only |
| `src/lib/standard-exception.ts` | `{ reason, code, status }` |
| `src/lib/route-helpers.ts` | `runHandler`: StandardException → JSON+status; ZodError → 400; else 500 + notify |
| `src/lib/notify-error.ts` | Fire-and-forget; no secrets/PII |
| `src/lib/api-request.ts` | `get/post/patch/put/delete`; `:id` path subst; throws `ApiRequestError` |
| `src/lib/query.ts` | `createQueryKeyFactory` + `Matchers` (queryKey, invalidateQueries, updateData) |
| `src/auth/session.ts` | `getSession()` → `{ user_id, email, role } \| null` |
| `src/shared/common/schemas.ts` | `PaginationReqSchema` / `PaginationResSchema` |

Do not export singletons from `*.service.ts` / `*.repository.ts` / `*.controller.ts`. Only `container.ts`.

## 3. First slices

Scaffold **org** (tenant root) then **project** (org-scoped child) using the file list in [00 — Adding a resource](./00-overview.md#adding-a-resource).

Minimum HTTP:

- `GET/POST /api/orgs`, `GET/PATCH /api/orgs/:id`
- `GET/POST /api/projects`, `GET/PATCH/DELETE /api/projects/:id` with `org_id` on list/create

Ownership: service checks org `owner_user_id === session.user_id` (or membership table if PROJECT.md says so). Forbidden = not_found.

## 4. Path aliases

Set tsconfig paths as in [00](./00-overview.md#path-aliases). No relative imports across `@/server`, `@/client`, `@/shared`, `@/lib`.

## 5. Forbidden unless PROJECT.md overrides

- Prisma / Drizzle as the default data layer
- Server actions as the CRUD API
- `fetch` or `useEffect` data loading in components
- Inline query keys
- `any`
- Raw `Error` from services
- `SELECT *`
- Editing applied migrations
- Hand-editing `src/components/ui/*`
- Trusting `org_id` from the client without a service ownership check

## 6. Done when

- `tsc --noEmit` passes.
- `GET /api/projects?org_id=…` returns the list DTO (empty array is fine).
- One UI page lists projects via `useProjectList` only (no controller import).
- A second resource can be added by copying the `project` slice without new infrastructure.

## 7. Existing repo (not greenfield)

Do not rewrite the whole tree. Pick one vertical flow, map it onto these layers, then migrate the next flow. Preserve working auth and deploys. Report what already matches vs what still mixes layers.
