import { HeartPulse } from "lucide-react";
import { Link } from "react-router";
import { api } from "../api";
import type { Family } from "../types";
import { Avatar, Card, Table } from "../ui";
import AddPerson from "./AddPerson";
import ConsentBadge from "./ConsentBadge";

// The parents of the family, and the earner's form to add one.

type Props = {
  family: Family;
  isOwner: boolean;
  onAdded: () => void;
};

export default function ParentsPanel({ family, isOwner, onAdded }: Props) {
  return (
    <Card title="Parents" hint="Who the reminders are for." icon={HeartPulse}>
      {family.parents.length === 0 ? <p className="muted">No parents yet.</p> : (
        <Table heads={["Name", "Phone", "Reminders"]}
               rows={family.parents.map((p) => ({
                 key: p.id,
                 cells: [
                   <span className="person">
                     <Avatar name={p.name} size="sm" />
                     <Link to={`/family/${family.id}/parents/${p.id}`}>{p.name}</Link>
                   </span>,
                   p.phone,
                   <ConsentBadge status={p.consent_status} />,
                 ],
               }))} />
      )}
      {isOwner && (
        <AddPerson who="parent" hint="They sign in with this number to see their medicines and press the help button."
                   onAdd={async (person) => {
                     await api(`/families/${family.id}/parents`, { json: person });
                     onAdded();
                   }} />
      )}
    </Card>
  );
}
