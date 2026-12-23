import CaregiversPanel from "../../components/CaregiversPanel";
import ParentsPanel from "../../components/ParentsPanel";
import { useFamily } from "../../layouts/FamilyLayout";
import { useSession } from "../../session";
import { PageHeader } from "../../ui";

export default function PeoplePage() {
  const { family, isOwner, reload } = useFamily();
  const session = useSession();
  return (
    <>
      <PageHeader title="People">
        {isOwner ? "Your parents, and the people who help look after them."
          : "The parents, and the people who help look after them."}
      </PageHeader>
      <div className="stack">
        {/* The login's roles are loaded again too: an earner can add their own number. */}
        <ParentsPanel family={family} isOwner={isOwner} onAdded={() => { reload(); session.reload(); }} />
        <CaregiversPanel familyId={family.id} isOwner={isOwner} />
      </div>
    </>
  );
}
