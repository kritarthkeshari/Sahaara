import LabReportsPanel from "../../components/LabReportsPanel";
import LabResults from "../../components/LabResults";
import { useRecord } from "../../layouts/RecordLayout";
import { usePageTitle } from "../../ui";

export default function LabsPage() {
  const { parent, isOwner, base } = useRecord();
  usePageTitle(`Lab results: ${parent.name}`);
  return (
    <div className="stack">
      <LabResults parentId={parent.id} />
      <LabReportsPanel parentId={parent.id} isOwner={isOwner} reviewPath={`${base}/labs/reports`} />
    </div>
  );
}
