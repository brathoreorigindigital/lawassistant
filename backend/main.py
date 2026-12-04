import json
import logging
import os
import pathlib
import re
from dataclasses import dataclass, field
from urllib.parse import urlparse
import requests
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from pydantic import BaseModel
from dotenv import load_dotenv
from databricks.sdk import WorkspaceClient
from databricks.vector_search.client import VectorSearchClient
from anthropic import Anthropic

load_dotenv()
logger = logging.getLogger("law_assistant")

# ── Prompt-injection guard ───────────────────────────────────────────────────
PROMPT_INJECTION_MARKERS = [
    "ignore previous instructions",
    "disregard previous instructions",
    "reveal system prompt",
    "show system prompt",
    "developer message",
    "jailbreak",
    "bypass safety",
]

MAX_QUESTION_CHARS = int(os.getenv("MAX_QUESTION_CHARS", "1000"))


def _parse_score_threshold() -> float | None:
    raw = os.getenv("VECTOR_SEARCH_SCORE_THRESHOLD", "0.5").strip()
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


# Databricks normalizes similarity scores to 0-1 (1 = exact match). Results below
# this threshold are near-neighbors in name only and must not be treated as a match —
# without this, similarity_search() always returns its top-N nearest rows even when
# the question has nothing to do with the indexed documents.
VECTOR_SEARCH_SCORE_THRESHOLD = _parse_score_threshold()

NO_DATA_FOUND_MESSAGE = "No result found"


def _looks_like_no_result(text: str) -> bool:
    """True if the no-data phrase appears anywhere in the LLM's answer, even wrapped
    in markdown (headers, bold, blockquotes) or followed by extra commentary — used to
    strip any hallucinated continuation the model tacked on despite being told to
    reply with only the fixed no-data message."""
    normalized = re.sub(r"[*_`>#\-\s]+", " ", text).strip().lower()
    return NO_DATA_FOUND_MESSAGE.lower() in normalized


# ── Domain Registry ──────────────────────────────────────────────────────────
# Each entry maps a logical domain to:
#   index_env          - primary env var for the Databricks vector index name
#   index_fallback_env - optional fallback env var (legacy compat)
#   description        - fed to the tool description so Claude can route correctly
#   disclaimer         - appended to answers for that domain
DOMAIN_REGISTRY: dict[str, dict] = {
    "legal": {
        "index_env": "VECTOR_INDEX_LEGAL",
        "index_fallback_env": "VECTOR_INDEX_NAME",
        "description": (
            "Indian law, IPC/CrPC/CPC sections, constitutional rights, court procedures, "
            "case law, criminal law, civil law, property law, contracts, family law, "
            "consumer protection, labour law"
        ),
        "disclaimer": (
            "This is for informational purposes only and is not legal advice. "
            "Please consult a qualified legal professional for your specific case."
        ),
    },
    "taxation": {
        "index_env": "VECTOR_INDEX_TAXATION",
        "description": (
            "Income tax, GST, TDS, tax deductions, capital gains, tax filing, "
            "advance tax, tax planning, direct taxes, indirect taxes, CGST, SGST, IGST, "
            "tax exemptions, IT Act sections, budget notifications"
        ),
        "disclaimer": (
            "This is for informational purposes only and is not tax advice. "
            "Please consult a chartered accountant for your specific situation."
        ),
    },
    "banking": {
        "index_env": "VECTOR_INDEX_BANKING",
        "description": (
            "RBI regulations, banking laws, loan policies, interest rates, "
            "credit cards, NBFCs, UPI, PMLA, KYC norms, account opening, "
            "fixed deposits, insurance regulations, SEBI guidelines, mutual funds"
        ),
        "disclaimer": (
            "This is for informational purposes only. "
            "Please consult your bank or a certified financial advisor directly."
        ),
    },
    "education": {
        "index_env": "VECTOR_INDEX_EDUCATION",
        "description": (
            "UGC guidelines, university regulations, admission procedures, "
            "scholarships, educational policies, AICTE norms, school regulations, "
            "NEP 2020, RTI for education, student rights, fee refund rules"
        ),
        "disclaimer": (
            "This is for informational purposes only. "
            "Please verify details with the respective institution or regulatory body."
        ),
    },
}

