import StockPanel from "../../components/StockPanel";
import { useRecord } from "../../layouts/RecordLayout";
import { usePageTitle } from "../../ui";

export default function StockPage() {
  const { parent } = useRecord();
  usePageTitle(`Stock: ${parent.name}`);
  return <StockPanel parentId={parent.id} canEdit />;
}
