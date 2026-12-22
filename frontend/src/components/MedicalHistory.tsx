import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { formatPartial, howLong, isCurrent, isoDay, medicineName, timeline } from "../history";
import type { HistoryEntry, HistoryMedicine, MedicalHistory as History } from "../types";
import { EntryForm, FactsForm, MedicineForm } from "./HistoryForms";

// The parent's medical history (SCOPE S15), in the order someone needs it:
// first what matters in an emergency, then conditions, medicines (since when,
// what for) and the timeline. The earner writes it; a caregiver reads it
// here, and the parent on their own screen (ParentHistory.tsx).
// All of it is typed by the family. No AI, and no advice here: what can be
// suggested from it is a section of its own (HomeRemedies.tsx).

type Props = {
  parentId: string;
  isOwner: boolean;
  onChanged: () => void; // anything saved: the home remedies depend on it
  onMedicineStopped: () => void; // the rest of the page shows medicines too
};

// What is open for editing: one thing at a time.
type Editing =
  | { what: "facts" }
  | { what: "entry"; entry: HistoryEntry | null }
  | { what: "medicine"; medicine: HistoryMedicine }
  | null;

export default function MedicalHistory({ parentId, isOwner, onChanged, onMedicineStopped }: Props) {
  const [history, setHistory] = useState<History | null>(null);
  const [editing, setEditing] = useState<Editing>(null);
  const [asking, setAsking] = useState<string | null>(null); // the id we're asking "sure?" about
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api<History>(`/parents/${parentId}/history`)
      .then(setHistory)
      .catch((e: ApiError) => setError(e.detail));
  }, [parentId]);

  useEffect(() => {
    load();
  }, [load]);

  async function run(action: () => Promise<unknown>, after?: () => void) {
    setError(null);
    setAsking(null);
    try {
      await action();
      load();
      onChanged();
      after?.();
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Couldn't save");
    }
  }

  if (!history) {
    return <section className="card"><h3>Medical history</h3><p>{error ?? "Loading…"}</p></section>;
  }

  const { profile, entries, medicines } = history;
  const today = new Date();
  const allergies = entries.filter((e) => e.kind === "allergy" && !e.until);
  const conditions = entries.filter((e) => e.kind === "condition");
  const current = medicines.filter((m) => isCurrent(m, isoDay(today)));
  const events = timeline(history, isoDay(today));
  const done = {
    onSaved: () => { setEditing(null); load(); onChanged(); },
    onCancel: () => setEditing(null),
  };

  // Edit and Delete for one entry; deleting asks first.
  const entryActions = (e: HistoryEntry) => isOwner && (
    <span className="entry-actions">
      <button className="link" aria-label={`Edit ${e.title}`}
              onClick={() => setEditing({ what: "entry", entry: e })}>Edit</button>
      {asking === e.id ? (
        <>
          <button onClick={() => run(() => api(`/history/${e.id}`, { method: "DELETE" }))}>Yes, delete</button>
          <button onClick={() => setAsking(null)}>Keep</button>
        </>
      ) : (
        <button className="link" aria-label={`Delete ${e.title}`} onClick={() => setAsking(e.id)}>Delete</button>
      )}
    </span>
  );

  return (
    <section className="card history">
      <div className="card-head">
        <h3>Medical history</h3>
        {isOwner && !editing && (
          <span className="entry-actions">
            <button onClick={() => setEditing({ what: "facts" })}>Edit key facts</button>
            <button className="primary" onClick={() => setEditing({ what: "entry", entry: null })}>
              Add to history
            </button>
          </span>
        )}
      </div>
      {error && <p role="alert">{error}</p>}

      {editing?.what === "facts" && <FactsForm parentId={parentId} profile={profile} {...done} />}
      {editing?.what === "entry" && (
        <EntryForm key={editing.entry?.id ?? "new"} parentId={parentId} entry={editing.entry} {...done} />
      )}
      {editing?.what === "medicine" && (
        <MedicineForm key={editing.medicine.id} medicine={editing.medicine} conditions={conditions} {...done} />
      )}

      <div className={`allergy-box${allergies.length ? " has" : ""}`}>
        <b>{allergies.length ? "⚠️ Allergies" : "Allergies"}</b>
        {/* "None recorded" is not "none": nobody should read it as safe. */}
        {allergies.length === 0 && <p>None recorded yet. Ask before giving a new medicine.</p>}
        {allergies.map((a) => (
          <p key={a.id}><strong>{a.title}</strong>{a.details && ` · ${a.details}`} {entryActions(a)}</p>
        ))}
      </div>

      <dl className="facts">
        <div><dt>Blood group</dt><dd>{profile.blood_group ?? "Not recorded"}</dd></div>
        <div>
          <dt>Age</dt>
          <dd>{profile.birth_year ? `About ${today.getFullYear() - profile.birth_year}` : "Not recorded"}</dd>
        </div>
        <div>
          <dt>Regular doctor</dt>
          <dd>
            {profile.doctor_name ?? "Not recorded"}
            {profile.doctor_phone && (
              <> <a href={`tel:${profile.doctor_phone.replace(/[ -]/g, "")}`}>📞 {profile.doctor_phone}</a></>
            )}
          </dd>
        </div>
        <div><dt>Preferred hospital</dt><dd>{profile.hospital ?? "Not recorded"}</dd></div>
      </dl>
      {profile.care_notes && <p className="notice"><b>Good to know:</b> {profile.care_notes}</p>}

      <div className="split even history-columns">
        <div>
          <h4>Diagnosed with</h4>
          {conditions.length === 0 && <p className="muted">No conditions recorded yet.</p>}
          <ul className="condition-list">
            {conditions.map((c) => (
              <li key={c.id}>
                <b>{c.title}</b> {c.until && <span className="badge neutral">Past</span>}
                <p className="small muted">
                  {c.since ? `Since ${formatPartial(c.since)}` : "Start date not known"}
                  {c.until ? ` until ${formatPartial(c.until)}` : c.since && ` · ${howLong(c.since, today)}`}
                  {c.details && ` · ${c.details}`}
                </p>
                {entryActions(c)}
              </li>
            ))}
          </ul>

          <h4>Taking now</h4>
          {current.length === 0 && <p className="muted">No medicines right now.</p>}
          <ul className="condition-list">
            {current.map((m) => {
              const reason = conditions.find((c) => c.id === m.condition_id);
              return (
                <li key={m.id}>
                  <b>{medicineName(m)}</b>{" "}
                  {reason && <span className="badge info">For {reason.title}</span>}
                  <p className="small muted">
                    {m.taking_since
                      ? `Since ${formatPartial(m.taking_since)} · ${howLong(m.taking_since, today)}`
                      : `Start not recorded (reminders since ${formatPartial(m.start_date)})`}
                    {m.instructions && ` · ${m.instructions}`}
                  </p>
                  {isOwner && (
                    <span className="entry-actions">
                      <button className="link" aria-label={`Edit ${medicineName(m)}`}
                              onClick={() => setEditing({ what: "medicine", medicine: m })}>Edit</button>
                      {asking === m.id ? (
                        <>
                          <span className="small">Its reminders will end. Only stop what the doctor stopped.</span>
                          <button onClick={() => run(() => api(`/medicines/${m.id}/stop`, { method: "POST" }),
                                                     onMedicineStopped)}>Yes, stop it</button>
                          <button onClick={() => setAsking(null)}>Keep</button>
                        </>
                      ) : (
                        <button className="link" aria-label={`Stop ${medicineName(m)}`}
                                onClick={() => setAsking(m.id)}>Stop</button>
                      )}
                    </span>
                  )}
                </li>
              );
            })}
          </ul>
        </div>

        <div>
          <h4>Timeline</h4>
          {events.length === 0 && <p className="muted">Entries with a date appear here.</p>}
          <ol className="timeline">
            {events.map((e) => (
              <li key={e.key} className="reveal">
                <span className="timeline-icon" aria-hidden="true">{e.icon}</span>
                <span className="timeline-date">{formatPartial(e.date)}</span>
                <b>{e.title}</b>
                {e.note && <p className="small muted">{e.note}</p>}
              </li>
            ))}
          </ol>
          {/* Operations and past medicines have no list of their own: change them here. */}
          {isOwner && entries.some((e) => e.kind === "surgery" || e.kind === "past_medicine") && (
            <details>
              <summary>Correct operations and past medicines</summary>
              <ul className="condition-list">
                {entries.filter((e) => e.kind === "surgery" || e.kind === "past_medicine").map((e) => (
                  <li key={e.id}>{e.title} {entryActions(e)}</li>
                ))}
              </ul>
            </details>
          )}
        </div>
      </div>
      <p className="muted small">Written by the family, not checked by a doctor. Show the original papers to a doctor.</p>
    </section>
  );
}