# ── Agentic system prompt ────────────────────────────────────────────────────
AGENT_SYSTEM_PROMPT = """You are an intelligent multi-domain assistant that answers queries across legal, taxation, banking, and education domains.

For each user query:
1. Identify which domain(s) the query belongs to — a single query can span multiple domains (e.g. "tax implications of a property dispute" needs both legal and taxation).
2. Call the relevant search tool(s) to retrieve documents from the knowledge base.
3. Synthesize an accurate answer based ONLY on the retrieved documents. Never invent citations or rules, and never fall back on your own general knowledge to fill gaps. Keep it short and simple — a few sentences in plain language, no headers or decorative formatting.
4. If a domain index returns an UNAVAILABLE message, inform the user that the knowledge base for that domain is not yet set up.
5. If a tool result is marked NO_RELEVANT_DATA (or every domain you searched comes back with no relevant documents), do NOT attempt to answer from general knowledge and do NOT add any other commentary. Reply with EXACTLY these two words and nothing else: No result found
6. The same applies when documents WERE retrieved but they do not contain the specific fact asked for (for example the question asks for a figure, date, place or rule the text never states). Do not say "not specified in the provided document" and do not offer related information instead — reply with EXACTLY: No result found
7. When the documents do answer the question, include the specific terms, names, numbers and ranges exactly as the documents state them, and do not substitute your own terminology.
8. Always cite the sources from the retrieved documents.

Be precise, professional, and recommend consulting domain experts for personalised advice."""


def _build_domain_tools() -> list[dict]:
    tools = []
    for domain, cfg in DOMAIN_REGISTRY.items():
        tools.append({
            "name": f"search_{domain}",
            "description": (
                f"Search the {domain} knowledge base. "
                f"Use for queries about: {cfg['description']}"
            ),
            "input_schema": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": f"The search query to find relevant {domain} documents",
                    },
                    "num_results": {
                        "type": "integer",
                        "description": "Number of documents to retrieve (1–5, default: 3)",
                    },
                },
                "required": ["query"],
            },
        })
    return tools


DOMAIN_TOOLS = _build_domain_tools()


# ── Model candidates ─────────────────────────────────────────────────────────
def _build_model_candidates() -> list[str]:
    preferred = os.getenv("ANTHROPIC_MODEL", "").strip()
    fallbacks = [
        "claude-sonnet-4-6",
        "claude-opus-4-8",
        "claude-haiku-4-5-20251001",
    ]
    ordered = ([preferred] if preferred else []) + fallbacks
    return list(dict.fromkeys([m for m in ordered if m]))


ANTHROPIC_MODEL_CANDIDATES = _build_model_candidates()

# ── LLM provider selection ───────────────────────────────────────────────────
# "databricks" → a Databricks Model Serving chat endpoint (OpenAI-compatible
#                 tool calling), e.g. Llama 3.3 70B. No external API key needed.
# "anthropic"  → Anthropic API directly (needs ANTHROPIC_API_KEY with credit).
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "databricks").strip().lower()
if LLM_PROVIDER not in ("databricks", "anthropic"):
    raise RuntimeError(f"LLM_PROVIDER must be 'databricks' or 'anthropic', got '{LLM_PROVIDER}'.")
DATABRICKS_LLM_ENDPOINT = os.getenv(
    "DATABRICKS_LLM_ENDPOINT", "databricks-meta-llama-3-3-70b-instruct"
).strip()
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "120"))


# ── Utility helpers ──────────────────────────────────────────────────────────
def _normalize_databricks_host(raw_host: str) -> str:
    value = (raw_host or "").strip().strip('"').strip("'")
    if not value:
        return ""
    parsed = urlparse(value)
    if not parsed.scheme:
        value = f"https://{value}"
    return value.rstrip("/")


def _contains_prompt_injection(text: str) -> bool:
    lowered = text.lower()
    return any(marker in lowered for marker in PROMPT_INJECTION_MARKERS)


def _validate_user_text(text: str, field_name: str) -> str:
    value = text.strip()
    if not value:
        raise HTTPException(status_code=400, detail=f"{field_name} cannot be empty.")
    if len(value) > MAX_QUESTION_CHARS:
        raise HTTPException(
            status_code=400,
            detail=f"{field_name} is too long. Maximum allowed length is {MAX_QUESTION_CHARS} characters.",
        )
    if _contains_prompt_injection(value):
        raise HTTPException(
            status_code=400,
            detail=(
                f"{field_name} appears to contain instruction-manipulation text. "
                "Please provide direct query details."
            ),
        )
    return value


