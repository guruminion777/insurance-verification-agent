# Architecture

## 1. Overview

The **Insurance Verification Agent** is a small, deterministic backend that answers a single operational question for a Durable Medical Equipment (DME) order: *given an order (patient, HCPCS, diagnoses, provider NPI), what is a defensible verification outcome and why?*

End-to-end, the system:

1. Normalizes the incoming order into a safe internal shape (so malformed input does not crash the pipeline).
2. Looks up **provider enrollment / supplier posture** (mocked PECOS).
3. Looks up **patient eligibility** (mocked payer eligibility).
4. Retrieves **relevant coverage policy text** from a local markdown corpus (LCD/NCD-style synthetic documents).
5. Synthesizes a **decision**, **confidence**, **required follow-up actions**, **human-readable reasoning**, **citations**, and a **cost placeholder**.

The core product goal is not autonomous billing. It is to produce a **fast, inspectable** verification result that a customer service representative (CSR) or downstream workflow can **trust, correct, or escalate** with minimal guesswork. The outputs are intentionally explicit: a trace, citations, and flags when the evidence is thin or the documents look tampered with.

This repository is a **take-home prototype**: it uses local JSON and markdown fixtures instead of live payer/CMS integrations, and it does not claim clinical or legal authority.

---

## 2. Agent design

The agent is implemented as `verify_order(order: dict) -> dict` in `backend/services/agent.py`. It follows a **fixed sequence** on every request:

1. **PECOS** (via `check_pecos`)
2. **Eligibility** (via `check_eligibility`)
3. **Coverage retrieval** (via `search_coverage_docs`)
4. **Decision synthesis** (simple deterministic rules + trace string assembly)

### Why deterministic and fixed-sequence (vs a generic autonomous agent)

A generic “agent loop” (tool-calling until done) is flexible, but for this take-home it creates problems that work *against* the rubric: unbounded steps, harder-to-reason failure modes, flaky tests, and ambiguous accountability when something goes wrong.

This implementation deliberately chooses a **bounded, explicit control flow**:

- **Pros**
  - **Debuggability**: the same order follows the same path; logs/traces map cleanly to code branches.
  - **Explainability**: the CSR can read a short trace that mirrors the implementation order.
  - **Testability**: tools and policy gates can be unit-tested independently; the eval harness can treat the system as a pure function over fixtures.
  - **Safety/cost posture**: no recursive planning loop, no hidden retries, no “surprise” tool fan-out.

- **Cons**
  - **Less flexible**: it will not autonomously decide to fetch additional context (e.g., LCD + NCD + supplier bulletin) unless you extend the code.
  - **Less adaptive**: complex cases that require multi-hop reasoning across many artifacts are not modeled.

This tradeoff is intentional for a take-home with **strict expectations around determinism, inspectability, and operational humility** (i.e., “assist a human,” not “replace adjudication”).

> **Future work:** A hybrid approach could keep a bounded outer loop while allowing *typed* sub-steps (e.g., “fetch secondary policy only when mobility NCD is triggered”), still with explicit caps.

---

## 3. Tool schema design

The system separates verification into three tools rather than one monolithic “verify everything” function.

### `check_pecos(provider_npi: str) -> dict`

- **Purpose**: answer whether the provider NPI is known and enrolled (and whether the mock marks the provider as DME-eligible).
- **Why separate**: enrollment/supplier posture is a different data domain than member benefits and different from policy text retrieval. It changes slowly and is usually a hard gate.

### `check_eligibility(patient_id: str) -> dict`

- **Purpose**: answer whether the patient’s benefits record is present and active, including optional fields like prior authorization flags.
- **Why separate**: eligibility is payer-specific and not inferable from LCD/NCD text alone. Keeping it separate avoids “policy reasoning” accidentally masquerading as benefits facts.

### `search_coverage_docs(hcpcs_code: str, diagnosis_codes: list[str], max_results: int = 5) -> list[dict]`

- **Purpose**: retrieve ranked policy documents and excerpts for scoring and citations.
- **Why separate**: retrieval is the only step dealing with **untrusted document text** and requires different engineering controls (sanitization, staleness, chunking) than tabular lookups.

### When to add a fourth tool vs expanding an existing one

Add a **new tool** when:

- the new capability has a distinct **data source**, **auth boundary**, **rate limit**, or **failure mode** (example: a prior-auth status check against a payer API).

Expand an **existing tool** when:

- you are refining the same domain and same trust boundary (example: extending eligibility parsing with additional optional fields returned by the same mock).

---

## 4. Retrieval design

`search_coverage_docs` implements **heuristic, deterministic** retrieval over `test_data/coverage_docs/*.md`:

