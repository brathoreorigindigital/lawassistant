# Databricks Deployment (single app)

The app deploys as **one** Databricks App: FastAPI serves the API (`POST /ask`) and the built
React frontend from `backend/static` on the same origin, so no CORS or base-URL wiring is needed.

## 1. Build the frontend

```powershell
cd frontend
npm install
npm run build   # vite outDir is ../backend/static
```

`VITE_API_BASE_URL` stays empty (see `frontend/.env.production`) so the UI calls same-origin `/ask`.

## 2. Configure the app

Source folder: `backend/` (`app.yaml`, `main.py`, `requirements.txt`, `static/`).

Environment variables (App settings or `env:` in `app.yaml`):

- `VECTOR_ENDPOINT_NAME` (or `VECTOR_SEARCH_ENDPOINT`)
- `VECTOR_INDEX_LEGAL`, `VECTOR_INDEX_TAXATION`, `VECTOR_INDEX_BANKING`, `VECTOR_INDEX_EDUCATION`
  (`VECTOR_INDEX_NAME` is a fallback for legal)
- `LLM_PROVIDER` — `databricks` (default) or `anthropic`
- `DATABRICKS_LLM_ENDPOINT` — default `databricks-meta-llama-3-3-70b-instruct`
- `ANTHROPIC_API_KEY` / `ANTHROPIC_MODEL` — only when `LLM_PROVIDER=anthropic` (store the key as a secret resource)
- Optional: `VECTOR_SEARCH_SCORE_THRESHOLD`, `MAX_QUESTION_CHARS`, `LLM_TIMEOUT_SECONDS`

`DATABRICKS_HOST` and the app's service-principal credentials are injected by Databricks Apps.
Grant that service principal `CAN_QUERY` on the LLM serving endpoint and access to the vector
search endpoint and indexes.

## 3. Deploy

```powershell
databricks apps create law-assistant
databricks sync .\backend /Workspace/Users/<you>/law-assistant --exclude venv --exclude .env --exclude __pycache__
databricks apps deploy law-assistant --source-code-path /Workspace/Users/<you>/law-assistant
```

## Validation checklist

- Open the app URL: the UI loads and `/history` resolves.
- Ask an in-corpus question (e.g. "What is NEP 2020?") and an off-topic one (expect "No result found").
- Run `backend/tests/test_knowledge_docs.py` with `LAW_ASSISTANT_BASE_URL` pointed at a running backend.