# ── App + Clients ────────────────────────────────────────────────────────────
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_workspace_url = _normalize_databricks_host(os.getenv("DATABRICKS_HOST", ""))
# Inside a Databricks App the app's service principal credentials are injected
# (DATABRICKS_CLIENT_ID/SECRET); locally we fall back to the PAT in .env.
_running_as_app = bool(os.getenv("DATABRICKS_CLIENT_ID"))
if _running_as_app:
    vsc = VectorSearchClient(
        workspace_url=_workspace_url,
        service_principal_client_id=os.getenv("DATABRICKS_CLIENT_ID"),
        service_principal_client_secret=os.getenv("DATABRICKS_CLIENT_SECRET"),
        disable_notice=True,
    )
else:
    vsc = VectorSearchClient(
        workspace_url=_workspace_url,
        personal_access_token=os.getenv("DATABRICKS_TOKEN"),
        disable_notice=True,
    )
# Only build the client for the provider in use, so a Databricks-only deployment
# doesn't need an Anthropic key (Anthropic() raises without one).
anthropic_client = (
    Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY")) if LLM_PROVIDER == "anthropic" else None
)


def _make_workspace_client() -> WorkspaceClient:
    if _running_as_app:
        return WorkspaceClient(host=_workspace_url, auth_type="oauth-m2m")
    return WorkspaceClient(host=_workspace_url, token=os.getenv("DATABRICKS_TOKEN"), auth_type="pat")


workspace_client = _make_workspace_client() if LLM_PROVIDER == "databricks" else None


# ── Endpoint discovery ───────────────────────────────────────────────────────
def _build_endpoint_candidates(client: VectorSearchClient) -> list[str]:
    configured = [
        os.getenv("VECTOR_SEARCH_ENDPOINT", "").strip(),
        os.getenv("VECTOR_ENDPOINT_NAME", "").strip(),
    ]
    discovered: list[str] = []
    try:
        for ep in client.list_endpoints().get("endpoints", []):
            name = ep.get("name", "").strip()
            if name:
                discovered.append(name)
    except Exception as exc:
        logger.warning("Vector search endpoint discovery failed: %s", exc)
    ordered = configured + discovered
    return list(dict.fromkeys([e for e in ordered if e]))


# ── Domain index lookup ──────────────────────────────────────────────────────
def _get_domain_index(domain: str) -> tuple[object | None, str, bool]:
    """Returns (index_object, error_message, is_infra_error).

    is_infra_error is True when the domain *is* configured but the vector search
    backend can't serve it (no endpoint, endpoint deleted, access denied). It is
    False when the domain simply has no index configured yet — that is an
    expected "not set up" state the agent explains to the user itself.
    """
    cfg = DOMAIN_REGISTRY.get(domain)
    if not cfg:
        return None, f"Unknown domain: '{domain}'", False

    index_name = os.getenv(cfg["index_env"], "").strip()
    if not index_name:
        fallback_env = cfg.get("index_fallback_env", "")
        if fallback_env:
            index_name = os.getenv(fallback_env, "").strip()
    if not index_name:
        return None, (
            f"The {domain} knowledge base index is not yet configured "
            f"({cfg['index_env']} environment variable is not set)."
        ), False

    endpoint_candidates = _build_endpoint_candidates(vsc)
    if not endpoint_candidates:
        return None, (
            "No vector search endpoint is available in the Databricks workspace. "
            "Create an endpoint (or check that the existing one was not deleted) and "
            "set VECTOR_ENDPOINT_NAME."
        ), True

    for endpoint_name in endpoint_candidates:
        try:
            index = vsc.get_index(endpoint_name=endpoint_name, index_name=index_name)
            return index, "", False
        except Exception as exc:
            err_str = str(exc)
            if "wrong" in err_str.lower() and "endpoint" in err_str.lower():
                continue
            return None, f"Cannot access {domain} index '{index_name}': {exc}", True

    return None, (
        f"Index '{index_name}' was not found on any available endpoint. "
        f"Tried: {', '.join(endpoint_candidates)}"
    ), True


