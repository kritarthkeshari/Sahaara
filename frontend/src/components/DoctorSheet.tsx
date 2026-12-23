import { Printer, TriangleAlert } from "lucide-react";
import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { formatPartial, isCurrent, isoDay, medicineName } from "../history";
import { formatDate, formatValue, POSITION_TEXT, rangeText } from "../lab";
import type { AdherenceDay, LabResult, MedicalHistory, Medicine, Parent } from "../types";
import { dayLabel, summary } from "./AdherenceChart";
import { scheduleText } from "./MedicineList";
import { Button, ErrorNote, Loading, LogoMark, Table } from "../ui";

// The doctor visit sheet (SCOPE S16): one page to print and hand to the doctor.
// It only repeats what the app already has: the family's medical history, the
// approved medicines, the last 14 days of doses and the approved lab values.
// No AI writes any of it and it gives no advice. "Not recorded" is said out
// loud, so a gap in the records never reads as "none".

type Data = {
  history: MedicalHistory;
  medicines: Medicine[];
  days: AdherenceDay[];
  labs: LabResult[];
};

const EARLIER_VALUES = 3; // enough to see a direction and still fit one page

// One row per test: its newest value, and the few before it (newest first).
export function labRows(labs: LabResult[]): { latest: LabResult; earlier: LabResult[] }[] {
  const byTest = new Map<string, LabResult[]>();
  for (const r of labs) byTest.set(r.test, [...(byTest.get(r.test) ?? []), r]);
  return [...byTest.values()].map((results) => {
    const [latest, ...rest] = results.sort((a, b) => b.collected_on.localeCompare(a.collected_on));
    return { latest, earlier: rest.slice(0, EARLIER_VALUES) };
  });
}

export default function DoctorSheet({ parent }: { parent: Parent }) {
  const [data, setData] = useState<Data | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    // All or nothing: a sheet with a part missing could mislead a doctor.
    Promise.all([
      api<MedicalHistory>(`/parents/${parent.id}/history`),
      api<Medicine[]>(`/parents/${parent.id}/medicines`),
      api<AdherenceDay[]>(`/parents/${parent.id}/adherence?days=14`),
      api<LabResult[]>(`/parents/${parent.id}/lab-results`),
    ])
      .then(([history, medicines, days, labs]) => setData({ history, medicines, days, labs }))
      .catch((e) => setError(e instanceof ApiError ? e.detail : "Couldn't load the records"));
  }, [parent.id]);

  return (
    <div className="stack">
      <header className="section-title no-print">
        <div>
          <h2>Doctor visit sheet</h2>
          <p>One page to print and hand to the doctor. It only repeats your records: no AI writes it.</p>
        </div>
        <Button variant="primary" icon={Printer} disabled={!data} onClick={() => window.print()}>
          Print or save as PDF
        </Button>
      </header>
      <ErrorNote>{error}</ErrorNote>
      {!data && !error && <Loading lines={8} />}
      {data && <Sheet parent={parent} {...data} />}
    </div>
  );
}

