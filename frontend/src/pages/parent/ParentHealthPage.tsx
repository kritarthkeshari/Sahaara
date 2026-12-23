import ParentHistory from "../../components/ParentHistory";
import { useOwnRecord } from "../../layouts/ParentLayout";
import { usePageTitle } from "../../ui";

export default function ParentHealthPage() {
  const { parentId } = useOwnRecord();
  usePageTitle("मेरी सेहत · My health");
  return <ParentHistory parentId={parentId} />;
}