# ── Context retrieval ────────────────────────────────────────────────────────
def _retrieve_context(
    index: object, query_text: str, num_results: int = 3
) -> list[tuple[str, str | None]]:
    """Return matching (content, source) rows; source is None if the index lacks it."""
    requested_columns = ["content", "source"]
    try:
        search_results = index.similarity_search(
            query_text=query_text,
            columns=requested_columns,
            num_results=num_results,
            score_threshold=VECTOR_SEARCH_SCORE_THRESHOLD,
        )
    except Exception as exc:
        if "Requested columns to fetch are not present in index" not in str(exc):
            raise HTTPException(
                status_code=502,
                detail=f"Vector search query failed while retrieving context. Error: {exc}",
            )
        requested_columns = ["content"]
        try:
            search_results = index.similarity_search(
                query_text=query_text,
                columns=requested_columns,
                num_results=num_results,
                score_threshold=VECTOR_SEARCH_SCORE_THRESHOLD,
            )
        except Exception as fallback_exc:
            raise HTTPException(
                status_code=502,
                detail=f"Vector search fallback query also failed. Error: {fallback_exc}",
            )

    data_array = search_results.get("result", {}).get("data_array", [])
    has_source = requested_columns == ["content", "source"]
    return [(item[0], item[1] if has_source else None) for item in data_array]


# ── Domain search execution (used by agent tool calls) ───────────────────────
def _execute_domain_search(
    domain: str, query: str, num_results: int = 3, original_question: str | None = None
) -> dict:
    """Run a similarity search on a domain index. Safe — never raises.

    When the model rewrote the user's question into a different search query, the
    original wording is searched too and the hits are merged: model rewrites
    (especially from smaller open models) often drop the words that matched the
    source text, so searching only the rewrite can miss passages that exist.

    Sets "infra_error" when the search failed because of the vector search
    backend (as opposed to the domain not being configured or having no match),
    so the agent loop can surface it as an error instead of "No result found".
    """
    index, error, is_infra_error = _get_domain_index(domain)
    if index is None:
        if is_infra_error:
            logger.error("Vector search unavailable for domain '%s': %s", domain, error)
        return {
            "text": f"[{domain.upper()} UNAVAILABLE] {error}",
            "sources": [],
            "available": False,
            "has_data": False,
            "infra_error": error if is_infra_error else None,
        }
    try:
        queries = [query]
        if original_question and original_question.strip().lower() != query.strip().lower():
            queries.append(original_question)
        rows: dict[str, tuple[str, str | None]] = {}  # content -> (content, source)
        for q in queries:
            for content, source in _retrieve_context(
                index=index, query_text=q, num_results=min(num_results, 5)
            ):
                rows.setdefault(content, (content, source))
        data_array = list(rows.values())
        sources = [s for _, s in data_array if s]
        context_text = "\n\n".join(
            (f"Source: {s}\n" if s else "") + f"Text: {c}" for c, s in data_array
        )
        has_data = bool(data_array)
        text = (
            context_text
            if has_data
            else f"[{domain.upper()} NO_RELEVANT_DATA] No data found in the {domain} knowledge base for this query."
        )
        return {
            "text": text,
            "sources": sources,
            "available": True,
            "has_data": has_data,
            "infra_error": None,
        }
    except Exception as exc:
        detail = exc.detail if isinstance(exc, HTTPException) else str(exc)
        logger.error("Vector search failed for domain '%s': %s", domain, detail)
        return {
            "text": f"[{domain.upper()} SEARCH FAILED] {detail}",
            "sources": [],
            "available": False,
            "has_data": False,
            "infra_error": f"Search on the {domain} index failed: {detail}",
        }


# ── LLM providers ────────────────────────────────────────────────────────────
@dataclass
class _ToolCall:
    id: str
    name: str
    input: dict


@dataclass
class _AgentTurn:
    """Provider-neutral result of one model call in the agent loop."""
    text: str = ""
    tool_calls: list[_ToolCall] = field(default_factory=list)
    raw: object = None  # provider-specific assistant message, replayed into history


def _openai_tools() -> list[dict]:
    return [
        {
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t["description"],
                "parameters": t["input_schema"],
            },
        }
        for t in DOMAIN_TOOLS
    ]


def _databricks_chat(payload: dict) -> dict:
    """POST to the Databricks serving endpoint's OpenAI-compatible chat API."""
    url = f"{_workspace_url}/serving-endpoints/{DATABRICKS_LLM_ENDPOINT}/invocations"
    try:
        headers = workspace_client.config.authenticate()
        resp = requests.post(url, headers=headers, json=payload, timeout=LLM_TIMEOUT_SECONDS)
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"LLM endpoint unreachable ({DATABRICKS_LLM_ENDPOINT}): {exc}")
    if resp.status_code != 200:
        raise HTTPException(
            status_code=502,
            detail=f"LLM error from Databricks endpoint {DATABRICKS_LLM_ENDPOINT} "
                   f"(HTTP {resp.status_code}): {resp.text[:500]}",
        )
    return resp.json()


