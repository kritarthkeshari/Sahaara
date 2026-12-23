import { HeartPulse, UserPlus } from "lucide-react";
import AlertsPanel from "../../components/AlertsPanel";
import ParentCard from "../../components/ParentCard";
import TelegramConnect from "../../components/TelegramConnect";
import { useFamily } from "../../layouts/FamilyLayout";
import { ButtonLink, EmptyState, PageHeader } from "../../ui";

// The first page of the earner and the caregivers: what needs an answer, and each parent.
export default function OverviewPage() {
  const { family, isOwner } = useFamily();
  const home = `/family/${family.id}`;
  return (
    <>
      <PageHeader title={family.name}
                  actions={isOwner && <ButtonLink to={`${home}/people`} icon={UserPlus}>Add a parent</ButtonLink>}>
        How everyone is doing today.
      </PageHeader>
      <div className="stack">
        <AlertsPanel familyId={family.id} parents={family.parents} />
        {/* Shows nothing while Telegram is switched off. */}
        <TelegramConnect
          path={`/families/${family.id}/telegram-link`}
          who="You"
          instructions="Open this link and tap Start to get family alerts on Telegram."
        />
        {family.parents.length === 0 ? (
          <EmptyState icon={HeartPulse} title="No parents yet">
            {isOwner ? "Add your parent with their phone number to start." : "The earner adds them."}
          </EmptyState>
        ) : (
          <div className="grid-wide">
            {family.parents.map((p) => <ParentCard key={p.id} parent={p} to={`${home}/parents/${p.id}`} />)}
          </div>
        )}
      </div>
    </>
  );
}
