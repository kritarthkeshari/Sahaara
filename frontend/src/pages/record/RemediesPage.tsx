import HomeRemedies from "../../components/HomeRemedies";
import { useRecord } from "../../layouts/RecordLayout";
import { usePageTitle } from "../../ui";

export default function RemediesPage() {
  const { parent } = useRecord();
  usePageTitle(`Remedies: ${parent.name}`);
  return <HomeRemedies parentId={parent.id} name={parent.name} />;
}
