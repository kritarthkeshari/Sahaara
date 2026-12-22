import { useState, type ReactNode } from "react";
import { api, ApiError } from "../api";
import { medicineName, MONTHS } from "../history";
import type { HealthProfile, HistoryEntry, HistoryKind, HistoryMedicine } from "../types";

// The earner's forms for the medical history: key facts, one entry (add or
// correct), and a medicine's background. Each saves, then calls onSaved.

export const KIND_TEXT: Record<HistoryKind, string> = {
  condition: "Condition (diagnosed with)",
  allergy: "Allergy",
  surgery: "Operation or hospital stay",
  past_medicine: "Medicine taken in the past",
};

// A year, and a month if they remember it. Gives "2015", "2015-03" or "".
export function PartialDateInput({ label, value, onChange }: {
  label: string; value: string; onChange: (value: string) => void;
}) {
  const [year, month = ""] = value.split("-");
  const join = (y: string, m: string) => onChange(y && m ? `${y}-${m}` : y);
  return (
    <fieldset className="partial-date">
      <legend>{label}</legend>
      <input type="number" aria-label={`${label}: year`} placeholder="Year" min="1900"
             max={new Date().getFullYear()} value={year}
             onChange={(e) => join(e.target.value, month)} />
      <select aria-label={`${label}: month`} value={month} disabled={!year}
              onChange={(e) => join(year, e.target.value)}>
        <option value="">Month not known</option>
        {MONTHS.map((m, i) => <option key={m} value={String(i + 1).padStart(2, "0")}>{m}</option>)}
      </select>
    </fieldset>
  );
}

// The shared frame: Save, Cancel and the error line.
function Form({ children, save, onSaved, onCancel }: {
  children: ReactNode; save: () => Promise<unknown>; onSaved: () => void; onCancel: () => void;
}) {
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    setSaving(true);
    setError(null);
    try {
      await save();
      onSaved();
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Couldn't save");
      setSaving(false);
    }
  }

  return (
    <form className="history-form" onSubmit={(e) => { e.preventDefault(); submit(); }}>
      {children}
      <p className="muted small">Caregivers and your parent can read this too.</p>
      {error && <p role="alert">{error}</p>}
      <div className="stock-actions">
        <button className="primary" disabled={saving}>Save</button>
        <button type="button" onClick={onCancel}>Cancel</button>
      </div>
    </form>
  );
}

type Done = { onSaved: () => void; onCancel: () => void };

export function EntryForm({ parentId, entry, ...done }: { parentId: string; entry: HistoryEntry | null } & Done) {
  const [kind, setKind] = useState<HistoryKind>(entry?.kind ?? "condition");
  const [title, setTitle] = useState(entry?.title ?? "");
  const [since, setSince] = useState(entry?.since ?? "");
  const [until, setUntil] = useState(entry?.until ?? "");
  const [details, setDetails] = useState(entry?.details ?? "");

  const save = () => {
    const body = { title, since, until, details };
    return entry
      ? api(`/history/${entry.id}`, { method: "PUT", json: body })
      : api(`/parents/${parentId}/history`, { json: { ...body, kind } });
  };

  return (
    <Form save={save} {...done}>
      {!entry && (
        <label>What is it?{" "}
          <select value={kind} onChange={(e) => setKind(e.target.value as HistoryKind)}>
            {Object.entries(KIND_TEXT).map(([k, text]) => <option key={k} value={k}>{text}</option>)}
          </select>
        </label>
      )}
      <label>Name{" "}
        <input value={title} required maxLength={120} onChange={(e) => setTitle(e.target.value)} />
      </label>
      <PartialDateInput label="Since" value={since} onChange={setSince} />
      <PartialDateInput label="Until (leave empty if it continues)" value={until} onChange={setUntil} />
      <label>Notes{" "}
        <textarea value={details} maxLength={500} rows={2} onChange={(e) => setDetails(e.target.value)} />
      </label>
    </Form>
  );
}

const BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"];

export function FactsForm({ parentId, profile, ...done }: { parentId: string; profile: HealthProfile } & Done) {
  const [facts, setFacts] = useState(profile);
  const set = (change: Partial<HealthProfile>) => setFacts({ ...facts, ...change });
  const text = (field: "doctor_name" | "doctor_phone" | "hospital", label: string, max: number) => (
    <label>{label}{" "}
      <input value={facts[field] ?? ""} maxLength={max} onChange={(e) => set({ [field]: e.target.value })} />
    </label>
  );
  return (
    <Form save={() => api(`/parents/${parentId}/health-profile`, { method: "PUT", json: facts })} {...done}>
      <label>Blood group{" "}
        <select value={facts.blood_group ?? ""} onChange={(e) => set({ blood_group: e.target.value || null })}>
          <option value="">Not known</option>
          {BLOOD_GROUPS.map((g) => <option key={g}>{g}</option>)}
        </select>
      </label>
      <label>Birth year{" "}
        <input type="number" min="1900" max={new Date().getFullYear()} value={facts.birth_year ?? ""}
               onChange={(e) => set({ birth_year: e.target.value ? Number(e.target.value) : null })} />
      </label>
      {text("doctor_name", "Regular doctor", 100)}
      {text("doctor_phone", "Doctor's phone", 20)}
      {text("hospital", "Preferred hospital", 150)}
      <label>Good to know{" "}
        <textarea value={facts.care_notes ?? ""} maxLength={1000} rows={3}
                  placeholder="Hearing, walking, where the old reports are…"
                  onChange={(e) => set({ care_notes: e.target.value })} />
      </label>
    </Form>
  );
}

export function MedicineForm({ medicine, conditions, ...done }: {
  medicine: HistoryMedicine; conditions: HistoryEntry[];
} & Done) {
  const [since, setSince] = useState(medicine.taking_since ?? "");
  const [conditionId, setConditionId] = useState(medicine.condition_id ?? "");
  const save = () => api(`/medicines/${medicine.id}/background`, {
    method: "PUT", json: { taking_since: since, condition_id: conditionId || null },
  });
  return (
    <Form save={save} {...done}>
      <b>{medicineName(medicine)}</b>
      <PartialDateInput label="Taking since" value={since} onChange={setSince} />
      <label>For{" "}
        <select value={conditionId} onChange={(e) => setConditionId(e.target.value)}>
          <option value="">Not recorded</option>
          {conditions.map((c) => <option key={c.id} value={c.id}>{c.title}</option>)}
        </select>
      </label>
    </Form>
  );
}
