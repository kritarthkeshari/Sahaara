import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { formatPartial } from "../history";
import type { HomeRemedies as Remedies, RemedySource, RemedySuggestion } from "../types";

// Home remedies for the parent's diagnoses (SCOPE S18), for the earner and
// caregivers. The API takes them from a fixed list of public health pages and
// checks each one against the parent's medicines, other diagnoses and
// allergies. This component only shows the answer. No AI.

const BADGES: Record<RemedySuggestion["status"], { tone: string; text: string }> = {
  good: { tone: "ok", text: "Good to do" },
  weak: { tone: "neutral", text: "Weak evidence" },
  ask: { tone: "warn", text: "Ask the doctor first" },
  avoid: { tone: "bad", text: "Avoid" },
};

function SourceLink({ source }: { source: RemedySource }) {
  return <a href={source.url} target="_blank" rel="noreferrer">{source.name}</a>;
}

function RemedyTile({ suggestion }: { suggestion: RemedySuggestion }) {
  const { remedy, helps, status, notes } = suggestion;
  const badge = BADGES[status];
  return (
    <li className={`remedy ${badge.tone} tilt reveal`}>
      <div className="remedy-head">
        <span className="remedy-icon" aria-hidden="true">{remedy.icon}</span>
        <span className={`badge ${badge.tone}`}>{badge.text}</span>
      </div>
      <b>{remedy.title}</b>
      {/* A tip, or what speaks against it, from this parent's own records. */}
      {notes.map((n) => (
        <p key={n.because + n.reason} className="remedy-note">
          <b>Because of {n.because}:</b> {n.reason}{" "}
          {n.source && <SourceLink source={n.source} />}
        </p>
      ))}
      <p>{remedy.how}</p>
      {helps.length > 0 && (
        <p className="remedy-tags">
          {helps.map((h) => <span key={h} className="badge info">For {h}</span>)}
        </p>
      )}
      <details className="small">
        <summary>Why, and where it&apos;s from</summary>
        <p>{remedy.why}</p>
        <ul>
          {remedy.sources.map((s) => <li key={s.url}><SourceLink source={s} /></li>)}
        </ul>
      </details>
    </li>
  );
}

type Props = {
  parentId: string;
  name: string;
  version: number; // goes up when the history or a medicine changes: check again
};

export default function HomeRemedies({ parentId, name, version }: Props) {
  const [remedies, setRemedies] = useState<Remedies | null>(null);
  const [filter, setFilter] = useState<string | null>(null); // one diagnosis, or all
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let latest = true; // an older answer must not replace a newer one
    api<Remedies>(`/parents/${parentId}/remedies`)
      .then((r) => { if (latest) { setRemedies(r); setError(null); } })
      .catch((e: ApiError) => { if (latest) setError(e.detail); });
    return () => { latest = false; };
  }, [parentId, version]);

  if (error || !remedies) {
    return (
      <section className="card">
        <h3>Home remedies</h3>
        <p role={error ? "alert" : undefined}>{error ?? "Loading…"}</p>
      </section>
    );
  }

  const { suggestions, see_doctor, no_remedies_for, medicines_without_rules } = remedies;
  const diagnoses = [...new Set(suggestions.flatMap((s) => s.helps))];
  // The chosen diagnosis may have been deleted from the history meanwhile.
  const chosen = filter && diagnoses.includes(filter) ? filter : null;
  const visible = suggestions.filter((s) =>
    !chosen || s.helps.includes(chosen) || s.notes.some((n) => n.because.includes(chosen)));
  const good = visible.filter((s) => s.status === "good");
  const check = visible.filter((s) => s.status !== "good");

  return (
    <section className="card remedies">
      <h3>Home remedies</h3>
      {suggestions.length === 0 ? (
        <p className="muted">
          Add what {name} is diagnosed with to the medical history, and remedies for it appear here.
        </p>
      ) : (
        <p className="notice">
          <b>These go alongside the medicines, never instead of them.</b> Each one is checked
          against {name}&apos;s medicines, diagnoses and allergies.
        </p>
      )}

      {diagnoses.length > 1 && (
        <div className="remedy-filter" role="group" aria-label="Show remedies for">
          {[null, ...diagnoses].map((d) => (
            <button key={d ?? "all"} aria-pressed={chosen === d} onClick={() => setFilter(d)}>
              {d ?? "All"}
            </button>
          ))}
        </div>
      )}

      {good.length > 0 && (
        <>
          <h4>Good to do at home</h4>
          <ul className="remedy-grid">
            {good.map((s) => <RemedyTile key={s.remedy.key} suggestion={s} />)}
          </ul>
        </>
      )}
      {check.length > 0 && (
        <>
          <h4>Check before trying</h4>
          <ul className="remedy-grid">
            {check.map((s) => <RemedyTile key={s.remedy.key} suggestion={s} />)}
          </ul>
        </>
      )}

      {see_doctor.length > 0 && (
        <div className="doctor-box">
          <b>🩺 When to talk to the doctor instead</b>
          {see_doctor.map((d) => (
            <p key={d.condition + d.when}>
              <strong>{d.condition}:</strong> {d.when} <SourceLink source={d.source} />
            </p>
          ))}
        </div>
      )}

      {/* What the check doesn't know is said, never passed over as if it were safe. */}
      {medicines_without_rules.length > 0 && (
        <p className="small warn-text">
          This check has no rules for {medicines_without_rules.join(", ")}. Ask the doctor or a
          pharmacist before trying something new with it.
        </p>
      )}
      {no_remedies_for.length > 0 && (
        <p className="small muted">No remedies on the list for {no_remedies_for.join(", ")}.</p>
      )}
      <p className="small muted">
        A fixed list, not AI, from public health pages read on {formatPartial(remedies.pages_read_on)}.
        No doctor has reviewed it, and it knows only some medicines, so ask before trying something new.
      </p>
    </section>
  );
}
