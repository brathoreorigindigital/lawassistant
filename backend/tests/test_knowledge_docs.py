"""End-to-end answer tests for POST /ask, grounded in backend/Knowledge Documents.

Runs against a live backend (it needs the Databricks vector index and the Anthropic key),
so start the server first:

    cd backend && uvicorn main:app --port 8000
    pytest tests/test_knowledge_docs.py -v

Env vars:
    LAW_ASSISTANT_BASE_URL   default http://localhost:8000
    LAW_ASSISTANT_TIMEOUT    request timeout in seconds, default 120
    TEST_IDS                 optional comma-separated case ids to run, e.g. "NEP-01,CHEM-03"
"""

from __future__ import annotations

import json
import os
import pathlib

import pytest
import requests

BASE_URL = os.getenv("LAW_ASSISTANT_BASE_URL", "http://localhost:8000").rstrip("/")
TIMEOUT = float(os.getenv("LAW_ASSISTANT_TIMEOUT", "120"))
NO_RESULT = "no result found"
MAX_QUESTION_CHARS = int(os.getenv("MAX_QUESTION_CHARS", "1000"))

_CASES_FILE = pathlib.Path(__file__).with_name("knowledge_doc_test_cases.json")
_ALL_CASES = json.loads(_CASES_FILE.read_text(encoding="utf-8"))["cases"]
_ONLY = {i.strip() for i in os.getenv("TEST_IDS", "").split(",") if i.strip()}
CASES = [c for c in _ALL_CASES if not _ONLY or c["id"] in _ONLY]


@pytest.fixture(scope="session", autouse=True)
def _server_up():
    try:
        requests.get(BASE_URL, timeout=5)
    except requests.RequestException:
        pytest.skip(f"Backend not reachable at {BASE_URL}; start it before running these tests.")


def _ask(question: str) -> requests.Response:
    return requests.post(f"{BASE_URL}/ask", json={"question": question}, timeout=TIMEOUT)


def _resolve_question(case: dict) -> str:
    if case["question"] == "__TOO_LONG__":
        return "What is NEP 2020? " * (MAX_QUESTION_CHARS // 10)
    return case["question"]


def _missing_groups(answer: str, groups: list[list[str]]) -> list[list[str]]:
    text = answer.lower()
    return [g for g in groups if not any(term.lower() in text for term in g)]


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_ask(case: dict):
    resp = _ask(_resolve_question(case))
    expect = case["expect"]

    if expect == "http_400":
        assert resp.status_code == 400, f"expected 400, got {resp.status_code}: {resp.text[:300]}"
        return

    assert resp.status_code == 200, f"HTTP {resp.status_code}: {resp.text[:300]}"
    body = resp.json()
    answer = body.get("answer", "")

    if expect == "no_result":
        assert NO_RESULT in answer.lower(), f"expected 'No result found', got: {answer[:400]}"
        assert not body.get("domains_used"), f"no domain should be credited, got {body.get('domains_used')}"
        return

    # expect == "answer": a grounded answer for content that exists in the source PDF
    assert NO_RESULT not in answer.lower(), (
        f"[{case['source']}] retrieval returned no result for an in-corpus question"
    )
    missing = _missing_groups(answer, case["expected_keywords"])
    assert not missing, (
        f"[{case['source']}] answer is missing expected facts {missing}.\nAnswer: {answer[:600]}"
    )
    assert body.get("domains_used"), "a grounded answer should list the domain(s) it searched"
