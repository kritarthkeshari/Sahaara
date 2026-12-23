import { Activity, CircleX, ListChecks, MessageCircle, Sparkles, type LucideIcon } from "lucide-react";
import { useEffect, useState } from "react";
import { api, ApiError } from "../../api";
import type { OpsMetrics } from "../../types";
import { Card, ErrorNote, Loading, PageHeader, Stat, Stats, Table } from "../../ui";

// S9, requirement 8: every AI call's latency, tokens and cost, and the error counts,
// straight from the llm_calls and outbound_messages tables. For the earner only: the API
// refuses anyone else.

function ms(value: number | null): string {
  return value === null ? "–" : `${Math.round(value)} ms`;
}

function Breakdown({ title, icon, counts }: {
  title: string; icon: LucideIcon; counts: Record<string, number>;
}) {
  const entries = Object.entries(counts);
  return (
    <Card title={title} icon={icon}>
      {entries.length === 0 ? <p className="muted">None yet.</p> : (
        <Table numbers rows={entries.map(([key, n]) => ({ key, cells: [key, n] }))} />
      )}
    </Card>
  );
}

export default function OpsPage() {
  const [metrics, setMetrics] = useState<OpsMetrics | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const load = () => api<OpsMetrics>("/ops/metrics").then(setMetrics)
      .catch((e) => setError(e instanceof ApiError ? e.detail : "Couldn't load the numbers"));
    load();
    const timer = setInterval(load, 30_000);
    return () => clearInterval(timer);
  }, []);

  return (
    <>
      <PageHeader title="Ops">What the AI calls cost, how long they took, and what failed.</PageHeader>
      <ErrorNote>{error}</ErrorNote>
      {!metrics && !error && <Loading />}
      {metrics && !error && <Metrics m={metrics} />}
    </>
  );
}

function Metrics({ m }: { m: OpsMetrics }) {
  return (
    <div className="stack">
      <Card title="AI calls" hint="Claude Haiku 5.5" icon={Sparkles}>
        <Stats>
          <Stat value={m.llm_calls} label="calls" />
          <Stat value={ms(m.latency_ms_avg)} label="average latency" />
          <Stat value={ms(m.latency_ms_p50)} label="p50 latency" />
          <Stat value={ms(m.latency_ms_p95)} label="p95 latency" />
          <Stat value={`${m.input_tokens.toLocaleString()} / ${m.output_tokens.toLocaleString()}`} label="tokens in / out" />
          <Stat value={`$${m.cost_usd.toFixed(6)}`} label="total cost" />
        </Stats>
      </Card>
      <Card title="Errors" icon={CircleX}>
        <Stats>
          <Stat value={m.llm_errors} label="failed AI calls" tone={m.llm_errors ? "bad" : undefined} />
          <Stat value={m.failed_sends} label="failed messages" tone={m.failed_sends ? "bad" : undefined} />
          <Stat value={m.inbound_messages} label="replies received" />
        </Stats>
      </Card>
      <div className="grid-3">
        <Breakdown title="AI calls by purpose" icon={Activity} counts={m.llm_by_purpose} />
        <Breakdown title="AI calls by result" icon={ListChecks} counts={m.llm_by_status} />
        <Breakdown title="Messages by status" icon={MessageCircle} counts={m.messages_by_status} />
      </div>
    </div>
  );
}
