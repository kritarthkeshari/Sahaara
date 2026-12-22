import { useEffect, useState } from "react";
import { api } from "../api";
import type { DoseEvent, Parent } from "../types";

// One parent on the family page: consent, and today's doses at a glance.

export function summarise(doses: DoseEvent[]) {
  const count = (...statuses: DoseEvent["status"][]) =>
    doses.filter((d) => statuses.includes(d.status)).length;
  return {
    taken: count("taken"),
    waiting: count("reminded"),
    missed: count("unconfirmed", "not_taken"),
    upcoming: count("scheduled"),
  };
}

const CONSENT_BADGE: Record<string, [string, string]> = {
  granted: ["ok", "Reminders on"],
  pending: ["warn", "Waiting for consent"],
  refused: ["bad", "Reminders off"],
};

type Props = { parent: Parent; onOpen: (p: Parent) => void };

export default function ParentCard({ parent, onOpen }: Props) {
  const [doses, setDoses] = useState<DoseEvent[] | null>(null);
  const consented = parent.consent_status === "granted";

  useEffect(() => {
    if (!consented) return;
    api<DoseEvent[]>(`/parents/${parent.id}/dose-events`).then(setDoses).catch(() => setDoses([]));
  }, [parent.id, consented]);

  const [tone, label] = CONSENT_BADGE[parent.consent_status] ?? ["neutral", parent.consent_status];
  const s = summarise(doses ?? []);
  return (
    <article className="card tilt parent-card">
      <div className="card-head">
        <h3><button className="link" onClick={() => onOpen(parent)}>{parent.name}</button></h3>
        <span className={`badge ${tone}`}>{label}</span>
      </div>
      {consented && (
        <div className="stats" aria-label="Today">
          <div className="stat"><b>{s.taken}</b><span>taken</span></div>
          <div className="stat"><b>{s.waiting}</b><span>waiting</span></div>
          <div className="stat"><b>{s.missed}</b><span>no reply</span></div>
          <div className="stat"><b>{s.upcoming}</b><span>upcoming</span></div>
        </div>
      )}
    </article>
  );
}
