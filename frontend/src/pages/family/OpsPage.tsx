import {
  Activity, AlarmClock, CircleX, Gauge, ListChecks, MessageCircle, Sparkles, type LucideIcon,
} from "lucide-react";
import { useEffect, useState } from "react";
import { api, ApiError } from "../../api";
import { whenText } from "../../time";
import type { OpsMetrics } from "../../types";
import { Card, ErrorNote, Loading, PageHeader, Stat, Stats, Table } from "../../ui";

// S9, requirement 8: is everything running, how fast is the API, what did each AI call cost,
// and what failed. Every number is counted (llm_calls, outbound_messages, request_counts,
// worker_status), none is an estimate. For the earner only: the API refuses anyone else.

function ms(value: number | null): string {
  return value === null ? "–" : `${Math.round(value)} ms`;
}

// "$0.0123 of $0.25": what the AI has cost today, and what it may.
function spentToday({ cost_today_usd: cost, daily_budget_usd: budget }: OpsMetrics): string {
  return `$${cost.toFixed(4)}${budget === null ? "" : ` of $${budget.toFixed(2)}`}`;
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
    const load = () => api<OpsMetrics>("/ops/metrics")
      .then((found) => { setMetrics(found); setError(null); })
      .catch((e) => setError(e instanceof ApiError ? e.detail : "Couldn't load the numbers"));
    load();
    const timer = setInterval(load, 30_000);
    return () => clearInterval(timer);
  }, []);

  return (
    <>
      <PageHeader title="Ops">Whether everything is running, how long it takes, what the AI costs, and what failed.</PageHeader>
      <ErrorNote>{error}</ErrorNote>
      {!metrics && !error && <Loading />}
      {metrics && !error && <Metrics m={metrics} />}
    </>
  );
}

function Metrics({ m }: { m: OpsMetrics }) {
  const { all_requests: all, worker } = m;
  const failed = worker.failed_steps.join(", ");
  const usedUp = m.daily_budget_usd !== null && m.cost_today_usd >= m.daily_budget_usd;
  return (
    <div className="stack">
      <Card title="Reminders" hint="The worker looks for due reminders once a minute." icon={AlarmClock}>
        <Stats>
          <Stat value={worker.running ? "Running" : "Stopped"} label="the worker" tone={worker.running ? undefined : "bad"} />
          <Stat value={worker.last_round_at ? whenText(worker.last_round_at) : "–"} label="last round" />
          <Stat value={ms(worker.took_ms)} label="the round took" />
          <Stat value={failed || "None"} label="steps that failed in it" tone={failed ? "bad" : undefined} />
        </Stats>
      </Card>
      <Card title="Requests" hint="To the API, in the last 24 hours" icon={Gauge}>
        <Stats>
          <Stat value={all.requests.toLocaleString()} label="requests" />
          <Stat value={all.errors} label="failed on our side" tone={all.errors ? "bad" : undefined} />
          <Stat value={ms(all.avg_ms)} label="average time" />
          <Stat value={all.slow} label="took 1 second or longer" />
        </Stats>
        {m.routes.length > 0 && (
          <Table numbers heads={["To look at first", "Requests", "Failed", "Average", "Slowest"]}
                 rows={m.routes.map((r) => ({
                   key: r.route, cells: [r.route, r.requests, r.errors, ms(r.avg_ms), ms(r.max_ms)],
                 }))} />
        )}
      </Card>
      <Card title="AI calls" hint="Claude Haiku 5.5" icon={Sparkles}>
        <Stats>
          <Stat value={m.llm_calls} label="calls" />
          <Stat value={ms(m.latency_ms_avg)} label="average latency" />
          <Stat value={ms(m.latency_ms_p50)} label="p50 latency" />
          <Stat value={ms(m.latency_ms_p95)} label="p95 latency" />
          <Stat value={m.input_tokens.toLocaleString()} label="tokens in" />
          <Stat value={m.output_tokens.toLocaleString()} label="tokens out" />
          <Stat value={`$${m.cost_usd.toFixed(6)}`} label="total cost" />
          <Stat value={spentToday(m)} label={usedUp ? "spent today: no more AI until midnight" : "spent today"} tone={usedUp ? "bad" : undefined} />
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
