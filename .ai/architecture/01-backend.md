# 01 — Backend: repository, service, controller, route

A request hits a route, then a controller, then a service, then a repository. Only the route knows HTTP. Only the repository knows SQL.

Canonical example: `src/server/project/` + `src/app/api/projects/route.ts`. Tenant root: `src/server/org/`.

## Repository — `src/server/{resource}/{resource}.repository.ts`

One table (plus a join table if that table has no meaning alone).

- postgres-js `sql` from `@/db/client`. Parameterized templates only: `` sql`... ${value}` ``. Never concatenate SQL.
- List columns explicitly. No `SELECT *`.
- Return **row shape**: snake_case, `Date` timestamps. Type: `{Resource}Row`.
- Not found → `null` (or empty array). **Never throw.**
- No auth, no ownership, no DTO mapping.
- Tenant tables: `org_id` is a required argument; every `WHERE` includes it.

```ts
import { sql } from "@/db/client";

export type ProjectRow = {
  id: string;
  org_id: string;
  name: string;
  created_at: Date;
};

export class ProjectRepository {
  async findById(id: string): Promise<ProjectRow | null> {
    const rows = await sql<ProjectRow[]>`
      SELECT id, org_id, name, created_at
      FROM projects
      WHERE id = ${id}
      LIMIT 1
    `;
    return rows[0] ?? null;
  }

  async listByOrg(args: {
    org_id: string;
    take: number;
    skip: number;
  }): Promise<ProjectRow[]> {
    return sql<ProjectRow[]>`
      SELECT id, org_id, name, created_at
      FROM projects
      WHERE org_id = ${args.org_id}
      ORDER BY created_at DESC
      LIMIT ${args.take}
      OFFSET ${args.skip}
    `;
  }
}
```

Functions are verb-first: `findById`, `list`, `insert`, `update`, `softDelete`.

## Service — `src/server/{resource}/{resource}.service.ts`

Business logic and authorization live here.

- Constructor-inject repositories (and other services if needed). Wired in `container.ts`.
- Throw `StandardException({ reason, code, status })` only. Never `new Error(...)`.
- Forbidden looks like not found: same code, status 404. Do not tell an attacker the row exists.
- Map rows → DTOs here (`toProjectDTO(row)`). Wire JSON uses ISO strings, not `Date`.
- Multi-statement writes: `sql.begin(async (tx) => { ... })`.
- External failures (email, blob, LLM): `notifyError({ subject, error, context })` fire-and-forget.

```ts
import { StandardException } from "@/lib/standard-exception";
import { toProjectDTO, type ProjectDTO } from "@/shared/domain/project/project.schema";
import { PROJECT_ERROR_CODES } from "./project.errors";
import type { ProjectRepository } from "./project.repository";
import type { OrgRepository } from "@/server/org/org.repository";

export class ProjectService {
  constructor(
    private readonly repo: ProjectRepository,
    private readonly orgRepo: OrgRepository,
  ) {}

  async getById(args: {
    id: string;
    org_id: string;
    user_id: string;
  }): Promise<ProjectDTO> {
    const org = await this.orgRepo.findById(args.org_id);
    if (!org || org.owner_user_id !== args.user_id) {
      throw new StandardException({
        reason: "not_found",
        code: PROJECT_ERROR_CODES.NOT_FOUND,
        status: 404,
      });
    }
    const row = await this.repo.findById(args.id);
    if (!row || row.org_id !== args.org_id) {
      throw new StandardException({
        reason: "not_found",
        code: PROJECT_ERROR_CODES.NOT_FOUND,
        status: 404,
      });
    }
    return toProjectDTO(row);
  }
}
```

Cross-entity data: inject the other **repository or service**. Do not write SQL against a second table inside this repository.

## BE controller — `src/server/{resource}/{resource}.controller.ts`

HTTP lifecycle without knowing HTTP objects.

- Every method takes `unknown`, then `SomeReqSchema.parse(input)`.
- Protected endpoints: `getSession()`; missing session → `StandardException` 401 `auth.unauthorized`.
- Pass `session.user_id` into the service. The client must not be the source of identity.
- Return `Promise<SomeResDTO>`. Explicit return type.
- No SQL. No `Request` / `NextResponse`.

```ts
export class ProjectController {
  constructor(private readonly service: ProjectService) {}

  async list(input: unknown): Promise<ListProjectsResDTO> {
    const session = await getSession();
    if (!session) {
      throw new StandardException({
        reason: "unauthorized",
        code: "auth.unauthorized",
        status: 401,
      });
    }
    const parsed = ListProjectsReqSchema.parse(input);
    return this.service.listByOrg({
      ...parsed,
      user_id: session.user_id,
    });
  }
}
```

Public endpoints (signed unsubscribe token, public widget) skip `getSession` and prove identity another way. Still `Schema.parse`.

## Route — `src/app/api/{resource}/route.ts`

The only file that touches `Request` / `NextResponse` / cookies for this resource.

- Import the singleton from `container.ts`.
- Wrap work in `runHandler`. It maps `StandardException` → `{ reason, code }` + status, `ZodError` → 400, anything else → 500 + `notifyError`.
- Pull query params / JSON body; pass `unknown` to the controller.

```ts
import { projectController } from "@/server/project/container";
import { runHandler } from "@/lib/route-helpers";

export const runtime = "nodejs";

export async function GET(req: NextRequest): Promise<NextResponse> {
  return runHandler(() => {
    const sp = req.nextUrl.searchParams;
    return projectController.list({
      org_id: sp.get("org_id") ?? undefined,
      take: sp.get("take") ?? undefined,
      skip: sp.get("skip") ?? undefined,
    });
  });
}
```

Do not validate here. Do not call the service. Do not catch errors locally.

## Container — `src/server/{resource}/container.ts`

The **only** file in the slice that exports singletons.

```ts
import { orgRepository } from "@/server/org/container";
import { ProjectRepository } from "./project.repository";
import { ProjectService } from "./project.service";
import { ProjectController } from "./project.controller";

export const projectRepository = new ProjectRepository();
export const projectService = new ProjectService(
  projectRepository,
  orgRepository,
);
export const projectController = new ProjectController(projectService);
```

Layer files must not `export const fooController = new FooController()`.

## Errors — `src/server/{resource}/{resource}.errors.ts`

```ts
export const PROJECT_ERROR_CODES = {
  NOT_FOUND: "project.not_found",
} as const;
```

Format: `{resource}.{snake_case}`. The FE switches on `code`. Humans read `reason`.

## Composition rules

| Do | Don't |
|---|---|
| Route → controller from container | Route → service |
| Controller → service | Controller → repository |
| Service → injected repos | Service → `sql` for another table |
| Repository → `sql` | Repository → throw / getSession |

## Next

[Frontend layers](./02-frontend.md)
