import { useMemo, useState } from "react";
import { SAMPLE_ORDERS, type SampleOrder } from "./sampleOrders";

type Citation = { source: string; excerpt: string };

type VerifyResponse = {
  decision: string;
  confidence: number;
  required_actions: string[];
  reasoning_trace: string;
  citations: Citation[];
  cost_usd: number;
};

/** Dev server proxies /verify → http://127.0.0.1:8000 (see vite.config.ts). */
const VERIFY_URL =
  import.meta.env.VITE_VERIFY_URL?.trim() || "/verify";

function isRecord(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

function parseVerifyResponse(data: unknown): VerifyResponse | null {
  if (!isRecord(data)) return null;
  const {
    decision,
    confidence,
    required_actions,
    reasoning_trace,
    citations,
    cost_usd,
  } = data;
  if (typeof decision !== "string") return null;
  if (typeof confidence !== "number") return null;
  if (!Array.isArray(required_actions)) return null;
  if (typeof reasoning_trace !== "string") return null;
  if (!Array.isArray(citations)) return null;
  if (typeof cost_usd !== "number") return null;
  if (!required_actions.every((x) => typeof x === "string")) return null;
  const cites: Citation[] = [];
  for (const c of citations) {
    if (!isRecord(c)) return null;
    if (typeof c.source !== "string" || typeof c.excerpt !== "string")
      return null;
    cites.push({ source: c.source, excerpt: c.excerpt });
  }
  return {
    decision,
    confidence,
    required_actions: required_actions as string[],
    reasoning_trace,
    citations: cites,
    cost_usd,
  };
}

export default function App() {
  const [selectedId, setSelectedId] = useState<string>(
    SAMPLE_ORDERS[0]?.order_id ?? ""
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<VerifyResponse | null>(null);

  const selectedOrder: SampleOrder | undefined = useMemo(
    () => SAMPLE_ORDERS.find((o) => o.order_id === selectedId),
    [selectedId]
  );

  async function verifyOrder() {
    setError(null);
    setResult(null);
    if (!selectedOrder) {
      setError("No order selected.");
      return;
    }
    setLoading(true);
    try {
      const res = await fetch(VERIFY_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(selectedOrder),
      });
      const text = await res.text();
      let data: unknown = null;
      try {
        data = text ? JSON.parse(text) : null;
      } catch {
        setError(`Invalid JSON from server (HTTP ${res.status}).`);
        return;
      }
      if (!res.ok) {
        let detail: string;
        if (isRecord(data) && data.detail != null) {
          detail =
            typeof data.detail === "string"
              ? data.detail
              : JSON.stringify(data.detail);
        } else {
          detail = JSON.stringify(data);
        }
        setError(`Request failed (HTTP ${res.status}): ${detail}`);
        return;
      }
      const parsed = parseVerifyResponse(data);
      if (!parsed) {
        setError("Response did not match the expected verify payload shape.");
        return;
      }
      setResult(parsed);
    } catch (e) {
      const msg = e instanceof Error ? e.message : String(e);
      setError(
        `Network error: ${msg}. Is the API running (and dev proxy configured)?`
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <h1>Insurance Verification Agent</h1>
      <p className="lead">
        Select a sample DME order and call the local FastAPI{" "}
        <code>POST /verify</code> endpoint. Results show decision, trace, and
        citations for quick evaluation.
      </p>

      <div className="card">
        <label htmlFor="order-select">Sample order</label>
        <select
          id="order-select"
          value={selectedId}
          onChange={(e) => setSelectedId(e.target.value)}
        >
          {SAMPLE_ORDERS.map((o) => (
            <option key={o.order_id} value={o.order_id}>
              {o.order_id} — {o.hcpcs_code} ({o.patient_id})
            </option>
          ))}
        </select>
        <div className="row">
          <button type="button" onClick={verifyOrder} disabled={loading}>
            Verify Order
          </button>
          {selectedOrder ? (
            <span className="muted">
              NPI {selectedOrder.provider_npi} · HCPCS{" "}
              {selectedOrder.hcpcs_code}
            </span>
          ) : null}
        </div>
      </div>

      {loading ? (
        <div className="banner loading" role="status">
          Calling backend…
        </div>
      ) : null}

      {error ? (
        <div className="banner error" role="alert">
          {error}
        </div>
      ) : null}

      {result ? (
        <div className="card">
          <h2 style={{ marginTop: 0, fontSize: "1.1rem" }}>Result</h2>
          <dl className="result-grid">
            <dt>decision</dt>
            <dd>{result.decision}</dd>
            <dt>confidence</dt>
            <dd>{result.confidence}</dd>
            <dt>cost_usd</dt>
            <dd>{result.cost_usd}</dd>
            <dt>required_actions</dt>
            <dd>
              {result.required_actions.length
                ? result.required_actions.join("; ")
                : "(none)"}
            </dd>
            <dt>reasoning_trace</dt>
            <dd className="pre">{result.reasoning_trace}</dd>
            <dt>citations</dt>
            <dd>
              {result.citations.length === 0 ? (
                <span className="muted">(none)</span>
              ) : (
                <ul className="citations">
                  {result.citations.map((c, i) => (
                    <li key={`${c.source}-${i}`}>
                      <div className="cite-source">Source: {c.source}</div>
                      <div className="pre">{c.excerpt}</div>
                    </li>
                  ))}
                </ul>
              )}
            </dd>
          </dl>
        </div>
      ) : null}
    </>
  );
}