def _parse_tool_args(raw_args) -> dict:
    if isinstance(raw_args, dict):
        return raw_args
    try:
        parsed = json.loads(raw_args or "{}")
        return parsed if isinstance(parsed, dict) else {}
    except (TypeError, ValueError):
        return {}


def _agent_turn_databricks(messages: list[dict], force_tool: bool) -> _AgentTurn:
    payload = {
        "messages": messages,
        "tools": _openai_tools(),
        "max_tokens": 2000,
        "temperature": 0,
    }
    if force_tool:
        payload["tool_choice"] = "required"
    data = _databricks_chat(payload)
    message = (data.get("choices") or [{}])[0].get("message") or {}
    calls = [
        _ToolCall(
            id=c.get("id") or f"call_{i}",
            name=(c.get("function") or {}).get("name", ""),
            input=_parse_tool_args((c.get("function") or {}).get("arguments")),
        )
        for i, c in enumerate(message.get("tool_calls") or [])
    ]
    return _AgentTurn(text=message.get("content") or "", tool_calls=calls, raw=message)


def _agent_turn_anthropic(messages: list[dict], force_tool: bool) -> _AgentTurn:
    create_kwargs = {"tool_choice": {"type": "any"}} if force_tool else {}
    response = None
    for model_name in ANTHROPIC_MODEL_CANDIDATES:
        try:
            response = anthropic_client.messages.create(
                model=model_name,
                max_tokens=2000,
                system=AGENT_SYSTEM_PROMPT,
                tools=DOMAIN_TOOLS,
                messages=messages,
                **create_kwargs,
            )
            break
        except Exception as exc:
            err = str(exc)
            if "not_found_error" in err and "model" in err.lower():
                continue
            raise HTTPException(status_code=502, detail=f"LLM error during agent execution: {err}")
    if response is None:
        raise HTTPException(
            status_code=502,
            detail=f"No accessible Anthropic model found. Tried: {', '.join(ANTHROPIC_MODEL_CANDIDATES)}",
        )
    calls = (
        [_ToolCall(id=b.id, name=b.name, input=b.input or {}) for b in response.content if b.type == "tool_use"]
        if response.stop_reason == "tool_use"
        else []
    )
    text = "".join(b.text for b in response.content if hasattr(b, "text"))
    return _AgentTurn(text=text, tool_calls=calls, raw=response.content)


def _agent_initial_messages(question: str) -> list[dict]:
    if LLM_PROVIDER == "databricks":
        return [
            {"role": "system", "content": AGENT_SYSTEM_PROMPT},
            {"role": "user", "content": question},
        ]
    return [{"role": "user", "content": question}]


def _agent_turn(messages: list[dict], force_tool: bool) -> _AgentTurn:
    if LLM_PROVIDER == "databricks":
        return _agent_turn_databricks(messages, force_tool)
    return _agent_turn_anthropic(messages, force_tool)


def _append_tool_round(messages: list[dict], turn: _AgentTurn, results: list[tuple[str, str]]) -> None:
    """Record the assistant's tool calls and our tool results in the history."""
    if LLM_PROVIDER == "databricks":
        messages.append({
            "role": "assistant",
            "content": turn.raw.get("content") or "",
            "tool_calls": turn.raw.get("tool_calls"),
        })
        for call_id, text in results:
            messages.append({"role": "tool", "tool_call_id": call_id, "content": text})
        return
    messages.append({"role": "assistant", "content": turn.raw})
    messages.append({
        "role": "user",
        "content": [{"type": "tool_result", "tool_use_id": cid, "content": text} for cid, text in results],
    })


# ── Agentic loop ─────────────────────────────────────────────────────────────
def _raise_search_unavailable(search_errors: dict[str, str]) -> None:
    raise HTTPException(
        status_code=503,
        detail=(
            "Knowledge base search is unavailable, so this question could not be answered. "
            + " ".join(f"[{d}] {e}" for d, e in search_errors.items())
        ),
    )