- **Local markdown corpus** loaded once at import time.
- **Policy-only filtering**: non-policy files (e.g., inventory README-style content) are excluded by filename rules (LCD/NCD filenames only).
- **Staleness**: documents can be penalized when filenames or content indicate retired/superseded policy.
- **Suspicious instruction-like text**: lines matching a small phrase list are **masked** before scoring/chunking; the document may still be retrieved but is flagged as suspicious.
- **Section-focused chunking**: the returned `chunk_text` prefers regions around headings/keywords like “Coverage Indications” / “Medical Necessity,” falling back to a short prefix of sanitized text.

### Why this is “good enough” for the prototype

It demonstrates the right *engineering seams*: treat documents as untrusted, keep retrieval explainable, and return structured evidence the agent can cite.

### Honest limitation

Heuristic token/heading matching will miss paraphrases, split criteria across sections, and can retrieve the “wrong” LCD for uncommon code overlaps. **Embedding retrieval + a reranker** (still deterministic given a fixed candidate set and a fixed rerank model) would likely improve recall/precision—at the cost of dependency weight, infra complexity, and harder-to-explain ranking behavior.

> **Future work:** hybrid retrieval (metadata/HCPCS filter → embeddings → cross-encoder rerank) with explicit “why ranked” debug fields.

---

## 5. Termination and cost control

### Bounded execution

The agent achieves bounded behavior by construction:

- **Fixed steps** (PECOS → eligibility → retrieval → synthesis).
- **No recursive agent loops** and no tool-selection autonomy.
- **Deterministic branching** on explicit predicates.

### Cost tracking

`cost_usd` is currently derived from a **simple function of trace length** (a lightweight placeholder), not real dollars. In production, this would be replaced by **actual accounting**: model tokens, tool/API calls, retrieval bytes, cache hits/misses, etc.

Even as a placeholder, it keeps the API shape honest: downstream systems can treat cost as a first-class field and swap the estimator without changing the CSR-facing output contract.

---

## 6. Failure handling

The system is defensive about partial/malformed inputs and missing local fixtures.

- **Missing / invalid NPI (`check_pecos`)**: returns a structured “not found” style result; the agent typically ends in **REJECTED** with a trace line explaining the PECOS outcome.
- **Missing patient eligibility (`check_eligibility`)**: structured not-found; agent typically **REJECTED** when eligibility is not active or missing as required by policy rules.
- **Malformed order input**: `_safe_order` coerces unknown shapes/fields to safe defaults so `verify_order` does not throw on missing keys.
- **No relevant coverage docs / weak top score**: the agent can return **NEEDS_MORE_INFO** when coverage evidence is missing or below a “strong evidence” threshold (based on the top document score).
- **Missing or malformed mock data files**: loaders fall back to empty indices where implemented; tools return “not found” style results rather than crashing the interpreter.

The API layer (`POST /verify`) additionally rejects non-object JSON bodies with **400** responses.

**Design intent:** return a **valid response envelope** whenever possible so clients can render UI and workflows consistently, even when the decision is “reject” or “needs more info.”

---

## 7. Prompt-injection threat model

Coverage markdown is modeled as **untrusted external input** (similar to real-world policy PDFs/HTML mirrors: noisy, partially stale, occasionally adversarial).

### Mitigations already implemented

1. **Sanitization before scoring/chunking**: lines containing a small set of instruction-like phrases are replaced with a redaction marker so naive “approve everything” injections do not directly drive scoring text matches in the same way as the surrounding policy prose.
2. **Explicit suspicion signaling + operational nudge**: suspicious documents are flagged in retrieval metadata and echoed into the reasoning trace; the agent can recommend **manual review** when suspicion is present or evidence is weak.

### Limits (be explicit)

- Phrase-based detection is **incomplete** by nature: attackers can rephrase instructions, use unicode tricks, split strings across lines, or embed instructions in tables/images (not represented here).
- Sanitization reduces *direct* influence on naive scoring, but it does not prove **semantic** safety: a clever passage could still bias a human reader.

> **Future work:** stronger mitigations usually look like **structured extraction** (parse allowed sections into normalized criteria objects), **allowlisted citation spans**, or a dedicated **classifier** on “imperative/instruction” spans—plus standard security hygiene for any LLM step if one is introduced later.

---

## 8. Decision policy and explainability

Decisions are currently produced by a small, explicit rule chain (conceptually: gates first, then evidence strength, then prior authorization branching). The implemented policy roughly enforces:

- **PECOS gate**: unknown or not enrolled → **REJECTED**
- **Eligibility gate**: unknown or inactive → **REJECTED**
- **Coverage evidence gate**: if there is no strong top-document score → **NEEDS_MORE_INFO**
- **Prior authorization branch**: if eligibility indicates prior auth is required → **APPROVED_WITH_CONDITIONS**
- Otherwise → **APPROVED**

