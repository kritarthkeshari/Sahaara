import MedicalHistory from "../../components/MedicalHistory";
import { useRecord } from "../../layouts/RecordLayout";
import { usePageTitle } from "../../ui";

export default function HistoryPage() {
  const { parent, isOwner } = useRecord();
  usePageTitle(`History: ${parent.name}`);
  return <MedicalHistory parentId={parent.id} isOwner={isOwner} />;
}
