import { Users } from "lucide-react";
import { useCallback, useContext, useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { TelegramOn } from "../telegram";
import type { Member } from "../types";
import { Avatar, Badge, Card, ErrorNote, Loading, Table } from "../ui";
import AddPerson from "./AddPerson";

// Who is in the family: the earner and the caregivers, and whether each has signed in yet
// (alerts show in the app's chat, so only those who did can see them). The earner invites
// a caregiver by phone number; their login links when that number signs in for the first
// time. The Telegram column shows only while Telegram is on.

type Props = { familyId: string; isOwner: boolean };

export default function CaregiversPanel({ familyId, isOwner }: Props) {
  const telegramOn = useContext(TelegramOn);
  const [members, setMembers] = useState<Member[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api<Member[]>(`/families/${familyId}/members`)
      .then((all) => { setMembers(all); setError(null); })
      .catch((e) => setError(e instanceof ApiError ? e.detail : "Couldn't load the members"));
  }, [familyId]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <Card title="Family members" hint="Who sees the alerts." icon={Users}>
      <ErrorNote>{error}</ErrorNote>
      {!members && !error && <Loading />}
      {members && (
        <Table heads={["Name", "Phone", "Role", "Signed in", ...(telegramOn ? ["Telegram alerts"] : [])]}
               rows={members.map((m) => ({
                 key: m.id,
                 cells: [
                   <span className="person"><Avatar name={m.name} size="sm" /><b>{m.name}</b></span>,
                   m.phone,
                   m.role === "owner" ? "Earner" : "Caregiver",
                   <YesNo ok={m.has_login} yes="Yes" no="Invited, not yet" />,
                   ...(telegramOn ? [<YesNo ok={m.telegram_connected} yes="Connected" no="Not connected" />] : []),
                 ],
               }))} />
      )}
      {isOwner && (
        <AddPerson who="caregiver"
                   hint="Someone near your parent. They can record refills, mark doses given and upload prescriptions; only you approve what the AI reads."
                   onAdd={async (person) => {
                     await api(`/families/${familyId}/caregivers`, { json: person });
                     load();
                   }} />
      )}
    </Card>
  );
}

function YesNo({ ok, yes, no }: { ok: boolean; yes: string; no: string }) {
  return <Badge tone={ok ? "ok" : "warn"}>{ok ? yes : no}</Badge>;
}
