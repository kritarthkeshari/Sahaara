import ChatPanel from "../../components/ChatPanel";
import { useFamily } from "../../layouts/FamilyLayout";
import { PageHeader } from "../../ui";

// The family's chat with the bot. A caregiver reads and answers alerts here; only the
// earner can also ask the assistant.
export default function ChatPage() {
  const { family, isOwner } = useFamily();
  return (
    <>
      <PageHeader title="Chat">
        {isOwner ? "Alerts about your parents, and questions about their medicines."
          : "Alerts about the parents."}
      </PageHeader>
      <ChatPanel role={isOwner ? "earner" : "caregiver"} familyId={family.id} canType={isOwner} />
    </>
  );
}
