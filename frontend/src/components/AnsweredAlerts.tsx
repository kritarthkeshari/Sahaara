import { CheckCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { ALERTS_CHANGED } from "../alerts";
import { api, ApiError } from "../api";
import { whenText } from "../time";
import type { Alert, Parent } from "../types";
import { Badge, Card, ErrorNote, Loading } from "../ui";
import { AlertRow } from "./AlertsPanel";

// The alerts someone has already answered, newest first (the API sends the latest 50
// alerts of a family, open ones included).

function answerText({ resolution, acknowledged_at }: Alert): string {
  const what = resolution === "false_alarm" ? "False alarm" : resolution === "on_it" ? "Someone went" : "Seen";
  return acknowledged_at ? `${what} · ${whenText(acknowledged_at)}` : what;
}

export default function AnsweredAlerts({ familyId, parents }: { familyId: string; parents: Parent[] }) {
  const [alerts, setAlerts] = useState<Alert[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const load = () => {
      api<Alert[]>(`/families/${familyId}/alerts`)
        .then((all) => { setAlerts(all.filter((a) => a.status === "acknowledged")); setError(null); })
        .catch((e) => setError(e instanceof ApiError ? e.detail : "Couldn't load the alerts"));
    };
    load();
    window.addEventListener(ALERTS_CHANGED, load);
    return () => window.removeEventListener(ALERTS_CHANGED, load);
  }, [familyId]);

  return (
    <Card title="Answered" hint="The latest alerts someone in the family has seen." icon={CheckCheck}>
      <ErrorNote>{error}</ErrorNote>
      {!alerts && !error && <Loading />}
      {alerts?.length === 0 && <p className="muted">None yet.</p>}
      {alerts && alerts.length > 0 && (
        <ul className="rows">
          {alerts.map((a) => (
            <AlertRow key={a.id} alert={a} parents={parents}>
              <Badge tone="ok">{answerText(a)}</Badge>
            </AlertRow>
          ))}
        </ul>
      )}
    </Card>
  );
}
