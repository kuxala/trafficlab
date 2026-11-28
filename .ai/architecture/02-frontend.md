# 02 — Frontend: controller, cache, queries, components

Four files per resource on the client. Components import **only** `*.queries.ts`.

Canonical example: `src/client/api/project/`.

```
<ProjectList />
  → useProjectList(params)                  queries.ts
    → projectController.list(params)        controller.ts
      → apiRequest GET /api/projects        lib/api-request.ts
        → app/api/projects/route.ts
          → (backend pipeline — see 01)
```

Same DTO types on both ends, from `src/shared/domain/project/project.schema.ts`.

## FE controller — `{resource}.controller.ts`

Typed wrapper around `apiRequest` (`src/lib/api-request.ts`). No React.

- One method per endpoint. Explicit `Promise<ResDTO>`.
- URLs keep `:id` placeholders. `apiRequest` substitutes from the payload and sends leftovers as query (GET) or JSON body.
- No template-literal URLs. No `fetch`. No query keys.

```ts
import { apiRequest } from "@/lib/api-request";
import type {
  DeleteProjectReqDTO,
  DeleteProjectResDTO,
  ListProjectsReqDTO,
  ListProjectsResDTO,
} from "@/shared/domain/project/project.schema";

class ProjectController {
  private api = apiRequest;

  async list(data: ListProjectsReqDTO): Promise<ListProjectsResDTO> {
    return this.api.get("/api/projects", data);
  }

  async delete(data: DeleteProjectReqDTO): Promise<DeleteProjectResDTO> {
    return this.api.delete("/api/projects/:id", data);
  }
}

export const projectController = new ProjectController();
```

`apiRequest` throws `ApiRequestError` with `status`, `code`, `reason` when the server returns a `StandardException` body.

## Cache — `{resource}.cache.ts`

Query key factory. This is the only place keys are defined.

```ts
import { createQueryKeyFactory } from "@/lib/query";
import type {
  ListProjectsReqDTO,
  ListProjectsResDTO,
} from "@/shared/domain/project/project.schema";

export const projectKeys = createQueryKeyFactory("projects").createQueryKeys<
  ListProjectsReqDTO,
  ListProjectsResDTO,
  "list"
>("list");
```

Typical helpers:

- `.queryKey(params)` — pass to `useQuery` / `useSuspenseQuery`
- `.invalidateQueries(queryClient, Matchers.any | params)`
- `.updateData(queryClient, params, updater)` — patch one cached entity

Never write `queryKey: ["projects", "list", params]` in a component or hook.

## Queries — `{resource}.queries.ts`

The only client-api file components import.

| Need | Hook name |
|---|---|
| List (Suspense) | `use{Entity}List` |
| List (conditional / no boundary) | `use{Entity}ListQuery` |
| By id | `use{Entity}ById` / `use{Entity}ByIdQuery` |
| Create / update / delete | `useCreate{Entity}`, `useUpdate{Entity}`, `useDelete{Entity}` |

Always ship **both** Suspense and non-Suspense reads.

```ts
export function useProjectList(params: ListProjectsReqDTO) {
  return useSuspenseQuery({
    queryKey: projectKeys.list.queryKey(params),
    queryFn: () => projectController.list(params),
  });
}

export function useProjectListQuery(params: ListProjectsReqDTO) {
  return useQuery({
    queryKey: projectKeys.list.queryKey(params),
    queryFn: () => projectController.list(params),
  });
}

export function useDeleteProject() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: DeleteProjectReqDTO) =>
      projectController.delete(data),
    onSuccess: () => {
      void projectKeys.list.invalidateQueries(qc, Matchers.any);
    },
  });
}
```

Rules:

- `queryFn` calls the FE controller. Never inline `fetch`.
- Keys come from `cache.ts`. Never inline arrays.
- Mutations: prefer `entityKeys.byId.updateData(...)`. Invalidate the list when you cannot patch. Never `qc.invalidateQueries({ queryKey: ["projects"] })`.
- `useEffect(() => { fetch(...) }, [])` is forbidden.

## Components — `src/client/components/...`

Render. Data from query hooks. Forms: `react-hook-form` + `zodResolver` on the **same** Zod schema as the API.

```tsx
"use client";

import {
  useProjectList,
  useDeleteProject,
} from "@/client/api/project/project.queries";
import { Button } from "@/components/ui/button";

export function ProjectList(props: { orgId: string }) {
  const { data } = useProjectList({ org_id: props.orgId, take: 20, skip: 0 });
  const del = useDeleteProject();

  return (
    <ul>
      {data.items.map((row) => (
        <li key={row.id}>
          {row.name}
          <Button
            onClick={() =>
              del.mutate({ id: row.id, org_id: props.orgId })
            }
          >
            Delete
          </Button>
        </li>
      ))}
    </ul>
  );
}
```

| Do | Don't |
|---|---|
| Import `*.queries.ts` | Import `*.controller.ts` |
| Use `Dialog` / `Select` / `Table` from `@/components/ui` | Hand-roll overlay divs, raw `<select>` |
| Toast library for user feedback | `alert()`, `console.error` for users |
| `"use client"` on hook files | Fetch in a Server Component for mutating lists |

Repo-wide primitives: `src/components/`. Feature screens: `src/client/components/`. Do not edit `src/components/ui/*` by hand.

Server Components are fine for shells, metadata, and first paint. Live lists and mutations go through the query layer so cache invalidation stays consistent.

## Next

[Schemas](./03-schema.md)
