import { Bell, Check } from "lucide-react";
import { useCallback, useEffect, useState, type ReactNode } from "react";
import { ALERTS_CHANGED, alertText, KIND_ICON, wordsOf } from "../alerts";
import { api, ApiError } from "../api";
import { whenText } from "../time";
import type { Alert, Parent } from "../types";
import { Button, Card, ErrorNote, Loading } from "../ui";

// Open alerts for the family (decided by rules, never by the AI), with an "I've seen it"
// button so the family knows someone has. The chat has the same alerts and the same button
// (ChatBubble). An open SOS also rings the full-screen alarm (SosAlarm); answering it here
// counts the same.

// One alert, here and in the list of answered ones. `children` is what stands on the right.
export function AlertRow({ alert, parents, children }: {
  alert: Alert; parents: Parent[]; children: ReactNode;
}) {
  const Icon = KIND_ICON[alert.kind];
  return (
    <li className={`alert-row ${alert.kind} ${alert.status}`}>
      <span className="icon-tile"><Icon aria-hidden="true" /></span>
      <div>
        <b>{alertText(alert, parents)}</b>
        {wordsOf(alert).map((words) => <q key={words}>{words}</q>)}
        <small>{whenText(alert.created_at)}</small>
      </div>
      {children}
    </li>
  );
}

type Props = {
  familyId: string;
  parents: Parent[];
  whenEmpty?: ReactNode; // without it, nothing is shown when there are no open alerts
};

export default function AlertsPanel({ familyId, parents, whenEmpty }: Props) {
  const [alerts, setAlerts] = useState<Alert[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api<Alert[]>(`/families/${familyId}/alerts?only_open=true`)
      .then((open) => { setAlerts(open); setError(null); })
      .catch((e) => setError(e instanceof ApiError ? e.detail : "Couldn't load the alerts"));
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
    try {
      await api(`/alerts/${id}/acknowledge`, { method: "POST" });
      window.dispatchEvent(new Event(ALERTS_CHANGED)); // reloads this list, the menu and the chat
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Couldn't save");
    }
  }

  if (!alerts?.length) {
    if (error) return <ErrorNote>{error}</ErrorNote>;
    if (!whenEmpty) return null;
    return alerts ? whenEmpty : <Loading />;
  }
  return (
    <Card title="Needs an answer" hint="Tell the family you've seen it." icon={Bell} className="alerts-card">
      <ErrorNote>{error}</ErrorNote>
      <ul className="rows">
        {alerts.map((a) => (
          <AlertRow key={a.id} alert={a} parents={parents}>
            <Button icon={Check} onClick={() => acknowledge(a.id)}>I&apos;ve seen it</Button>
          </AlertRow>
        ))}
      </ul>
    </Card>
  );
}