function Sheet({ parent, history, medicines, days, labs }: Data & { parent: Parent }) {
  const { profile, entries } = history;
  const now = new Date();
  const today = isoDay(now);
  const ofKind = (kind: string) => entries.filter((e) => e.kind === kind);
  const allergies = ofKind("allergy").filter((e) => !e.until);
  const conditions = ofKind("condition");
  const surgeries = ofKind("surgery");
  const pastMedicines = ofKind("past_medicine");
  const current = history.medicines.filter((m) => isCurrent(m, today));
  const stopped = history.medicines.filter((m) => !isCurrent(m, today));
  const doses = summary(days);
  const missedDays = days.filter((d) => d.missed > 0);

  return (
    <article className="doctor-sheet">
      <header>
        <LogoMark />
        <h2>{parent.name}</h2>
        <p>
          {profile.birth_year ? `Age about ${now.getFullYear() - profile.birth_year}` : "Age not recorded"}
          {" · "}Blood group: {profile.blood_group ?? "not recorded"}
          {profile.doctor_name && ` · Regular doctor: ${profile.doctor_name}`}
        </p>
        <p className="muted small">Doctor visit sheet, made with CareBridge on {formatDate(today)}</p>
      </header>

      <div className={allergies.length ? "allergies has" : "allergies"}>
        <p>
          {allergies.length > 0 && <TriangleAlert aria-hidden="true" />}
          <b>Allergies: </b>
          {allergies.length
            ? allergies.map((a) => a.title + (a.details ? ` (${a.details})` : "")).join("; ")
            : "none recorded. Please ask."}
        </p>
      </div>

      <h3>Conditions</h3>
      {conditions.length === 0 && <p>None recorded.</p>}
      <ul>
        {conditions.map((c) => (
          <li key={c.id}>
            <b>{c.title}</b>, {c.since ? `since ${formatPartial(c.since)}` : "start not known"}
            {c.until && `, until ${formatPartial(c.until)}`}{c.details && `. ${c.details}`}
          </li>
        ))}
      </ul>

      <h3>Taking now</h3>
      {current.length === 0 ? <p>No current medicines recorded.</p> : (
        <Table heads={["Medicine", "How it's taken", "Since", "For"]}
               rows={current.map((m) => {
                 const schedule = medicines.find((x) => x.id === m.id);
                 const how = [
                   schedule?.units_per_dose && `${schedule.units_per_dose} per dose`,
                   schedule && scheduleText(schedule),
                   m.instructions,
                 ].filter(Boolean).join(" · ");
                 return {
                   key: m.id,
                   cells: [
                     <b>{medicineName(m)}</b>,
                     how || "–",
                     m.taking_since ? formatPartial(m.taking_since) : "Not recorded",
                     conditions.find((c) => c.id === m.condition_id)?.title ?? "Not recorded",
                   ],
                 };
               })} />
      )}

      <h3>Doses in the last 14 days</h3>
      {doses.due === 0 ? <p>No doses recorded in this period.</p> : (
        <p>
          <b>{doses.taken} of {doses.due} taken</b>, {doses.missed} missed
          {doses.notSent > 0 && `, ${doses.notSent} not asked (reminder not sent)`}.
          {missedDays.length > 0 &&
            ` Missed on: ${missedDays.map((d) => `${dayLabel(d.day)} (${d.missed})`).join(", ")}.`}
          <span className="muted small"> Counted from replies and the family&apos;s marks.
            &ldquo;Missed&rdquo; includes doses with no reply.</span>
        </p>
      )}

      <h3>Lab values</h3>
      {labs.length === 0 ? <p>None recorded.</p> : (
        <Table heads={["Test", "Latest", "Lab's range", "Earlier"]}
               rows={labRows(labs).map(({ latest: r, earlier }) => ({
                 key: r.test,
                 cells: [
                   r.name,
                   <>
                     <b>{formatValue(r.value)} {r.unit}</b> ({formatDate(r.collected_on)})
                     {(r.position === "above" || r.position === "below") && <>, {POSITION_TEXT[r.position]}</>}
                   </>,
                   rangeText(r.ref_low, r.ref_high),
                   earlier.map((e) => `${formatValue(e.value)} ${e.unit} (${formatDate(e.collected_on)})`)
                     .join(", ") || "–",
                 ],
               }))} />
      )}

      {(surgeries.length > 0 || pastMedicines.length > 0 || stopped.length > 0) && (
        <>
          <h3>Operations and past medicines</h3>
          <ul>
            {[...surgeries, ...pastMedicines].map((e) => (
              <li key={e.id}>
                {e.title}
                {e.since && `, ${formatPartial(e.since)}`}
                {e.until && e.until !== e.since && ` to ${formatPartial(e.until)}`}
                {e.details && `. ${e.details}`}
              </li>
            ))}
            {stopped.map((m) => (
              <li key={m.id}>{medicineName(m)}{m.end_date && `, ended ${formatPartial(m.end_date)}`}</li>
            ))}
          </ul>
        </>
      )}

      {profile.care_notes && <><h3>Good to know</h3><p>{profile.care_notes}</p></>}

      <h3>Questions for the doctor</h3>
      <div className="write-line" /><div className="write-line" /><div className="write-line" />

      <p className="muted small">
        Written by the family and counted by the app; not checked by a doctor. Lab values were read
        from the reports and approved by the family: please check the original papers.
      </p>
    </article>
  );
}