The response includes:

- **`reasoning_trace`**: human-readable narrative with explicit references to fixture paths and top document IDs/scores where applicable.
- **`citations`**: a small capped list of `{source, excerpt}` pairs for auditability.

This is designed for **CSR review**: the system should make the next action obvious (approve, reject, gather info, obtain PA) and show *where* it looked.

---

## 9. Evaluation methodology

The eval harness (`backend/eval.py`) runs `verify_order` over `test_data/orders.json` and prints aggregate metrics.

It measures:

- **Decision accuracy** on a **small, hand-labeled subset** of `order_id → expected decision` (not every order is labeled; that is intentional to avoid fake precision).
- **Citation validity** heuristic (non-empty source/excerpt and minimum excerpt length).
- **Failure rate** (exceptions or missing required top-level response fields).
- **Operational signals** derived from the trace text:
  - manual review recommendation rate
  - suspicious signal rate (renamed from “citation” language to reflect trace-based detection)
- **Decision distribution** counts across the four outcomes.
- **Averages**: confidence, placeholder cost, citation counts, reasoning line counts.
- **Strong evidence rate** (confidence ≥ 0.9 heuristic).

### What the harness does *not* measure well

- **True clinical/policy correctness** against ground-truth Medicare adjudication (the corpus is synthetic for interview purposes).
- **Generalization** beyond the provided fixtures.
- **Deep medical necessity** reasoning (the agent does not encode full LCD criteria graphs).

### Why it is still useful

It is a practical **regression harness**: if someone changes retrieval scoring, sanitization, or decision gates, these metrics move quickly and point to where trust might have been lost—even when “accuracy” is only defined on a tiny labeled slice.

---

## 10. Scaling considerations

This prototype loads mock JSON and markdown corpora **in-process** and serves requests synchronously.

### ~10,000 requests/day

Likely first pain points:

- **Process model**: multiple workers mean duplicated in-memory doc loads unless shared.
- **CPU-bound retrieval**: heuristic scoring over a growing corpus will eventually dominate latency.

### ~100,000 requests/day

Additional pain points:

- **No queueing/backpressure** and limited observability (no trace IDs, no structured audit log pipeline).
- **No persistent cache** of parsed documents / extracted section indexes.

### First two changes I would make for scale

1. **Move policy storage to a real index** (even a simple on-disk FTS or a managed search service) with explicit versioning and staleness metadata—not `glob("*.md")` per deploy assumption.
2. **Add async job processing + idempotency keys** for verification requests, returning a `request_id` and streaming/progress for human review workflows.

---

## 11. What I would do with 2 more weeks

Concrete, engineering-first follow-ups:

1. **Hybrid retrieval + rerank**: keep deterministic candidate generation, add embeddings/cross-encoder reranking behind a feature flag, and log “why ranked” debug fields.
2. **Structured policy evidence objects**: parse key LCD sections into typed criteria (indications, exclusions, documentation checklist) rather than passing raw markdown blobs into downstream steps.
3. **Real streaming for long traces** (SSE): useful for CSR UI, even if the backend remains deterministic.
4. **Confidence calibration**: separate “data completeness confidence” vs “policy match confidence” instead of a single heuristic scalar.
5. **Better evals**: expand labeled cases, add adversarial doc variants, and add golden tests for retrieval ranking invariants.
6. **Structured logs + trace IDs**: correlate API request → tool outputs → decision JSON in one trace line per stage.
7. **Docker/CI cleanup**: one-command `docker compose` smoke test, plus end-to-end tests that hit `POST /verify` against a container.

---

## Frontend (optional UI layer)

A minimal React + TypeScript frontend is included for demonstration purposes. It allows a user to select a sample order, call the `POST /verify` endpoint, and inspect the returned decision, reasoning trace, and citations.

The frontend is intentionally thin:

- **No business logic** in the client
- **No persistent state** beyond the current page session
- **No decision-making responsibility**; it does not reinterpret or override backend outcomes

All verification logic remains in the backend. The UI is only a lightweight interaction layer—analogous to how a CSR might review and interpret system output in a real workflow.

---

## 12. Conclusion

This prototype optimizes for **bounded behavior, inspectability, and operational safety** over raw autonomy. It makes conservative choices: deterministic control flow, separated tools with clear trust boundaries, heuristic retrieval with explicit suspicion handling, and an eval harness oriented around regressions—not claims of production completeness.

If you shipped something like this internally, the right next step would be tighter integration with real data sources, stronger document normalization, and a review UI that treats the agent as **decision support**, not the decision maker.
