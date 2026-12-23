import {
  Cake, ClipboardList, Droplet, History as HistoryIcon, Hospital, Pencil, Phone, Pill, Plus,
  Scissors, Stethoscope, Trash2, TriangleAlert, type LucideIcon,
} from "lucide-react";
import { useCallback, useEffect, useState, type ReactNode } from "react";
import { api, ApiError } from "../api";
import { formatPartial, howLong, isCurrent, isoDay, medicineName, timeline, type TimelineItem } from "../history";
import type { HistoryEntry, HistoryMedicine, MedicalHistory as History } from "../types";
import { Badge, Button, Card, ErrorNote, Loading, Notice } from "../ui";
import { EntryForm, FactsForm, MedicineForm } from "./HistoryForms";

// The parent's medical history (SCOPE S15), in the order someone needs it:
// first what matters in an emergency, then conditions, medicines (since when,
// what for) and the timeline. The earner writes it; a caregiver reads it
// here, and the parent on their own page (ParentHistory.tsx).
// All of it is typed by the family. No AI, and no advice here: what can be
// suggested from it is a page of its own (HomeRemedies.tsx).

// What is open for editing: one thing at a time, and its form opens in its own place.
type Editing =
  | { what: "facts" }
  | { what: "new" }
  | { what: "entry" | "medicine"; id: string }
  | null;

const EVENT_ICONS: Record<TimelineItem["kind"], LucideIcon> = {
  condition: Stethoscope, allergy: TriangleAlert, surgery: Scissors, past_medicine: Pill, medicine: Pill,
};

export default function MedicalHistory({ parentId, isOwner }: { parentId: string; isOwner: boolean }) {
  const [history, setHistory] = useState<History | null>(null);
  const [editing, setEditing] = useState<Editing>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api<History>(`/parents/${parentId}/history`)
      .then(setHistory)
      .catch((e: ApiError) => setError(e.detail));
  }, [parentId]);

  useEffect(() => {
    load();
  }, [load]);

  // Delete an entry or stop a medicine, then load everything again.
  async function run(path: string, method: "DELETE" | "POST") {
    setError(null);
    try {
      await api(path, { method });
      load();
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Couldn't save");
    }
  }

  if (!history) return error ? <ErrorNote>{error}</ErrorNote> : <Loading lines={6} />;

  const { profile, entries, medicines } = history;
  const today = new Date();
  const allergies = entries.filter((e) => e.kind === "allergy" && !e.until);
  const conditions = entries.filter((e) => e.kind === "condition");
  const current = medicines.filter((m) => isCurrent(m, isoDay(today)));
  // Operations, past medicines and ended allergies show in the timeline only.
  const past = entries.filter((e) => e.kind === "surgery" || e.kind === "past_medicine"
    || (e.kind === "allergy" && e.until));
  const events = timeline(history, isoDay(today));

  const isEditing = (what: "entry" | "medicine", id: string) =>
    editing !== null && editing.what === what && "id" in editing && editing.id === id;
  const done = {
    onSaved: () => { setEditing(null); load(); },
    onCancel: () => setEditing(null),
  };

  // One entry: its form while it's being corrected, otherwise what it says and its buttons.
  const entryRow = (e: HistoryEntry, text: ReactNode) => (
    <li key={e.id} className="row">
      {isEditing("entry", e.id) ? <EntryForm parentId={parentId} entry={e} {...done} /> : (
        <>
          <div>{text}</div>
          {isOwner && (
            <RowActions name={e.title} onEdit={() => setEditing({ what: "entry", id: e.id })}
                        remove="Delete" confirm="Yes, delete" onRemove={() => run(`/history/${e.id}`, "DELETE")} />
          )}
        </>
      )}
    </li>
  );

  return (
    <div className="stack">
      <ErrorNote>{error}</ErrorNote>
      {editing?.what === "new" && (
        <Card title="Add to history" icon={Plus}>
          <EntryForm parentId={parentId} entry={null} {...done} />
        </Card>
      )}

      <Card title="Medical history" icon={ClipboardList}
            hint="Written by the family, not checked by a doctor. Show the original papers to a doctor."
            actions={isOwner && (
              <>
                <Button icon={Pencil} onClick={() => setEditing({ what: "facts" })}>Edit key facts</Button>
                <Button variant="primary" icon={Plus} onClick={() => setEditing({ what: "new" })}>
                  Add to history
                </Button>
              </>
            )}>
        {/* What matters in an emergency comes first. */}
        <div className={allergies.length ? "allergies has" : "allergies"}>
          <h3>{allergies.length > 0 && <TriangleAlert aria-hidden="true" />}Allergies</h3>
          {/* "None recorded" is not "none": nobody should read it as safe. */}
          {allergies.length === 0 && <p>None recorded yet. Ask before giving a new medicine.</p>}
          {allergies.length > 0 && (
            <ul className="rows">
              {allergies.map((a) => entryRow(a, <><b>{a.title}</b>{a.details && <small>{a.details}</small>}</>))}
            </ul>
          )}
        </div>
        {editing?.what === "facts"
          ? <FactsForm parentId={parentId} profile={profile} {...done} />
          : <Facts profile={profile} year={today.getFullYear()} />}
      </Card>

      <div className="grid-2">
        <div className="stack">
          <Card title="Diagnosed with" icon={Stethoscope}>
            {conditions.length === 0 && <p className="muted">No conditions recorded yet.</p>}
            <ul className="rows">
              {conditions.map((c) => entryRow(c, (
                <>
                  <b>{c.title}</b>{c.until && <Badge>Past</Badge>}
                  <small>
                    {c.since ? `Since ${formatPartial(c.since)}` : "Start date not known"}
                    {c.until ? ` until ${formatPartial(c.until)}` : c.since && ` · ${howLong(c.since, today)}`}
                    {c.details && ` · ${c.details}`}
                  </small>
                </>
              )))}
            </ul>
          </Card>

          <Card title="Taking now" icon={Pill}>
            {current.length === 0 && <p className="muted">No medicines right now.</p>}
            <ul className="rows">
              {current.map((m) => (
                <li key={m.id} className="row">
                  {isEditing("medicine", m.id) ? <MedicineForm medicine={m} conditions={conditions} {...done} /> : (
                    <>
                      <MedicineText medicine={m} today={today}
                                    reason={conditions.find((c) => c.id === m.condition_id)?.title} />
                      {isOwner && (
                        <RowActions name={medicineName(m)} onEdit={() => setEditing({ what: "medicine", id: m.id })}
                                    remove="Stop" confirm="Yes, stop it"
                                    warning="Its reminders will end. Only stop what the doctor stopped."
                                    onRemove={() => run(`/medicines/${m.id}/stop`, "POST")} />
                      )}
                    </>
                  )}
                </li>
              ))}
            </ul>
          </Card>
        </div>

        <Card title="Timeline" icon={HistoryIcon}>
          {events.length === 0 && <p className="muted">Entries with a date appear here.</p>}
          <ol className="timeline">
            {events.map((e) => {
              const Icon = EVENT_ICONS[e.kind];
              return (
                <li key={e.key}>
                  <span className="timeline-icon"><Icon aria-hidden="true" /></span>
                  <div>
                    <span className="timeline-date">{formatPartial(e.date)}</span>
                    <b>{e.title}</b>
                    {e.note && <small>{e.note}</small>}
                  </div>
                </li>
              );
            })}
          </ol>
          {isOwner && past.length > 0 && (
            <details>
              <summary>Correct past entries</summary>
              <ul className="rows">{past.map((e) => entryRow(e, <b>{e.title}</b>))}</ul>
            </details>
          )}
        </Card>
      </div>
    </div>
  );
}

