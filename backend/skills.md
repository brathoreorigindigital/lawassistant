# Backend Skills

This document captures the current backend capabilities, operational knowledge, and recommended extension points for the LawAssistant service.

## Core Stack

- FastAPI for HTTP API
- Databricks Vector Search for retrieval
- Anthropic Claude for answer generation
- Pydantic for request validation
- Python Dotenv for local environment loading

## Current Capability

### Endpoint

- POST /ask (agentic, routes to domain indexes via tool calls)

### Input Schema

- question: string

### Response Behavior

- Returns a legal answer based on retrieved vector context.
- Returns sources when available in the index schema.
- LLM provider is chosen by `LLM_PROVIDER`: `databricks` (default, Model Serving endpoint in
  `DATABRICKS_LLM_ENDPOINT`) or `anthropic`.
- **No-match guardrail**: Databricks `similarity_search` always returns its top-N nearest rows even
  when none of them are actually relevant to the question — an empty index result set never happens
  just because the topic isn't covered. To avoid the LLM answering from irrelevant retrieved context
  (or its own general knowledge), every retrieval call passes `score_threshold` (env
  `VECTOR_SEARCH_SCORE_THRESHOLD`, default `0.5`) so Databricks drops weak matches server-side. When a
  query has nothing relevant in the index, the search legitimately returns zero rows and the endpoint
  short-circuits **before** calling the LLM, returning:
  - `{"answer": "No result found", "sources": [], "domains_used": []}`
  - Applies to per-domain tool calls inside `/ask` (marked `[DOMAIN NO_RELEVANT_DATA]`).
    For `/ask`, the check is enforced in code (`_run_agent`), not just the prompt: Claude is forced to
    call a search tool on the first turn (`tool_choice: any`), and if no domain search actually returned
    relevant data, the deterministic "No result found" message is returned regardless of what Claude's
    own final answer text says.
  - **Belt-and-suspenders text check**: a domain can return a weak/irrelevant match that passes
    `score_threshold` as a false positive, so `domains_used` alone isn't a reliable signal. `_looks_like_no_result()`
    (in `main.py`) normalizes the model's answer — stripping markdown emphasis, headers, and blockquote
    markers — and checks whether "no result found" appears anywhere in it, not just as an exact prefix.
    If Claude admits no result/out-of-scope anywhere in its answer and then (against its system prompt)
    keeps going with a speculative answer anyway, the whole thing is discarded and only the fixed
    `"No result found"` message is returned. Used in `_run_agent`.
  - The system prompt also instructs the model to keep genuine answers short and simple (a few plain
    sentences, no headers/decorative formatting) when real data is found.
  - Tune `VECTOR_SEARCH_SCORE_THRESHOLD` per index — raise it if irrelevant answers still slip through,
    lower it if genuinely relevant questions start getting rejected.

## Retrieval Skill

The backend can:

- Resolve endpoint candidates from:
  - VECTOR_SEARCH_ENDPOINT
  - VECTOR_ENDPOINT_NAME
  - discovered endpoints from Databricks client
- Try multiple vector endpoints until a matching index is found.
- Perform similarity search with a fallback column strategy:
  - first tries [content, source]
  - then falls back to [content] if source is unavailable

## Generation Skill

The backend can:

- Try multiple Anthropic models in order.
- Prefer ANTHROPIC_MODEL when configured.
- Fallback across known model candidates if model access differs by key/account.

## Required Environment Variables

- DATABRICKS_HOST
- DATABRICKS_TOKEN
- VECTOR_INDEX_NAME
- VECTOR_ENDPOINT_NAME (or VECTOR_SEARCH_ENDPOINT)
- ANTHROPIC_API_KEY

Optional:

- ANTHROPIC_MODEL
- VECTOR_SEARCH_SCORE_THRESHOLD (default 0.5; minimum similarity score to treat a retrieved row as relevant)

## Local Run Skill

From project root:

- Activate venv:
  - .venv\Scripts\Activate.ps1
- Install dependencies:
  - .venv\Scripts\python.exe -m pip install -r backend\requirements.txt
- Run backend:
  - cd backend
  - ..\.venv\Scripts\python.exe main.py

## Operational Troubleshooting

### Port in Use (WinError 10048)

- Cause: another process is already bound to port 8000.
- Fix:
  - Find process: Get-NetTCPConnection -LocalPort 8000
  - Stop process: Stop-Process -Id <PID> -Force

### Missing Module Errors

- Ensure dependencies are installed in the same .venv used to run the app.
- Use the absolute .venv python path for pip and execution.

## Safe Extension Ideas

- Add health endpoint (/healthz) for deployment checks.
- Add response schema model for consistent API output.
- Add request logging with correlation IDs.
- Add unit tests for:
  - model candidate ordering
  - endpoint candidate building
  - vector search fallback behavior

## Notes

- The backend currently initializes external clients at import time.
- For large deployments, consider lazy initialization and startup checks.
