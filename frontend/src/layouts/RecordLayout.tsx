import { ClipboardList, FlaskConical, Leaf, MessagesSquare, Package, Pill, Stethoscope, Sun } from "lucide-react";
import { Outlet, useOutletContext, useParams } from "react-router";
import ConsentBadge from "../components/ConsentBadge";
import TelegramConnect from "../components/TelegramConnect";
import NotYoursPage from "../pages/NotYoursPage";
import type { Parent } from "../types";
import { Avatar, ButtonLink, Tabs } from "../ui";
import { useFamily } from "./FamilyLayout";

// The frame around one parent's records: who it is, and a tab for each kind of record.
// While Telegram is on, the earner also gets the parent's Start link here.

export type RecordContext = {
  parent: Parent;
  isOwner: boolean;
  base: string; // the address of this parent's records
};

// For the pages inside this layout.
export const useRecord = () => useOutletContext<RecordContext>();

export default function RecordLayout() {
  const { family, isOwner } = useFamily();
  const { parentId } = useParams();
  const parent = family.parents.find((p) => p.id === parentId);
  if (!parent) return <NotYoursPage />;

  const base = `/family/${family.id}/parents/${parent.id}`;
  return (
    <>
      <header className="record-head">
        <Avatar name={parent.name} size="lg" />
        <div>
          <h1>{parent.name}</h1>
          <ConsentBadge status={parent.consent_status} />
        </div>
        <ButtonLink to={`${base}/doctor-sheet`} icon={Stethoscope}>Doctor visit sheet</ButtonLink>
      </header>
      {isOwner && (
        <TelegramConnect
          path={`/parents/${parent.id}/telegram-link`}
          who={parent.name}
          instructions="Send them this link; they open it in Telegram and tap Start."
        />
      )}
      <Tabs label={`${parent.name}'s records`} tabs={[
        { to: base, end: true, label: "Today", icon: Sun },
        { to: `${base}/medicines`, label: "Medicines", icon: Pill },
        { to: `${base}/history`, label: "History", icon: ClipboardList },
        { to: `${base}/labs`, label: "Lab results", icon: FlaskConical },
        { to: `${base}/stock`, label: "Stock", icon: Package },
        { to: `${base}/remedies`, label: "Remedies", icon: Leaf },
        { to: `${base}/messages`, label: "Messages", icon: MessagesSquare },
      ]} />
      {/* The key starts the page afresh for another parent, so one parent's records are
          never on screen under another's name, not even for a moment. */}
      <Outlet key={parent.id} context={{ parent, isOwner, base } satisfies RecordContext} />
    </>
  );
}
