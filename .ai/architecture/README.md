# Layered SaaS architecture

Give this folder to an agent on a **new or existing full-stack SaaS** (`fullstack-saas` profile). It is the source of truth for how to shape code. Do not invent a different layering.

| Doc | What it covers |
|---|---|
| [00 — Overview](./00-overview.md) | Stack, request pipeline, folders, tenancy, adding a resource |
| [01 — Backend](./01-backend.md) | Repository, service, controller, route, container, errors |
| [02 — Frontend](./02-frontend.md) | FE controller, cache keys, query hooks, components |
| [03 — Schema](./03-schema.md) | Zod as the BE↔FE contract, DTOs, pagination, coercion |
| [04 — Conventions](./04-convention.md) | Types, naming, SQL, security, jobs, tests |
| [05 — Bootstrap for agents](./05-bootstrap-for-agents.md) | First-run checklist: glue to implement, first slice, what not to invent |

**Canonical slices:** `org` (tenant root) and `project` (org-scoped CRUD). Copy that pair whenever you add an entity.

**When this does not apply:** `minimal-web` and static/content sites. Do not force repository/service ceremony onto a marketing page.

Durable one-liners also live in `.ai/patterns/`. This folder is the full picture. If they conflict, this folder plus `.ai/PROJECT.md` win for a `fullstack-saas` app.
