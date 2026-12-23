import DoctorSheet from "../../components/DoctorSheet";
import { useRecord } from "../../layouts/RecordLayout";
import { usePageTitle } from "../../ui";

export default function DoctorSheetPage() {
  const { parent } = useRecord();
  usePageTitle(`Doctor visit sheet: ${parent.name}`);
  return <DoctorSheet parent={parent} />;
}
