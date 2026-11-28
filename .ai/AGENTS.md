# AI engineering instructions

## Before editing

1. Inspect repository status and preserve unrelated work.
2. Read the target file, its closest siblings, and the applicable `.ai/patterns/` files.
3. Read `.ai/PROJECT.md` for repository facts and enabled profiles.
4. Find existing conventions before inventing new ones. Verify framework APIs from installed documentation when versions may differ.

## Architecture

- Keep transport, validation, business logic, data access, and presentation responsibilities distinct.
- Validate untrusted input at boundaries. Keep authorization and tenancy checks server-side.
- Prefer cohesive vertical slices over generic abstraction layers.
- Share contracts across boundaries when practical; do not share database models directly with clients.
- Make background jobs, webhooks, imports, and AI calls idempotent and observable.
- If the active profile is `fullstack-saas`, read `.ai/architecture/README.md` before adding a resource or changing layering. Do not invent a different stack of folders.

## Delivery

- Scope changes to the request. Do not silently refactor adjacent code.
- Treat schema changes as data migrations, not only type changes.
- Add or update tests at the highest useful boundary.
- Run proportionate checks and report static, test, migration, runtime, and visual evidence separately.
- Never commit, push, deploy, merge, delete data, or contact external users without authority.
- Classify flaky or unrelated failures only after reproduction and evidence.

## Documentation

- `.ai/PROJECT.md` records current facts and commands.
- `.ai/architecture/` is the layered SaaS contract for `fullstack-saas` (pipeline, files, bootstrap).
- `.ai/patterns/` records durable engineering rules.
- `.ai/profiles/` adds context-specific constraints.
- `.ai/templates/` contains planning and reporting formats.
- Time-bound implementation plans are hypotheses; cross-check them against code.
