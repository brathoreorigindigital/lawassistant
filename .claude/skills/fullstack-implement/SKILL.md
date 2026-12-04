---
name: fullstack-implement
description: >
  Master coordinator for implementing full-stack features in this FastAPI + React law-assistant project.
  Use this skill whenever a feature touches BOTH backend and frontend — new endpoints with matching UI,
  new domains with result display, data model changes that affect both layers, or any end-to-end workflow.
  Trigger when the user says things like "add a full-stack feature", "build [feature] end to end",
  "add [X] to the app", "implement [feature]", or describes a change that clearly needs both an API
  and a UI — even if they don't use the words "backend" or "frontend" explicitly.
  Do NOT use for backend-only or frontend-only changes; use the respective sub-skills instead.
---

# Full-Stack Implementation — Master Coordinator

This skill sequences backend and frontend work so the two layers stay in sync. Follow the phases in order;
each phase builds on the previous one's outputs.

## Phase 0 — Understand the feature

Before writing any code, establish:

1. **What does the user see / do?** (the UI interaction)
2. **What data does the backend produce?** (the API response shape)
3. **Which existing pieces are reused vs new?**
   - Existing endpoint extended, or new endpoint needed?
   - Existing hook extended, or new hook needed?
   - New domain / vector index involved?

Write a one-paragraph summary and confirm with the user if the scope is ambiguous.

## Phase 1 — Backend first

Load and follow **`.claude/skills/backend-implement/SKILL.md`** in full.

Key focus for full-stack work:
- Define the response shape (§5 of backend-implement) **before writing any frontend code** — this is the
  contract between layers.
- Implement the endpoint, run a quick `curl` or HTTP client test to verify the shape, then proceed.
- Note the exact field names in the response — the frontend must mirror them.

**Gate:** do not start Phase 2 until the endpoint returns the correct shape.

## Phase 2 — Frontend second

Load and follow **`.claude/skills/frontend-implement/SKILL.md`** in full.

Key focus for full-stack work:
- Wire state fields to the backend response field names established in Phase 1 (§5 of frontend-implement
  has the mapping table — update it if new fields were introduced).
- Add the new API call to `legalAssistantApi.js` matching the endpoint path and request body from Phase 1.
- Implement loading + error states for the new flow.

**Gate:** do not mark the feature done until the UI renders the live API response correctly.

## Phase 3 — Integration check

Run through this checklist end-to-end:

- [ ] Backend endpoint is reachable and returns the agreed response shape
- [ ] Frontend service call uses the correct path and request body
- [ ] All response fields are consumed (no silent drops)
- [ ] Loading state shows during the async call
- [ ] Error state shows when the backend returns 4xx / 5xx
- [ ] Zero-results / null cases are handled in the UI
- [ ] No secrets committed; `.env` variables documented in `.env.example`
- [ ] CORS is not broken (test from the running frontend origin)

## Coordination rules

**Field naming**: backend uses `snake_case` in JSON; the hook stores them as `camelCase`. The service layer
(`legalAssistantApi.js`) is the right place to rename if needed — keep components and hooks using camelCase.

**New domains**: if the feature introduces a new legal domain, add it to `DOMAIN_CONFIG` on the backend
(Phase 1) AND update any domain-selection UI or domain label maps on the frontend (Phase 2).

**Scope creep**: if the feature grows beyond what was agreed in Phase 0, pause and re-align with the user
rather than silently expanding scope.

## Quick reference: which sub-skill to load when

| Situation | Load |
|-----------|------|
| Writing / changing a FastAPI endpoint | `.claude/skills/backend-implement/SKILL.md` |
| Writing / changing a React component or hook | `.claude/skills/frontend-implement/SKILL.md` |
| Full end-to-end feature | This file (loads both sub-skills sequentially) |
