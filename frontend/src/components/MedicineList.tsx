import { formatPartial, medicineName } from "../history";
import type { Medicine } from "../types";
import { Table } from "../ui";

// Shows each approved medicine and when the reminders will go out.

export function scheduleText(m: Medicine): string {
  if (m.frequency === "as_needed") return "Only when needed (no reminders)";
  const times = m.schedules.map((s) => s.time_of_day.slice(0, 5)).join(", ");
  const days = m.schedules[0]?.days_of_week ?? [];
  const when = days.length ? `every ${days.join(", ")}` : "every day";
  return `${times} · ${when}`;
}

export default function MedicineList({ medicines }: { medicines: Medicine[] }) {
  if (medicines.length === 0) return <p className="muted">No medicines yet.</p>;
  return (
    <Table heads={["Medicine", "Dose", "Reminders", "Until"]}
           rows={medicines.map((m) => ({
             key: m.id,
             cells: [
               <b>{medicineName(m)}</b>,
               m.units_per_dose ?? "–",
               scheduleText(m),
               m.end_date ? formatPartial(m.end_date) : "ongoing",
             ],
           }))} />
  );
}
