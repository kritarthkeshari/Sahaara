import type { Medicine } from "../types";

// Shows each approved medicine and when the reminders will go out.

export function scheduleText(m: Medicine): string {
  if (m.frequency === "as_needed") return "Only when needed (no reminders)";
  const times = m.schedules.map((s) => s.time_of_day.slice(0, 5)).join(", ");
  const days = m.schedules[0]?.days_of_week ?? [];
  const when = days.length ? `every ${days.join(", ")}` : "every day";
  return `${times} · ${when}`;
}

export default function MedicineList({ medicines }: { medicines: Medicine[] }) {
  if (medicines.length === 0) return <p>No medicines yet.</p>;
  return (
    <table>
      <thead>
        <tr><th>Medicine</th><th>Dose</th><th>Reminders</th><th>Until</th></tr>
      </thead>
      <tbody>
        {medicines.map((m) => (
          <tr key={m.id}>
            <td>{m.name} {m.strength}</td>
            <td>{m.units_per_dose ?? "–"}</td>
            <td>{scheduleText(m)}</td>
            <td>{m.end_date ?? "ongoing"}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
