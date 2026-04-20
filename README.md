# Insurance Verification Agent

## Overview

The **Insurance Verification Agent** is a small **FastAPI** backend that performs **deterministic, AI-assisted** verification for **Durable Medical Equipment (DME)** orders using local fixtures. Given an order (patient, HCPCS, diagnosis codes, provider NPI), it returns a **decision**, **confidence**, **required follow-up actions**, a **human-readable reasoning trace**, **citations** into policy markdown, and a lightweight **cost placeholder**.

The design target is **decision support**, not autonomous adjudication. Outputs are structured so a **customer service representative (CSR)** or downstream workflow can review **what was checked**, **what was found**, and **what to do next** without reverse-engineering opaque model behavior. The agent runs a **fixed sequence** of steps (PECOS, eligibility, coverage retrieval, rule-based synthesis) with **no LangChain-style autonomous tool loop**—behavior stays **bounded, testable, and repeatable** on the same inputs.

For a deeper walkthrough of tradeoffs, threat model, retrieval, and scaling notes, see **`ARCHITECTURE.md`**.

## Features

- **Deterministic agent pipeline**: PECOS → eligibility → coverage retrieval → decision synthesis (`backend/services/agent.py`).
- **Explainable reasoning trace**: step-by-step narrative with explicit references to mock sources and top policy documents where applicable.
- **Citation-backed decisions**: capped list of `{source, excerpt}` pairs from retrieved LCD/NCD-style markdown.
- **Prompt-injection-aware document handling**: suspicious instruction-like lines are sanitized for scoring/chunking; suspicious docs are flagged; manual review can be recommended when signals warrant it.
- **Evaluation harness** (`backend/eval.py`): regression-oriented metrics (subset decision accuracy, citation validity heuristics, failure tracking, operational rates, decision distribution).

## Architecture Summary

- **Tools** (clear boundaries):
  - `check_pecos` — provider NPI enrollment / mock PECOS table (`test_data/mock_responses.json`).
  - `check_eligibility` — patient eligibility / mock payer fields (same file).
  - `search_coverage_docs` — heuristic, deterministic retrieval over `test_data/coverage_docs/` (policy filenames only; stale penalties; section-focused excerpts).
- **Retrieval**: local markdown corpus, rule-based scoring (not embedding-based), deterministic sorting.
- **Decision logic**: explicit gates (enrollment, active coverage, strong top-doc score, prior-auth branch) producing `APPROVED`, `APPROVED_WITH_CONDITIONS`, `NEEDS_MORE_INFO`, or `REJECTED`.

See **`ARCHITECTURE.md`** for design rationale, limitations, and future work.

## Project Structure

```text
insurance-verification-agent/
├── backend/
│   ├── app/              # FastAPI (main.py)
│   ├── services/       # verify_order agent
│   ├── tools/          # PECOS, eligibility, coverage search
│   ├── tests/
│   ├── eval.py         # evaluation harness
│   ├── requirements.txt
│   └── Dockerfile
├── test_data/          # mock responses, orders, coverage markdown
├── docker-compose.yml
├── ARCHITECTURE.md
└── README.md
```

## Getting Started

### 1. Requirements

- **Docker** and **Docker Compose** (recommended path)
- **Optional**: Python **3.11+** (or 3.12) for local development without containers

### 2. Run with Docker (recommended)

From the repository root:

```bash
docker compose up --build
```

The API listens on **http://localhost:8000**.

- Health: `GET http://localhost:8000/`
- Verify: `POST http://localhost:8000/verify`

### 3. Run locally (optional)

From the repository root (so `test_data/` resolves correctly for tools):

```bash
pip install -r backend/requirements.txt
PYTHONPATH=. uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
```

## API Usage

### `POST /verify`

Request body: a JSON **object** (dictionary) representing one order. Non-object JSON (e.g. an array) returns **400**.

**Example request**

```json
{
  "order_id": "O-9001",
  "patient_id": "P-1001",
  "hcpcs_code": "E0601",
  "description": "CPAP device",
  "diagnosis_codes": ["G47.33"],
  "provider_npi": "1234567890",
  "date_of_service": "2026-04-10"
}
```

**Response fields** (all present on success)

| Field | Role |
|--------|------|
| `decision` | One of `APPROVED`, `APPROVED_WITH_CONDITIONS`, `NEEDS_MORE_INFO`, `REJECTED`. |
| `confidence` | Heuristic scalar in `[0, 1]` derived from gate outcomes and evidence strength. |
| `required_actions` | Follow-ups such as obtaining prior auth or verifying missing information. |
| `reasoning_trace` | Human-readable, line-oriented explanation of what was checked and why the decision was reached. |
| `citations` | List of `{ "source": "<doc_id>", "excerpt": "<text>" }` for auditability. |
| `cost_usd` | Placeholder cost signal (function of trace length), not real billing. |

## Frontend (optional demo UI)

A minimal React + TypeScript UI is included under `frontend/` to demonstrate API usage.

### Run frontend

```bash
cd frontend
npm install
npm run dev
```

## Evaluation

From the repository root:

```bash
PYTHONPATH=. python backend/eval.py
```

The harness loads `test_data/orders.json`, runs `verify_order` on each order, and prints a summary plus per-order lines.

**Metrics include** (among others):

- **Decision accuracy** on a small hand-labeled subset of `order_id` → expected decision (not every order is labeled on purpose).
- **Citation validity** heuristic (non-empty fields, minimum excerpt length).
- **Failure rate** (exceptions or missing required top-level response keys).
- **Manual review rate** and **suspicious signal rate** (derived from trace text).
- **Decision distribution** across the four outcomes.
- **Averages**: confidence, placeholder cost, citation counts, reasoning line counts; **strong evidence rate** (confidence ≥ 0.9).

The harness is meant for **regression visibility**, not a claim of clinical or legal ground truth.

## Design Principles

- **Deterministic and bounded execution**: fixed tool sequence; no open-ended agent loop.
- **Explainability over autonomy**: traces and citations first; outcomes are reviewable.
- **Treat policy documents as untrusted input**: sanitize, flag, and recommend escalation when appropriate.
- **Graceful failure handling**: coerce malformed orders where possible; tools return structured errors instead of crashing the process when mocks are missing.

## Limitations

- **Heuristic retrieval** only (no embeddings / reranking in this repo).
- **Simplified policy reasoning**: rules and gates do not encode full LCD/NCD logic graphs.
- **Mock data only**: PECOS, eligibility, and documents are synthetic fixtures for the exercise.
- **Not production-ready**: no real payer integrations, auth, persistence, HA, or full observability stack.

## Future Improvements

- Hybrid retrieval (metadata filters + embeddings) with a **deterministic rerank** stage and explicit “why ranked” diagnostics.
- **Structured policy extraction** (criteria objects) instead of relying primarily on raw excerpts.
- **Better confidence calibration** (separate data completeness vs policy match).
- **Streaming responses** (e.g. SSE) for long traces in a CSR UI.
- **Observability**: structured logs, trace IDs, redacted payload logging, metrics.
- **Richer evaluation**: adversarial document cases, stronger citation tests, containerized E2E tests.

## Conclusion

This project demonstrates a **safe, explainable verification assistant**: deterministic control flow, separated tools, citation-backed outputs, and an eval harness oriented toward **operational review**—not replacing human judgment on coverage decisions.
