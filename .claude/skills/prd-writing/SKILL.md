---
name: prd-writing
description: Draft or revise a concise product requirements document that states complete intended behavior for developers and stakeholders. Use for "write a PRD", "feature doc", "business requirements for X", or tightening an existing requirements doc.
---

# PRD Writing

Write the shortest document that lets a developer understand the complete intended behavior without reading the chat or guessing product decisions. Default path: `docs/features/<feature-slug>-prd.md` unless the project or user specifies another.

Check existing docs and code first. Ask only about gaps or UX flaws that materially change scope or behavior — at most three questions at a time, with options when useful. Never invent business rules; if asked to draft with gaps, mark each gap in the affected requirement.

After the title, use exactly two sections:

1. **Feature Purpose** — one or two sentences: who benefits, what becomes possible, and why.
2. **List of Features** — flat bullets in user-flow order. Each is a short paragraph describing one capability and its exact rules: who does what, where or when, and what happens. Put conditions, limits, calculations, permissions, defaults, and exceptional states beside the behavior they govern.

Use plain, literal prose. Name actors and objects, keep terms consistent, and connect conditions to outcomes. Replace vague phrases such as "manage" or "handle appropriately" with observable behavior. Include exact UI copy only when the wording is a requirement.

Aim for one screen for a small feature. Cut repetition, background, speculative edge cases, and filler. Omit architecture, API and database design, engineering tasks, rollout plans, and separate acceptance criteria unless requested.

Before saving, read it as a developer unfamiliar with the discussion; resolve anything they would have to guess, then remove every unnecessary sentence.
