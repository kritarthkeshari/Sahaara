import { Pill, Plus } from "lucide-react";
import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import type { ExtractedMedicine, Frequency, Prescription, PrescriptionCheck, Slot } from "../types";
import { Button, Card, ErrorNote, Field, Loading, Notice } from "../ui";
import { canReview, NothingToReview, ReviewPhoto, ReviewRow } from "./ReviewParts";
import SafetyCheck, { stopIds } from "./SafetyCheck";

// The human approval step (guardrail): the earner checks what the AI read,
// fixes it, looks at the safety check (what changed, recorded allergies) and
// approves. Only then does the backend create reminders.

const SLOTS: Slot[] = ["morning", "afternoon", "night"];
const DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"];

// One editable medicine. Numbers are kept as text while typing.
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

type Props = {
  prescriptionId: string;
  parentId: string; // the parent whose page this is
  onDone: () => void;
};

export default function ReviewScreen({ prescriptionId, parentId, onDone }: Props) {
  const [prescription, setPrescription] = useState<Prescription | null>(null);
  const [rows, setRows] = useState<Row[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [check, setCheck] = useState<PrescriptionCheck | null>(null); // null: not checked yet
  const [choices, setChoices] = useState<Record<string, boolean>>({});
  // Which warnings the earner confirmed. New ones (after an edit) need a new tick.
  const [confirmedFor, setConfirmedFor] = useState("");

  useEffect(() => {
    api<Prescription>(`/prescriptions/${prescriptionId}`).then((p) => {
      // An address can name one parent and another one's prescription. Approving that would
      // give the medicines to the wrong person, so it's refused.
      if (p.parent_id !== parentId) throw new ApiError(404, "This prescription isn't theirs");
      setPrescription(p);
      const meds = p.extracted?.medicines ?? [];
      setRows(meds.length ? meds.map(toRow) : [{ ...EMPTY_ROW }]);
    }).catch((e: ApiError) => setError(e.detail));
  }, [prescriptionId, parentId]);

  // Check the list as it is now, a moment after each edit. Until the answer for
  // the latest edit is in, `check` is null and approving isn't possible.
  const named = JSON.stringify(rows.map(toPayload).filter((m) => m.name));
  useEffect(() => {
    if (!prescription || !canReview(prescription.status)) return;
    let latest = true;
    setCheck(null);
    setError(null); // an old message no longer fits the edited list
    const timer = setTimeout(() => {
      api<PrescriptionCheck>(`/prescriptions/${prescriptionId}/check`, { json: { medicines: JSON.parse(named) } })
        .then((c) => latest && setCheck(c))
        .catch((e) => latest && setError(e instanceof ApiError ? e.detail : "Couldn't run the safety check"));
    }, 300);
    return () => {
      latest = false;
      clearTimeout(timer);
    };
  }, [prescription, prescriptionId, named]);

  const warningsKey = check ? check.warnings.map((w) => w.reason).join("|") : "";
  const confirmed = warningsKey !== "" && confirmedFor === warningsKey;

  function update(i: number, change: Partial<Row>) {
    setRows((current) => current.map((r, k) => (k === i ? { ...r, ...change } : r)));
  }

  async function approve() {
    if (!check) return;
    setSaving(true);
    setError(null);
    try {
      await api(`/prescriptions/${prescriptionId}/approve`, {
        json: {
          medicines: rows.map(toPayload),
          stop_medicine_ids: stopIds(check, choices),
          allergy_confirmed: confirmed,
        },
      });
      onDone();
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Couldn't approve");
    } finally {
      setSaving(false);
    }
  }

  async function reject() {
    setError(null);
    try {
      await api(`/prescriptions/${prescriptionId}/reject`, { method: "POST" });
      onDone();
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Couldn't reject");
    }
  }

  if (!prescription) return error ? <ErrorNote>{error}</ErrorNote> : <Loading />;
  if (!canReview(prescription.status)) return <NothingToReview status={prescription.status} onDone={onDone} />;

  return (
    <div className="stack">
      <header className="section-title">
        <h2>Check the prescription</h2>
        <p>
          Nothing is sent to your parent until you approve. The AI wasn&apos;t sure about the
          medicines in yellow, so compare those with the photo first.
        </p>
      </header>
      {prescription.status === "failed" && (
        <Notice tone="bad" role="alert">The AI couldn&apos;t read this photo. Please type the medicines in.</Notice>
      )}
      {prescription.extracted?.multiple_patients && (
        <Notice tone="bad" role="alert">
          This page seems to have more than one patient. Keep only this parent&apos;s medicines.
        </Notice>
      )}
      {prescription.extracted?.unreadable_parts.map((note) => <Notice key={note} tone="warn">{note}</Notice>)}

      <div className="review">
        <ReviewPhoto path={`/prescriptions/${prescriptionId}/file`} alt="Prescription photo" />
        <div className="stack">
          <Card title="Medicines" hint="Correct anything that doesn't match the photo." icon={Pill}>
            <ul className="review-rows">
              {rows.map((row, i) => (
                <ReviewRow key={i} title={`Medicine ${i + 1}`} flagged={row.flagged}
                           onRemove={() => setRows(rows.filter((_, k) => k !== i))}>
                  <MedicineFields row={row} n={i + 1} onChange={(change) => update(i, change)} />
                </ReviewRow>
              ))}
            </ul>
            <Button icon={Plus} onClick={() => setRows([...rows, { ...EMPTY_ROW }])}>Add medicine</Button>
          </Card>

          {check ? (
            <SafetyCheck check={check} choices={choices} confirmed={confirmed}
                         onChoose={(id, stop) => setChoices({ ...choices, [id]: stop })}
                         onConfirm={(yes) => setConfirmedFor(yes ? warningsKey : "")} />
          ) : (
            !error && <p role="status" className="muted">Running the safety check…</p>
          )}
          <ErrorNote>{error}</ErrorNote>
          <div className="actions">
            <Button variant="primary" onClick={approve}
                    disabled={saving || rows.length === 0 || !check || (warningsKey !== "" && !confirmed)}>
              Approve and start reminders
            </Button>
            <Button onClick={reject}>Reject</Button>
            <Button variant="ghost" onClick={onDone}>Back</Button>
          </div>
        </div>
      </div>
    </div>
  );
}

// The fields of one medicine. `n` keeps the labels apart for screen readers: "Name 2".
function MedicineFields({ row, n, onChange }: { row: Row; n: number; onChange: (change: Partial<Row>) => void }) {
  const toggle = (slot: Slot) => onChange({
    timings: row.timings.includes(slot) ? row.timings.filter((s) => s !== slot) : [...row.timings, slot],
  });
  return (
    <>
      <Field label="Name" wide>
        <input aria-label={`Name ${n}`} value={row.name} onChange={(e) => onChange({ name: e.target.value })} />
      </Field>
      <Field label="Strength">
        <input aria-label={`Strength ${n}`} value={row.strength} onChange={(e) => onChange({ strength: e.target.value })} />
      </Field>
      <Field label="Dose each time">
        <input aria-label={`Dose each time ${n}`} value={row.units} inputMode="decimal"
               onChange={(e) => onChange({ units: e.target.value })} />
      </Field>
      <Field label="How often">
        <select aria-label={`How often ${n}`} value={row.frequency}
                onChange={(e) => onChange({ frequency: e.target.value as Frequency })}>
          <option value="">Choose…</option>
          <option value="daily">Every day</option>
          <option value="weekly">Once a week</option>
          <option value="as_needed">Only when needed (no reminder)</option>
        </select>
      </Field>
      {row.frequency === "weekly" && (
        <Field label="Day">
          <select aria-label={`Day ${n}`} value={row.day} onChange={(e) => onChange({ day: e.target.value })}>
            <option value="">Choose…</option>
            {DAYS.map((d) => <option key={d} value={d}>{d[0].toUpperCase() + d.slice(1)}</option>)}
          </select>
        </Field>
      )}
      <Field label="For how many days">
        <input aria-label={`For how many days ${n}`} value={row.duration} inputMode="numeric" placeholder="Ongoing"
               onChange={(e) => onChange({ duration: e.target.value })} />
      </Field>
      <fieldset className="field wide">
        <legend>Time of day</legend>
        <div className="chips">
          {SLOTS.map((slot) => (
            <label key={slot} className="chip">
              <input type="checkbox" aria-label={`${slot} ${n}`} checked={row.timings.includes(slot)}
                     disabled={row.frequency === "as_needed"} onChange={() => toggle(slot)} />
              {slot[0].toUpperCase() + slot.slice(1)}
            </label>
          ))}
        </div>
      </fieldset>
      <Field label="Notes" wide>
        <input aria-label={`Notes ${n}`} value={row.instructions}
               onChange={(e) => onChange({ instructions: e.target.value })} />
      </Field>
    </>
  );
}
