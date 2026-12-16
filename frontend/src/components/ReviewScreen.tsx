import { useEffect, useState } from "react";
import { api, apiImageUrl, ApiError } from "../api";
import type { ExtractedMedicine, Frequency, Prescription, Slot } from "../types";

// The human approval step (guardrail): the earner checks what the AI read,
// fixes it, and approves. Only then does the backend create reminders.

const SLOTS: Slot[] = ["morning", "afternoon", "night"];
const DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"];

// One editable row. Numbers are kept as text while typing.
export type Row = {
  name: string;
  strength: string;
  form: string;
  units: string;
  frequency: Frequency | "";
  timings: Slot[];
  day: string;
  duration: string;
  instructions: string;
  flagged: boolean; // the AI was unsure: highlight for a closer look
};

export function toRow(m: ExtractedMedicine): Row {
  return {
    name: m.name,
    strength: m.strength ?? "",
    form: m.form ?? "",
    units: m.units_per_dose?.toString() ?? "",
    frequency: m.frequency ?? "",
    timings: m.timings,
    day: m.days_of_week[0] ?? "",
    duration: m.duration_days?.toString() ?? "",
    instructions: m.instructions ?? "",
    flagged: m.needs_review,
  };
}

const EMPTY_ROW: Row = {
  name: "", strength: "", form: "tablet", units: "1", frequency: "daily", timings: [],
  day: "", duration: "", instructions: "", flagged: false,
};

// What the approve endpoint expects. The backend re-checks everything.
export function toPayload(row: Row) {
  const asNeeded = row.frequency === "as_needed";
  return {
    name: row.name.trim(),
    strength: row.strength.trim() || null,
    form: row.form.trim() || null,
    units_per_dose: row.units ? Number(row.units) : null,
    frequency: row.frequency,
    timings: asNeeded ? [] : row.timings,
    days_of_week: row.frequency === "weekly" && row.day ? [row.day] : [],
    duration_days: row.duration ? Number(row.duration) : null,
    instructions: row.instructions.trim() || null,
  };
}

type Props = { prescriptionId: string; onDone: () => void };

export default function ReviewScreen({ prescriptionId, onDone }: Props) {
  const [prescription, setPrescription] = useState<Prescription | null>(null);
  const [rows, setRows] = useState<Row[]>([]);
  const [photo, setPhoto] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api<Prescription>(`/prescriptions/${prescriptionId}`).then((p) => {
      setPrescription(p);
      const meds = p.extracted?.medicines ?? [];
      setRows(meds.length ? meds.map(toRow) : [{ ...EMPTY_ROW }]);
    }).catch((e: ApiError) => setError(e.detail));
    apiImageUrl(`/prescriptions/${prescriptionId}/file`).then(setPhoto).catch(() => {});
  }, [prescriptionId]);

  function update(i: number, change: Partial<Row>) {
    setRows((current) => current.map((r, k) => (k === i ? { ...r, ...change } : r)));
  }

  function toggleSlot(i: number, slot: Slot) {
    const timings = rows[i].timings;
    update(i, {
      timings: timings.includes(slot) ? timings.filter((s) => s !== slot) : [...timings, slot],
    });
  }

  async function approve() {
    setSaving(true);
    setError(null);
    try {
      await api(`/prescriptions/${prescriptionId}/approve`, {
        json: { medicines: rows.map(toPayload) },
      });
      onDone();
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Couldn't approve");
    } finally {
      setSaving(false);
    }
  }

  async function reject() {
    await api(`/prescriptions/${prescriptionId}/reject`, { method: "POST" });
    onDone();
  }

  if (!prescription) return <p>{error ?? "Loading…"}</p>;

  return (
    <section>
      <h2>Check the prescription</h2>
      <p>
        Nothing is sent to your parent until you approve. Rows in yellow are ones the AI
        wasn&apos;t sure about.
      </p>
      {prescription.status === "failed" && (
        <p role="alert">The AI couldn&apos;t read this photo. Please type the medicines in.</p>
      )}
      {prescription.extracted?.multiple_patients && (
        <p role="alert">This page seems to have more than one patient. Keep only this parent&apos;s medicines.</p>
      )}
      {prescription.extracted?.unreadable_parts.map((note) => (
        <p key={note}>⚠ {note}</p>
      ))}

      <div style={{ display: "flex", gap: 24, alignItems: "flex-start" }}>
        {photo && <img src={photo} alt="Prescription photo" style={{ width: 320 }} />}
        <table>
          <thead>
            <tr>
              <th>Medicine</th><th>Strength</th><th>Dose</th><th>How often</th>
              <th>When</th><th>Day</th><th>Days</th><th>Notes</th><th />
            </tr>
          </thead>
          <tbody>
            {rows.map((row, i) => (
              <tr key={i} data-flagged={row.flagged}
                  style={{ background: row.flagged ? "#fff3bf" : undefined }}>
                <td><input aria-label={`Name ${i + 1}`} value={row.name}
                           onChange={(e) => update(i, { name: e.target.value })} /></td>
                <td><input aria-label={`Strength ${i + 1}`} value={row.strength} size={8}
                           onChange={(e) => update(i, { strength: e.target.value })} /></td>
                <td><input aria-label={`Dose ${i + 1}`} value={row.units} size={3}
                           onChange={(e) => update(i, { units: e.target.value })} /></td>
                <td>
                  <select aria-label={`Frequency ${i + 1}`} value={row.frequency}
                          onChange={(e) => update(i, { frequency: e.target.value as Frequency })}>
                    <option value="">choose…</option>
                    <option value="daily">daily</option>
                    <option value="weekly">weekly</option>
                    <option value="as_needed">only when needed (no reminder)</option>
                  </select>
                </td>
                <td>
                  {SLOTS.map((slot) => (
                    <label key={slot}>
                      <input type="checkbox" aria-label={`${slot} ${i + 1}`}
                             checked={row.timings.includes(slot)}
                             disabled={row.frequency === "as_needed"}
                             onChange={() => toggleSlot(i, slot)} />
                      {slot}
                    </label>
                  ))}
                </td>
                <td>
                  {row.frequency === "weekly" && (
                    <select aria-label={`Day ${i + 1}`} value={row.day}
                            onChange={(e) => update(i, { day: e.target.value })}>
                      <option value="">choose…</option>
                      {DAYS.map((d) => <option key={d} value={d}>{d}</option>)}
                    </select>
                  )}
                </td>
                <td><input aria-label={`Duration ${i + 1}`} value={row.duration} size={4}
                           onChange={(e) => update(i, { duration: e.target.value })} /></td>
                <td><input aria-label={`Notes ${i + 1}`} value={row.instructions}
                           onChange={(e) => update(i, { instructions: e.target.value })} /></td>
                <td><button onClick={() => setRows(rows.filter((_, k) => k !== i))}>Remove</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <button onClick={() => setRows([...rows, { ...EMPTY_ROW }])}>Add medicine</button>
      {error && <p role="alert">{error}</p>}
      <p>
        <button onClick={approve} disabled={saving || rows.length === 0}>
          Approve and start reminders
        </button>{" "}
        <button onClick={reject}>Reject</button>{" "}
        <button onClick={onDone}>Back</button>
      </p>
    </section>
  );
}
