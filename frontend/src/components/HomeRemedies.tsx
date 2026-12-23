import {
  AlarmClock, Apple, BedSingle, CakeSlice, Citrus, Coffee, CookingPot, Footprints, GlassWater, Leaf,
  Milk, Moon, Nut, Salad, Soup, Stethoscope, ThermometerSun, TriangleAlert, Utensils, Wheat,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { formatPartial } from "../history";
import type { HomeRemedies as Remedies, RemedySource, RemedySuggestion } from "../types";
import { Badge, Card, ErrorNote, Loading, Notice, type Tone } from "../ui";

// Home remedies for the parent's diagnoses (SCOPE S18), for the earner and
// caregivers. The API takes them from a fixed list of public health pages and
// checks each one against the parent's medicines, other diagnoses and
// allergies. This component only shows the answer. No AI.

const BADGES: Record<RemedySuggestion["status"], { tone: Tone; text: string }> = {
  good: { tone: "ok", text: "Good to do" },
  weak: { tone: "neutral", text: "Weak evidence" },
  ask: { tone: "warn", text: "Ask the doctor first" },
  avoid: { tone: "bad", text: "Avoid" },
};

// A drawing for each remedy on the backend's list, by its key. Herbs and spices, and any
// remedy added later, show a leaf.
const ICONS: Record<string, LucideIcon> = {
  walk: Footprints, shoes: Footprints, raise_bed: BedSingle, early_dinner: Moon,
  thyroid_gap: AlarmClock, packs: ThermometerSun, water: GlassWater, chai: Coffee, isabgol: Milk,
  lemon_honey: Citrus, fruit: Apple, nuts: Nut, greens: Salad, grains: Wheat, fibre: Soup,
  small_meals: Utensils, salt: CookingPot, low_sodium_salt: CookingPot, fats: CakeSlice,
};

function SourceLink({ source }: { source: RemedySource }) {
  return <a href={source.url} target="_blank" rel="noreferrer">{source.name}</a>;
}

function RemedyTile({ suggestion }: { suggestion: RemedySuggestion }) {
  const { remedy, helps, status, notes } = suggestion;
  const badge = BADGES[status];
  const Icon = ICONS[remedy.key] ?? Leaf;
  return (
    <li className="tile remedy">
      <header>
        <span className="empty-icon"><Icon aria-hidden="true" /></span>
        <Badge tone={badge.tone}>{badge.text}</Badge>
      </header>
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
        <p className="tags">{helps.map((h) => <Badge key={h} tone="info">For {h}</Badge>)}</p>
      )}
      <details>
        <summary>Why, and where it&apos;s from</summary>
        <p>{remedy.why}</p>
        <ul>
          {remedy.sources.map((s) => <li key={s.url}><SourceLink source={s} /></li>)}
        </ul>
      </details>
    </li>
  );
}

export default function HomeRemedies({ parentId, name }: { parentId: string; name: string }) {
  const [remedies, setRemedies] = useState<Remedies | null>(null);
  const [filter, setFilter] = useState<string | null>(null); // one diagnosis, or all
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<Remedies>(`/parents/${parentId}/remedies`)
      .then(setRemedies)
      .catch((e: ApiError) => setError(e.detail));
  }, [parentId]);

  if (error) return <ErrorNote>{error}</ErrorNote>;
  if (!remedies) return <Loading lines={6} />;

  const { suggestions, see_doctor, no_remedies_for, medicines_without_rules } = remedies;
  const diagnoses = [...new Set(suggestions.flatMap((s) => s.helps))];
  const visible = suggestions.filter((s) =>
    !filter || s.helps.includes(filter) || s.notes.some((n) => n.because.includes(filter)));
  const good = visible.filter((s) => s.status === "good");
  const check = visible.filter((s) => s.status !== "good");

  return (
    <div className="stack">
      <Card title="Home remedies" icon={Leaf}
            hint={`A fixed list, not AI, from public health pages read on ${formatPartial(remedies.pages_read_on)}.`}>
        {suggestions.length === 0 ? (
          <p className="muted">
            Add what {name} is diagnosed with to the medical history, and remedies for it appear here.
          </p>
        ) : (
          <Notice>
            <p>
              <b>These go alongside the medicines, never instead of them.</b> Each one is checked
              against {name}&apos;s medicines, diagnoses and allergies.
            </p>
          </Notice>
        )}

        {diagnoses.length > 1 && (
          <div className="chips" role="group" aria-label="Show remedies for">
            {[null, ...diagnoses].map((d) => (
              <button key={d ?? "all"} type="button" className="chip" aria-pressed={filter === d}
                      onClick={() => setFilter(d)}>
                {d ?? "All"}
              </button>
            ))}
          </div>
        )}

        {good.length > 0 && (
          <>
            <h3>Good to do at home</h3>
            <ul className="grid-3 remedy-grid">
              {good.map((s) => <RemedyTile key={s.remedy.key} suggestion={s} />)}
            </ul>
          </>
        )}
        {check.length > 0 && (
          <>
            <h3>Check before trying</h3>
            <ul className="grid-3 remedy-grid">
              {check.map((s) => <RemedyTile key={s.remedy.key} suggestion={s} />)}
            </ul>
          </>
        )}

        {/* What the check doesn't know is said, never passed over as if it were safe. */}
        {medicines_without_rules.length > 0 && (
          <p className="warn-text small">
            <TriangleAlert aria-hidden="true" />
            This check has no rules for {medicines_without_rules.join(", ")}. Ask the doctor or a
            pharmacist before trying something new with it.
          </p>
        )}
        {no_remedies_for.length > 0 && (
          <p className="muted small">No remedies on the list for {no_remedies_for.join(", ")}.</p>
        )}
        <p className="muted small">
          No doctor has reviewed it, and it knows only some medicines, so ask before trying something new.
        </p>
      </Card>

      {see_doctor.length > 0 && (
        <Card title="When to talk to the doctor instead" icon={Stethoscope}>
          <ul className="rows">
            {see_doctor.map((d) => (
              <li key={d.condition + d.when} className="row">
                <div>
                  <b>{d.condition}</b>
                  <p>{d.when} <SourceLink source={d.source} /></p>
                </div>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}
