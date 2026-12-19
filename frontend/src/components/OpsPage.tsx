import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import type { OpsMetrics } from "../types";

// S9, requirement 8: every LLM call's latency, tokens and cost, and the error
// counts, straight from the llm_calls and outbound_messages tables.

function ms(value: number | null): string {
  return value === null ? "–" : `${Math.round(value)} ms`;
}

function Breakdown({ title, counts }: { title: string; counts: Record<string, number> }) {
  const entries = Object.entries(counts);
  return (
    <div>
      <h3>{title}</h3>
      {entries.length === 0 ? <p className="muted">None yet.</p> : (
        <table>
          <tbody>
            {entries.map(([key, n]) => (
              <tr key={key}><td>{key}</td><td>{n}</td></tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

export default function OpsPage() {
  const [metrics, setMetrics] = useState<OpsMetrics | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const load = () => api<OpsMetrics>("/ops/metrics").then(setMetrics)
      .catch((e: ApiError) => setError(e.detail));
    load();
    const timer = setInterval(load, 30_000);
    return () => clearInterval(timer);
  }, []);

  if (error) return <p role="alert">{error}</p>;
  if (!metrics) return <p>Loading…</p>;
  const m = metrics;
  return (
    <section>
      <h2>Ops</h2>
      <div className="card">
        <h3>AI calls (Claude Haiku 5.5)</h3>
        <div className="stats">
          <div className="stat"><b>{m.llm_calls}</b><span>calls</span></div>
          <div className="stat"><b>{ms(m.latency_ms_avg)}</b><span>average latency</span></div>
          <div className="stat"><b>{ms(m.latency_ms_p50)}</b><span>p50 latency</span></div>
          <div className="stat"><b>{ms(m.latency_ms_p95)}</b><span>p95 latency</span></div>
          <div className="stat">
            <b>{m.input_tokens.toLocaleString()} / {m.output_tokens.toLocaleString()}</b>
            <span>tokens in / out</span>
          </div>
          <div className="stat"><b>${m.cost_usd.toFixed(6)}</b><span>total cost</span></div>
        </div>
      </div>

      <div className="card">
        <h3>Errors</h3>
        <div className="stats">
          <div className="stat">
            <b className={m.llm_errors ? "badge bad" : ""}>{m.llm_errors}</b>
            <span>failed AI calls</span>
          </div>
          <div className="stat">
            <b className={m.failed_sends ? "badge bad" : ""}>{m.failed_sends}</b>
            <span>failed Telegram sends</span>
          </div>
          <div className="stat"><b>{m.inbound_messages}</b><span>replies received</span></div>
        </div>
      </div>

      <div className="grid">
        <div className="card"><Breakdown title="AI calls by purpose" counts={m.llm_by_purpose} /></div>
        <div className="card"><Breakdown title="AI calls by result" counts={m.llm_by_status} /></div>
        <div className="card"><Breakdown title="Messages by status" counts={m.messages_by_status} /></div>
      </div>
    </section>
  );
}