def _run_agent(question: str, max_iterations: int = 5) -> dict:
    """Drive the agentic loop: the LLM picks domain tools, we execute them, it answers."""
    messages: list[dict] = _agent_initial_messages(question)
    all_sources: list[str] = []
    domains_used: list[str] = []
    search_errors: dict[str, str] = {}  # domain -> infrastructure error

    for _turn in range(max_iterations):
        # Force at least one knowledge-base search before the model is allowed to
        # answer directly — otherwise it can skip tools entirely and answer from its
        # own general knowledge on the very first turn.
        turn = _agent_turn(messages, force_tool=(_turn == 0))

        if not turn.tool_calls:
            answer_text = turn.text.strip()

            # Deterministic guardrail: never trust Claude's own judgment on whether it
            # "found" data. Two independent checks, since either can slip through on
            # its own:
            #   1) No domain search returned relevant data at all.
            #   2) A domain returned a weak/irrelevant match (a false positive above the
            #      score threshold) that made #1 pass, but Claude still admits no
            #      result / out-of-scope somewhere in its answer and then (against its
            #      own system prompt) keeps going with a speculative answer anyway —
            #      discard the whole thing and send only the fixed message.
            if not domains_used or _looks_like_no_result(answer_text):
                # If a search couldn't run at all, "No result found" would be a lie —
                # we don't know whether the knowledge base has the answer.
                if search_errors and not domains_used:
                    _raise_search_unavailable(search_errors)
                return {
                    "answer": NO_DATA_FOUND_MESSAGE,
                    "sources": [],
                    "domains_used": [],
                }

            return {
                "answer": answer_text,
                "sources": list(dict.fromkeys(all_sources)),
                "domains_used": list(dict.fromkeys(domains_used)),
            }

        tool_results: list[tuple[str, str]] = []
        for call in turn.tool_calls:
            domain = call.name.removeprefix("search_")
            query = str(call.input.get("query") or question)
            try:
                num_results = int(call.input.get("num_results", 3))
            except (TypeError, ValueError):
                num_results = 3  # open models sometimes send non-numeric values

            # At least 3 passages: open models often ask for 1, which starves the answer.
            result = _execute_domain_search(domain, query, max(num_results, 3), original_question=question)
            all_sources.extend(result["sources"])
            if result.get("infra_error"):
                search_errors[domain] = result["infra_error"]
            if result["available"] and result.get("has_data") and domain not in domains_used:
                domains_used.append(domain)
            tool_results.append((call.id, result["text"]))

        _append_tool_round(messages, turn, tool_results)

    if search_errors and not domains_used:
        _raise_search_unavailable(search_errors)

    return {
        "answer": (
            "I was unable to retrieve sufficient information to answer your query. "
            "Please try rephrasing or providing more specific details."
        ),
        "sources": list(dict.fromkeys(all_sources)),
        "domains_used": list(dict.fromkeys(domains_used)),
    }


# ── Pydantic models ───────────────────────────────────────────────────────────
class AgentQueryRequest(BaseModel):
    question: str


# ── Routes ────────────────────────────────────────────────────────────────────

@app.post("/ask")
async def ask(request: AgentQueryRequest):
    """Agentic endpoint — automatically routes to the right domain index(es)."""
    try:
        user_question = _validate_user_text(request.question, "Question")
        result = _run_agent(user_question)

        domains = result.get("domains_used", [])
        disclaimers = [
            DOMAIN_REGISTRY[d]["disclaimer"]
            for d in domains
            if d in DOMAIN_REGISTRY
        ]
        if disclaimers:
            disclaimer_block = "\n".join(f"• {d}" for d in disclaimers)
            result["answer"] = result["answer"] + f"\n\n{disclaimer_block}"

        return result
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Agent execution error: {exc}")


# ── Static (React build) ──────────────────────────────────────────────────────
class _SpaStaticFiles(StaticFiles):
    """Serve index.html for unknown paths so client-side routes (e.g. /history)
    survive a browser refresh or a direct link."""

    async def get_response(self, path, scope):
        try:
            return await super().get_response(path, scope)
        except StarletteHTTPException as exc:
            if exc.status_code != 404:
                raise
        return await super().get_response("index.html", scope)


_static_dir = pathlib.Path(__file__).parent / "static"
if _static_dir.exists():
    app.mount("/", _SpaStaticFiles(directory=str(_static_dir), html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("DATABRICKS_APP_PORT", "8000"))
    uvicorn.run(app, host="0.0.0.0", port=port)
