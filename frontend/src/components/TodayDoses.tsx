import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import type { DoseEvent, DoseStatus, Parent } from "../types";

// Today's doses for one parent, with what happened to each.

export const STATUS_TEXT: Record<DoseStatus, string> = {
  scheduled: "Upcoming",
  reminded: "Reminder sent, waiting for reply",
  taken: "Taken",
  not_taken: "Not taken",
  unconfirmed: "No reply (family alerted)",
  skipped: "Reminder not sent (too late)",
};

const STATUS_TONE: Record<DoseStatus, string> = {
  scheduled: "neutral",
  reminded: "info",
  taken: "ok",
  not_taken: "bad",
  unconfirmed: "bad",
  skipped: "warn",
};

export function doseTime(iso: string, timeZone = "Asia/Kolkata"): string {
  return new Date(iso).toLocaleTimeString("en-GB", {
    hour: "2-digit", minute: "2-digit", timeZone,
  });
}

export default function TodayDoses({ parent }: { parent: Parent }) {
  const [doses, setDoses] = useState<DoseEvent[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const consented = parent.consent_status === "granted";

  useEffect(() => {
    if (!consented) return; // no consent, no doses: nothing to load
    const load = () =>
      api<DoseEvent[]>(`/parents/${parent.id}/dose-events`)
        .then(setDoses)
        .catch((e: ApiError) => setError(e.detail));
    load();
    const timer = setInterval(load, 60_000); // the worker changes them once a minute
    return () => clearInterval(timer);
  }, [parent.id, consented]);

  if (!consented) {
    return (
      <p role="status" className="notice">
        Reminders start once {parent.name} taps &quot;हाँ&quot; (Yes) on the consent message in
        Telegram. Nothing is sent before that.
      </p>
    );
  }
  if (error) return <p role="alert">{error}</p>;
  if (!doses) return <p>Loading…</p>;
  if (doses.length === 0) return <p>No doses today.</p>;
  return (
    <table>
      <thead>
        <tr><th>Time</th><th>Medicine</th><th>Status</th></tr>
      </thead>
      <tbody>
        {doses.map((d) => (
          <tr key={d.id} data-status={d.status}>
            <td>{doseTime(d.scheduled_at)}</td>
            <td>{d.medicine_name} {d.strength}</td>
            <td><span className={`badge ${STATUS_TONE[d.status]}`}>{STATUS_TEXT[d.status]}</span></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
