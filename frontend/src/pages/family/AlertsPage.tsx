import { BellRing } from "lucide-react";
import AlertsPanel from "../../components/AlertsPanel";
import AnsweredAlerts from "../../components/AnsweredAlerts";
import { useFamily } from "../../layouts/FamilyLayout";
import { EmptyState, PageHeader } from "../../ui";

export default function AlertsPage() {
  const { family } = useFamily();
  return (
    <>
      <PageHeader title="Alerts">
        Missed doses, worrying replies, low stock and calls for help. Fixed rules raise them, never the AI.
      </PageHeader>
      <div className="stack">
        <AlertsPanel familyId={family.id} parents={family.parents} whenEmpty={
          <EmptyState icon={BellRing} title="No open alerts">New ones show up here and in the chat.</EmptyState>
        } />
        <AnsweredAlerts familyId={family.id} parents={family.parents} />
      </div>
    </>
  );
}
