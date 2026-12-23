import ParentHome from "../../components/ParentHome";
import { useOwnRecord } from "../../layouts/ParentLayout";
import { usePageTitle } from "../../ui";

export default function ParentHomePage() {
  const { parentId, familyId } = useOwnRecord();
  usePageTitle("घर · Home");
  return <ParentHome parentId={parentId} familyId={familyId} />;
}
