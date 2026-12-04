---
name: backend-implement
description: >
  Guidelines for implementing backend features in this FastAPI + Anthropic + Databricks law-assistant project.
  Use this skill whenever adding or modifying a FastAPI endpoint, Pydantic model, Anthropic tool call,
  Databricks vector-search query, domain-routing logic, or any backend security/validation layer.
  Trigger even when the user says things like "add an API route", "wire up the LLM", "query the vector store",
  or "add a new domain" — not just explicit backend mentions.
---

# Backend Implementation Guidelines

This project's backend is a FastAPI ASGI app that routes legal queries through domain-specific Anthropic tool
calls, retrieving grounded context from Databricks Vector Search indexes.

## Architecture at a glance

```
Request → FastAPI endpoint → Pydantic validation
        → Domain router (selects vector index + disclaimer)
        → Databricks Vector Search (retrieval)
        → Anthropic Claude (generation with tool routing)
        → Standardised JSON response
```

## 1. Endpoint conventions

- Define routes in `backend/main.py` (current scale) or a dedicated router module if the file grows past ~300 lines.
- Use `async def` for all endpoints that call external services (Anthropic, Databricks).
- Declare request bodies as Pydantic `BaseModel` subclasses — never use raw `dict` or `Body(...)`.
- Return a typed `dict` matching the standard response shape (see §5).

```python
@app.post("/your-endpoint")
async def your_endpoint(request: YourRequest) -> dict:
    ...
```

## 2. Pydantic models

- One model per request shape; keep field names snake_case.
- Add `Field(...)` descriptions for non-obvious fields — they serve as inline docs.
- Validate at the boundary: don't re-validate internally after Pydantic has accepted the input.

```python
class YourRequest(BaseModel):
    query: str = Field(..., description="User's natural language question")
    domain: str = Field("legal", description="One of: legal, taxation, banking, education")
    session_id: str | None = None
```

## 3. Domain routing

Each domain maps to:
- A Databricks Vector Search **index name**
- A domain-specific **system prompt / disclaimer**
- Optionally a different Anthropic **tool schema**

When adding a new domain, add it to the domain registry dict at the top of the routing function — don't
scatter domain strings throughout the codebase.

```python
DOMAIN_CONFIG = {
    "legal":    {"index": "legal_index",    "disclaimer": LEGAL_DISCLAIMER},
    "taxation": {"index": "tax_index",      "disclaimer": TAX_DISCLAIMER},
    # add new domains here
}
```

## 4. Anthropic client patterns

- Instantiate the client once at module level (`client = anthropic.Anthropic()`).
- Always pass `max_tokens` explicitly.
- Use `tools=` for structured/tool-call responses; use plain `messages=` for conversational turns.
- Extract tool use results before returning — never expose raw `message.content` blocks to the frontend.

Security: before inserting user input into any prompt, run it through the prompt-injection guard already
in the codebase. Do not bypass this step for "simple" queries.

## 5. Standard response shape

All endpoints must return this shape so the frontend service layer can handle them uniformly:

```json
{
  "answer":        "...",
  "sources":       ["source1", "source2"],
  "context":       "...",
  "domains_used":  ["legal"],
  "strategy_plan": null
}
```

- `strategy_plan` is `null` for non-strategy endpoints; include it for `/case-strategy-plan`.
- `sources` must be a list (never null / omitted) — the frontend always renders it.

## 6. Databricks Vector Search

- Use the existing `DatabricksVectorSearchClient` wrapper — don't instantiate a raw client.
- Pass `num_results` explicitly; default to 5 unless the endpoint warrants more.
- Filter by `domain` metadata when querying a shared index.
- If retrieval returns zero results, return a graceful "no relevant sources found" answer rather than
  letting the LLM hallucinate context.

## 7. Security & validation

- **Prompt injection guard**: always sanitise user-supplied strings before inserting into system prompts.
- **Source requirement**: every answer must cite at least one retrieved source; enforce this before
  returning the response.
- **CORS**: the middleware is already configured — don't tighten or loosen it without checking the
  frontend's origin list.
- **Secrets**: load everything from `.env` via `python-dotenv`; never hardcode tokens or URLs.

## 8. Error handling

Return structured errors so the frontend can display them meaningfully:

```python
from fastapi import HTTPException
raise HTTPException(status_code=422, detail="Domain 'xyz' is not supported.")
```

For upstream failures (Anthropic / Databricks timeouts), catch the specific exception, log it, and raise
a 502 with a human-readable `detail`.

## 9. Implementation checklist

Before marking a backend change done:
- [ ] Pydantic model covers all fields
- [ ] Prompt-injection guard applied to user input
- [ ] Response matches standard shape (§5)
- [ ] Zero-results case handled
- [ ] New domain added to `DOMAIN_CONFIG` (if applicable)
- [ ] No secrets hardcoded
- [ ] Endpoint is `async def`
