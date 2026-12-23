import { ClipboardList, FlaskConical, Package, Pill } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router";
import { api } from "../api";
import type { DoseEvent, Parent } from "../types";
import { Avatar, ButtonLink, Stat, Stats } from "../ui";
import ConsentBadge from "./ConsentBadge";

// One parent on the overview: whether reminders are on, today's doses at a glance, and the
// way to each of their records. The whole card opens their page.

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

export default function ParentCard({ parent, to }: { parent: Parent; to: string }) {
  const [doses, setDoses] = useState<DoseEvent[] | null>(null);
  const consented = parent.consent_status === "granted";

  useEffect(() => {
    if (!consented) return;
    const load = () => {
      api<DoseEvent[]>(`/parents/${parent.id}/dose-events`).then(setDoses).catch(() => {});
    };
    load();
    const timer = setInterval(load, 60_000); // the worker changes them once a minute
    return () => clearInterval(timer);
  }, [parent.id, consented]);

  const s = summarise(doses ?? []);
  const shown = (n: number) => (doses ? n : "–"); // not loaded isn't zero
  return (
    <article className="card parent-card">
      <header className="card-head">
        <Avatar name={parent.name} />
        <div className="card-title">
          <h2><Link to={to}>{parent.name}</Link></h2>
          <p>
            {!consented ? "Nothing is sent until they say yes."
              : !doses ? "Today" : doses.length === 0 ? "No doses today"
              : `${s.taken} of ${doses.length} doses taken today`}
          </p>
        </div>
        <div className="card-actions"><ConsentBadge status={parent.consent_status} /></div>
      </header>
      {consented && (
        <>
          <div className="progress" aria-hidden="true">
            <span style={{ width: `${doses?.length ? (s.taken / doses.length) * 100 : 0}%` }} />
          </div>
          <Stats label="Today">
            <Stat value={shown(s.taken)} label="taken" />
            <Stat value={shown(s.waiting)} label="waiting" />
            <Stat value={shown(s.missed)} label="no reply" tone={s.missed ? "bad" : undefined} />
            <Stat value={shown(s.upcoming)} label="upcoming" />
          </Stats>
        </>
      )}
      <nav className="shortcuts" aria-label={`${parent.name}'s records`}>
        <ButtonLink to={`${to}/medicines`} size="sm" icon={Pill}>Medicines</ButtonLink>
        <ButtonLink to={`${to}/history`} size="sm" icon={ClipboardList}>History</ButtonLink>
        <ButtonLink to={`${to}/labs`} size="sm" icon={FlaskConical}>Lab results</ButtonLink>
        <ButtonLink to={`${to}/stock`} size="sm" icon={Package}>Stock</ButtonLink>
      </nav>
    </article>
  );
}