function Facts({ profile, year }: { profile: History["profile"]; year: number }) {
  return (
    <>
      <dl className="facts">
        <Fact icon={Droplet} label="Blood group">{profile.blood_group ?? "Not recorded"}</Fact>
        <Fact icon={Cake} label="Age">
          {profile.birth_year ? `About ${year - profile.birth_year}` : "Not recorded"}
        </Fact>
        <Fact icon={Stethoscope} label="Regular doctor">
          {profile.doctor_name ?? "Not recorded"}
          {profile.doctor_phone && <PhoneLink phone={profile.doctor_phone} />}
        </Fact>
        <Fact icon={Hospital} label="Preferred hospital">{profile.hospital ?? "Not recorded"}</Fact>
      </dl>
      {profile.care_notes && <Notice><p><b>Good to know:</b> {profile.care_notes}</p></Notice>}
    </>
  );
}

// One key fact. The parent's own page uses it too.
export function Fact({ icon: Icon, label, children }: { icon: LucideIcon; label: string; children: ReactNode }) {
  return (
    <div>
      <dt><Icon aria-hidden="true" />{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

export function PhoneLink({ phone }: { phone: string }) {
  return <a className="phone" href={`tel:${phone.replace(/[ -]/g, "")}`}><Phone aria-hidden="true" />{phone}</a>;
}

function MedicineText({ medicine: m, reason, today }: { medicine: HistoryMedicine; reason?: string; today: Date }) {
  return (
    <div>
      <b>{medicineName(m)}</b>
      {reason && <Badge tone="info">For {reason}</Badge>}
      <small>
        {m.taking_since
          ? `Since ${formatPartial(m.taking_since)} · ${howLong(m.taking_since, today)}`
          : `Start not recorded (reminders since ${formatPartial(m.start_date)})`}
        {m.instructions && ` · ${m.instructions}`}
      </small>
    </div>
  );
}

type ActionsProps = {
  name: string; // what the buttons are about, for screen readers
  onEdit: () => void;
  remove: "Delete" | "Stop";
  confirm: string; // the button that really does it
  warning?: string;
  onRemove: () => void;
};

// Edit and Delete (or Stop) for one row. The second one asks first.
function RowActions({ name, onEdit, remove, confirm, warning, onRemove }: ActionsProps) {
  const [asking, setAsking] = useState(false);
  if (asking) {
    return (
      <div className="row-actions asking">
        {warning && <span className="small">{warning}</span>}
        <Button size="sm" variant="danger" onClick={() => { setAsking(false); onRemove(); }}>{confirm}</Button>
        <Button size="sm" onClick={() => setAsking(false)}>Keep</Button>
      </div>
    );
  }
  return (
    <div className="row-actions">
      <Button size="sm" variant="ghost" icon={Pencil} aria-label={`Edit ${name}`} onClick={onEdit}>Edit</Button>
      <Button size="sm" variant="ghost" icon={remove === "Delete" ? Trash2 : Pill}
              aria-label={`${remove} ${name}`} onClick={() => setAsking(true)}>{remove}</Button>
    </div>
  );
}
