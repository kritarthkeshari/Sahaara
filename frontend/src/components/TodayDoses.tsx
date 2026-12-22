import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import type { ConfirmedVia, DoseEvent, DoseStatus, Parent } from "../types";

// Today's doses for one parent, with what happened to each. Given a
// `confirmLabel`, doses that can be marked taken get a button ("I gave it" for
// a caregiver, "Mark taken" for the earner).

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

export const VIA_TEXT: Record<ConfirmedVia, string> = {
  telegram: "by replying to the reminder", // on Telegram, while that was on
  web_chat: "by replying to the reminder", // in the app's chat
  web_parent: "by the parent in the app",
  web_caregiver: "by the caregiver",
  web_earner: "by the earner",
};

export function doseTime(iso: string, timeZone = "Asia/Kolkata"): string {
  return new Date(iso).toLocaleTimeString("en-GB", {
    hour: "2-digit", minute: "2-digit", timeZone,
  });
}

// The same rule as can_confirm in backend/app/services/doses.py: a dose can be
// marked taken from 1 hour before its time, and once its reminder went out, got
// no reply or was skipped. The API checks it again (409 if not due yet).
export const EARLY_LIMIT_MS = 60 * 60 * 1000;

export function canConfirm(dose: DoseEvent, now: Date = new Date()): boolean {
  if (dose.status === "scheduled") {
    return new Date(dose.scheduled_at).getTime() <= now.getTime() + EARLY_LIMIT_MS;
  }
  return dose.status === "reminded" || dose.status === "unconfirmed" || dose.status === "skipped";
}

type Props = { parent: Parent; confirmLabel?: string };

export default function TodayDoses({ parent, confirmLabel }: Props) {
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

  async function confirm(id: string) {
    setError(null);
    try {
      const updated = await api<DoseEvent>(`/dose-events/${id}/confirm`, { method: "POST" });
      setDoses((list) => list && list.map((d) => (d.id === id ? updated : d)));
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Couldn't save");
    }
  }

  if (!consented) {
    return (
      <p role="status" className="notice">
        Reminders start once {parent.name} signs in and taps &quot;हाँ · Yes&quot; on their own
        screen. Nothing is sent before that.
      </p>
    );
  }
  if (!doses) return error ? <p role="alert">{error}</p> : <p>Loading…</p>;
  return (
    <>
      {error && <p role="alert">{error}</p>}
      {doses.length === 0 ? <p>No doses today.</p> : (
        <table>
          <thead>
            <tr><th>Time</th><th>Medicine</th><th>Status</th>{confirmLabel && <th />}</tr>
          </thead>
          <tbody>
            {doses.map((d) => (
              <tr key={d.id} data-status={d.status}>
                <td>{doseTime(d.scheduled_at)}</td>
                <td>{d.medicine_name} {d.strength}</td>
                <td>
                  <span className={`badge ${STATUS_TONE[d.status]}`}>{STATUS_TEXT[d.status]}</span>
                  {d.status === "taken" && d.confirmed_via && (
                    <span className="muted small"> {VIA_TEXT[d.confirmed_via]}</span>
                  )}
                </td>
                {confirmLabel && (
                  <td>
                    {d.status !== "taken" && canConfirm(d) && (
                      <button onClick={() => confirm(d.id)}>{confirmLabel}</button>
                    )}
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
