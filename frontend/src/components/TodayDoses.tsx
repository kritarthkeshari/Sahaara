import { Check, Moon, Sun, Sunrise, type LucideIcon } from "lucide-react";
import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { doseTime } from "../time";
import type { ConfirmedVia, DoseEvent, DoseStatus, Parent, Slot } from "../types";
import { Badge, Button, ErrorNote, Loading, Notice, type Tone } from "../ui";

// Today's doses for one parent as a board: a column for the morning, the afternoon and
// the night, and a card for each dose with what happened to it. Given a `confirmLabel`,
// doses that can be marked taken get a button ("I gave it" for a caregiver, "Mark taken"
// for the earner).

const COLUMNS: { slot: Slot; text: string; icon: LucideIcon }[] = [
  { slot: "morning", text: "Morning", icon: Sunrise },
  { slot: "afternoon", text: "Afternoon", icon: Sun },
  { slot: "night", text: "Night", icon: Moon },
];

export const STATUS_TEXT: Record<DoseStatus, string> = {
  scheduled: "Upcoming",
  reminded: "Reminder sent, waiting for reply",
  taken: "Taken",
  not_taken: "Not taken",
  unconfirmed: "No reply (family alerted)",
  skipped: "Reminder not sent (too late)",
};

const STATUS_TONE: Record<DoseStatus, Tone> = {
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
        .then((today) => { setDoses(today); setError(null); })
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
      <Notice role="status">
        Reminders start once {parent.name} signs in and taps &quot;हाँ · Yes&quot; on their own
        screen. Nothing is sent before that.
      </Notice>
    );
  }
  if (!doses) return error ? <ErrorNote>{error}</ErrorNote> : <Loading />;
  return (
    <>
      <ErrorNote>{error}</ErrorNote>
      {doses.length === 0 ? <p className="muted">No doses today.</p> : (
        <div className="board">
          {COLUMNS.map(({ slot, text, icon: Icon }) => {
            const inSlot = doses.filter((d) => d.slot === slot);
            return (
              <section key={slot} className="column" aria-label={text}>
                <h3><Icon aria-hidden="true" />{text} <span>({inSlot.length})</span></h3>
                {inSlot.length === 0 && <p className="muted small">Nothing to take.</p>}
                <ul>
                  {inSlot.map((d) => (
                    <DoseCard key={d.id} dose={d} confirmLabel={confirmLabel} onConfirm={confirm} />
                  ))}
                </ul>
              </section>
            );
          })}
        </div>
      )}
    </>
  );
}

type CardProps = { dose: DoseEvent; confirmLabel?: string; onConfirm: (id: string) => void };

function DoseCard({ dose, confirmLabel, onConfirm }: CardProps) {
  return (
    <li className="dose-card">
      <time>{doseTime(dose.scheduled_at)}</time>
      <b>{`${dose.medicine_name} ${dose.strength ?? ""}`.trim()}</b>
      <Badge tone={STATUS_TONE[dose.status]}>{STATUS_TEXT[dose.status]}</Badge>
      {dose.status === "taken" && dose.confirmed_via && <small>{VIA_TEXT[dose.confirmed_via]}</small>}
      {confirmLabel && dose.status !== "taken" && canConfirm(dose) && (
        <Button size="sm" icon={Check} onClick={() => onConfirm(dose.id)}>{confirmLabel}</Button>
      )}
    </li>
  );
}
