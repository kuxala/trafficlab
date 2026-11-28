# 03 — Schema: one contract, two runtimes

Zod schemas in `src/shared/domain/{resource}/` are imported by the backend (parse HTTP input) and the frontend (types). Change the schema once; both ends move.

Canonical example: `src/shared/domain/project/project.schema.ts`. Shared pagination: `src/shared/common/schemas.ts`.

## Files

| File | Purpose |
|---|---|
| `{resource}.schema.ts` | Default — authenticated API |
| `{resource}.public.schema.ts` | Unauthenticated / public endpoints (optional) |

## Naming

| Kind | Schema | Inferred type |
|---|---|---|
| Entity on the wire | `{Entity}DTOSchema` | `{Entity}DTO` |
| Request | `{Action}{Entity}ReqSchema` | `{Action}{Entity}ReqDTO` |
| Response | `{Action}{Entity}ResSchema` | `{Action}{Entity}ResDTO` |

Examples: `CreateProjectReqSchema`, `ListProjectsResSchema`, `ProjectDTO`.

Always export schema and type together. No anonymous `{ key: type }` on public functions.

## Wire shape vs DB row

| | Repository row | DTO |
|---|---|---|
| Timestamps | `Date` | ISO string (`z.string().datetime()`) |
| Field names | snake_case (match SQL) | snake_case (same as SQL unless PROJECT.md says camelCase on the wire) |
| Mapping | — | `to{Entity}DTO(row)` at the **service** boundary |

Do not send `Date` over JSON and hope. Do not map in the repository.

```ts
export const ProjectDTOSchema = z.object({
  id: z.string().uuid(),
  org_id: z.string().uuid(),
  name: z.string().min(1).max(120),
  created_at: z.string().datetime(),
});
export type ProjectDTO = z.infer<typeof ProjectDTOSchema>;

export function toProjectDTO(row: ProjectRow): ProjectDTO {
  return {
    id: row.id,
    org_id: row.org_id,
    name: row.name,
    created_at: row.created_at.toISOString(),
  };
}
```

If `toXDTO` needs the row type, it may import `{Resource}Row` from the repository. Keep the mapper in the schema file so FE and BE share one function.

## Pagination

```ts
import {
  PaginationReqSchema,
  PaginationResSchema,
} from "@/shared/common/schemas";

export const ListProjectsReqSchema = PaginationReqSchema.extend({
  org_id: z.string().uuid(),
  search: z.string().optional(),
});
export type ListProjectsReqDTO = z.infer<typeof ListProjectsReqSchema>;

export const ListProjectsResSchema = PaginationResSchema.extend({
  items: z.array(ProjectDTOSchema),
});
export type ListProjectsResDTO = z.infer<typeof ListProjectsResSchema>;
```

`PaginationReqSchema`: `take` (1–100, default 20), `skip` (default 0), both coerced from strings. `PaginationResSchema`: `total`.

Strip pagination for exports:

```ts
ListProjectsReqSchema.omit({ take: true, skip: true });
```

Every list endpoint paginates. No unbounded “fetch all” without an explicit cap.

## Coercion: path and query vs body

Query and path params arrive as **strings**. Use coerce there.

| Location | Numbers / booleans |
|---|---|
| Query / path | `z.coerce.number()`, `coerceBoolean()` |
| JSON body | `z.number()`, `z.boolean()` |

Do not `z.coerce.number()` on a JSON body field — that hides client bugs.

## Enums

TypeScript enum + `z.nativeEnum`. Never `z.enum(["a", "b"])` as the source of truth.

```ts
export enum ProjectStatusEnum {
  Active = "active",
  Archived = "archived",
}
export const ProjectStatusSchema = z.nativeEnum(ProjectStatusEnum);
```

In SQL, prefer `text` + `CHECK` over a Postgres enum (easier to extend). Name a native PG enum `{table}_{column}_enum` if you must use one.

## Composition

| Method | Use |
|---|---|
| `.extend` | Add fields |
| `.pick` / `.omit` | Subset |
| `.partial` | PATCH-style optional fields |
| `.refine` / `.superRefine` | Cross-field rules |
| `.discriminatedUnion` | Variant payloads |

Derive from the entity schema. Do not duplicate the same email/uuid rules in three files.

## Validation happens once

Parse at the BE controller (`Schema.parse(input)`). The FE may parse before submit for UX; the server never trusts that.

Do not re-validate inside the service for shapes the controller already parsed. Do validate **new** boundaries: webhook payloads, LLM JSON, job payloads (Zod-parse in the job handler).

## Next

[Conventions](./04-convention.md)
