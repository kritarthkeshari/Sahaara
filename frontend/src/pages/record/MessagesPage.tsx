import { MessagesSquare } from "lucide-react";
import MessageLog from "../../components/MessageLog";
import { useRecord } from "../../layouts/RecordLayout";
import { Card, usePageTitle } from "../../ui";

export default function MessagesPage() {
  const { parent } = useRecord();
  usePageTitle(`Messages: ${parent.name}`);
  return (
    <Card title="Reminders and replies" icon={MessagesSquare}
          hint={`What the bot sent ${parent.name}, and what each answer was understood as. Their own words aren't stored.`}>
      <MessageLog parentId={parent.id} />
    </Card>
  );
}
