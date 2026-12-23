import { ChartColumn, Sun } from "lucide-react";
import AdherenceChart from "../../components/AdherenceChart";
import TodayDoses from "../../components/TodayDoses";
import { useRecord } from "../../layouts/RecordLayout";
import { Card, usePageTitle } from "../../ui";

export default function TodayPage() {
  const { parent, isOwner } = useRecord();
  usePageTitle(`${parent.name} today`);
  return (
    <div className="stack">
      <Card title="Today's doses" hint="Each one, and what happened to it. Times are India time." icon={Sun}>
        <TodayDoses parent={parent} confirmLabel={isOwner ? "Mark taken" : "I gave it"} />
      </Card>
      <Card title="Last 14 days" hint="Counted from the replies and your marks." icon={ChartColumn}>
        <AdherenceChart parentId={parent.id} />
      </Card>
    </div>
  );
}
