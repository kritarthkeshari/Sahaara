import { useState } from "react";
import { api, ApiError } from "../api";
import { formatPartial, isCurrent, isoDay, medicineName } from "../history";
import type { HistoryEntry, MedicalHistory } from "../types";

// The parent's own medical history on their screen (SCOPE S15), to show at a
// clinic. Read-only: the family writes it. Hindi first with English beside it,
// like the rest of the parent's screen; names and notes stay as typed. It loads
// on a tap, so health details aren't on screen until the parent wants them.

const since = (date: string | null) => (date ? `${formatPartial(date)} से · since ${formatPartial(date)}` : null);

function period(e: HistoryEntry): string | null {
  if (!e.until) return since(e.since);
  if (!e.since || e.since === e.until) return formatPartial(e.until);
  return `${formatPartial(e.since)} – ${formatPartial(e.until)}`;
}

export default function ParentHistory({ parentId }: { parentId: string }) {
  const [history, setHistory] = useState<MedicalHistory | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function open() {
    setLoading(true);
    setError(null);
    try {
      setHistory(await api<MedicalHistory>(`/parents/${parentId}/history`));
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "कुछ गड़बड़ हुई · Something went wrong");
    } finally {
      setLoading(false);
    }
  }

  if (!history) {
    return (
      <div className="parent-history">
        <button className="big" disabled={loading} onClick={open}>
          📋 मेरी सेहत की जानकारी <small>My medical history</small>
        </button>
        {error && <p role="alert">{error}</p>}
      </div>
    );
  }

  const { profile, entries, medicines } = history;
  const allergies = entries.filter((e) => e.kind === "allergy" && !e.until);
  const current = medicines.filter((m) => isCurrent(m, isoDay(new Date())));
  const list = (kind: HistoryEntry["kind"]) => entries.filter((e) => e.kind === kind);

  const section = (title: string, items: HistoryEntry[]) => items.length > 0 && (
    <>
      <h4>{title}</h4>
      <ul className="condition-list">
        {items.map((e) => (
          <li key={e.id}>
            <b>{e.title}</b>
            <p className="muted">{[period(e), e.details].filter(Boolean).join(" · ")}</p>
          </li>
        ))}
      </ul>
    </>
  );

  return (
    <article className="card parent-history">
      <div className="card-head">
        <h3>मेरी सेहत की जानकारी · My medical history</h3>
        <button onClick={() => setHistory(null)}>बंद करें · Close</button>
      </div>
      <p className="muted small">डॉक्टर को यह दिखाएँ · Show this to the doctor</p>

      <div className={`allergy-box${allergies.length ? " has" : ""}`}>
        <b>{allergies.length ? "⚠️ " : ""}एलर्जी · Allergies</b>
        {/* Not recorded isn't the same as none. */}
        {allergies.length === 0 && (
          <p>कोई एलर्जी लिखी नहीं है। हो तो डॉक्टर को बताएँ · None recorded. If you have one, tell the doctor.</p>
        )}
        {allergies.map((a) => (
          <p key={a.id}><strong>{a.title}</strong>{a.details && ` · ${a.details}`}</p>
        ))}
      </div>

      <dl className="facts">
        <div><dt>ब्लड ग्रुप · Blood group</dt><dd>{profile.blood_group ?? "पता नहीं · Not recorded"}</dd></div>
        <div>
          <dt>मेरे डॉक्टर · My doctor</dt>
          <dd>
            {profile.doctor_name ?? "पता नहीं · Not recorded"}
            {profile.doctor_phone && (
              <a href={`tel:${profile.doctor_phone.replace(/[ -]/g, "")}`}>📞 {profile.doctor_phone}</a>
            )}
          </dd>
        </div>
        {profile.hospital && <div><dt>अस्पताल · Hospital</dt><dd>{profile.hospital}</dd></div>}
      </dl>

      {section("बीमारियाँ · Conditions", list("condition"))}

      <h4>अभी की दवाइयाँ · Medicines now</h4>
      {current.length === 0 && <p className="muted">कोई दवाई नहीं · None</p>}
      <ul className="condition-list">
        {current.map((m) => {
          const reason = entries.find((e) => e.id === m.condition_id);
          return (
            <li key={m.id}>
              <b>{medicineName(m)}</b>
              <p className="muted">{[since(m.taking_since), reason?.title].filter(Boolean).join(" · ")}</p>
            </li>
          );
        })}
      </ul>

      {section("ऑपरेशन · Operations", list("surgery"))}
      {section("पुरानी दवाइयाँ · Past medicines", list("past_medicine"))}
      {profile.care_notes && <p className="notice"><b>ध्यान दें · Good to know:</b> {profile.care_notes}</p>}
      <p className="muted small">
        यह आपके परिवार ने लिखा है। कुछ ग़लत हो तो उन्हें बताएँ · Your family wrote this. If something is wrong, tell them.
      </p>
    </article>
  );
}
