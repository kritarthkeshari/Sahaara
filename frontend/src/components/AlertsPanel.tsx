import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../api";
import type { Alert, Parent } from "../types";

// Open alerts for the family (decided by rules, never by the AI), with an "I've
// seen it" button so the family knows someone has. The chat has the same alerts and
// the same button (ChatBubble). An open SOS also
// rings the full-screen alarm (SosAlarm); acknowledging here counts the same.

// Sent by the SOS alarm after an acknowledge, so this list doesn't wait a minute.
export const ALERTS_CHANGED = "carebridge:alerts-changed";

const KIND_TEXT: Record<Alert["kind"], string> = {
  missed_dose: "Missed dose",
  sos: "SOS",
  unknown_reply: "Reply needs a look",
  low_stock: "Running low",
};

export function alertText(alert: Alert, parents: Parent[]): string {
  const who = parents.find((p) => p.id === alert.parent_id)?.name ?? "Parent";
  if (alert.kind === "low_stock") {
    const days = alert.details.days_left;
    const left = days === 0 ? "runs out today"
      : days == null ? "running out" : `about ${days} day${days === 1 ? "" : "s"} left`;
    return `${KIND_TEXT.low_stock}: ${who}'s ${alert.details.medicine ?? "medicine"} (${left})`;
  }
  const meds = alert.details.medicines?.join(", ");
  const when = alert.details.local_time ? ` at ${alert.details.local_time}` : "";
  return `${KIND_TEXT[alert.kind]}: ${who}${when}${meds ? ` (${meds})` : ""}`;
}

type Props = { familyId: string; parents: Parent[] };

export default function AlertsPanel({ familyId, parents }: Props) {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api<Alert[]>(`/families/${familyId}/alerts?only_open=true`)
      .then(setAlerts)
      .catch((e: ApiError) => setError(e.detail));
  }, [familyId]);

  useEffect(() => {
    load();
    const timer = setInterval(load, 60_000);
    window.addEventListener(ALERTS_CHANGED, load);
    return () => {
      clearInterval(timer);
      window.removeEventListener(ALERTS_CHANGED, load);
    };
  }, [load]);

  async function acknowledge(id: string) {
    await api(`/alerts/${id}/acknowledge`, { method: "POST" });
    load();
  }

  if (error) return <p role="alert">{error}</p>;
  if (alerts.length === 0) return null;
  return (
    <section className="card">
      <h3>Alerts</h3>
      <ul className="alert-list">
        {alerts.map((a) => (
          <li key={a.id} className={`alert-item ${a.kind}`}>
            <div>
              <b>{alertText(a, parents)}</b>
              {a.details.text && <q>{a.details.text}</q>}
              <span className="muted small">{new Date(a.created_at).toLocaleString("en-GB")}</span>
            </div>
            <button onClick={() => acknowledge(a.id)}>I've seen it</button>
          </li>
        ))}
      </ul>
    </section>
  );
}
