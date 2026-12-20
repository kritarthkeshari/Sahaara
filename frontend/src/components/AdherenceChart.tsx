import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import type { AdherenceDay } from "../types";

// The last 14 days of doses for one parent, as stacked columns: taken, missed,
// reminder not sent, and still to come. Plain HTML and CSS, no chart library.
// Every number is counted by the API from the dose records
// (GET /parents/{id}/adherence); nothing here is estimated.
//
// Accessibility: each column can be focused and has the day's counts as its
// label, colour is never the only cue (legend + tooltip), and the same numbers
// are in a table under "Show as a table".

type SeriesKey = "taken" | "missed" | "not_sent" | "pending";

// Bottom to top. Colours are the chart palette's first four slots (styles.css).
export const SERIES: { key: SeriesKey; label: string }[] = [
  { key: "taken", label: "Taken" },
  { key: "missed", label: "Missed" },
  { key: "not_sent", label: "Reminder not sent" },
  { key: "pending", label: "Still to come" },
];

const total = (d: AdherenceDay) => d.taken + d.missed + d.not_sent + d.pending;

export function dayLabel(day: string): string {
  // "2026-12-20" -> "Sun 20 Dec". Parsed as UTC so the date never shifts.
  return new Date(`${day}T00:00:00Z`).toLocaleDateString("en-GB", {
    weekday: "short", day: "numeric", month: "short", timeZone: "UTC",
  });
}

export function describe(d: AdherenceDay): string {
  return `${dayLabel(d.day)}: ` + SERIES.map((s) => `${d[s.key]} ${s.label.toLowerCase()}`).join(", ");
}

// Of the doses whose time has come (taken, missed or not sent), how many were taken.
export function summary(days: AdherenceDay[]) {
  const taken = days.reduce((n, d) => n + d.taken, 0);
  const missed = days.reduce((n, d) => n + d.missed, 0);
  const notSent = days.reduce((n, d) => n + d.not_sent, 0);
  const due = taken + missed + notSent;
  return { taken, missed, notSent, due, percent: due ? Math.round((taken / due) * 100) : null };
}

// The top of the y-axis: the busiest day, rounded up to an even number (at least 2).
export function axisTop(days: AdherenceDay[]): number {
  const busiest = Math.max(0, ...days.map(total));
  return Math.max(2, Math.ceil(busiest / 2) * 2);
}

export default function AdherenceChart({ parentId, days = 14 }: { parentId: string; days?: number }) {
  const [data, setData] = useState<AdherenceDay[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<AdherenceDay[]>(`/parents/${parentId}/adherence?days=${days}`)
      .then(setData)
      .catch((e: ApiError) => setError(e.detail));
  }, [parentId, days]);

  if (error) return <p role="alert">{error}</p>;
  if (!data) return <p>Loading…</p>;
  if (data.every((d) => total(d) === 0)) {
    return <p className="muted">No doses in the last {days} days yet.</p>;
  }

  const s = summary(data);
  const top = axisTop(data);
  return (
    <figure className="chart">
      <div className="stats">
        <div className="stat">
          <b>{s.percent === null ? "–" : `${s.percent}%`}</b>
          <span>taken ({s.taken} of {s.due} due)</span>
        </div>
        <div className="stat"><b>{s.missed}</b><span>missed</span></div>
        <div className="stat"><b>{s.notSent}</b><span>reminder not sent</span></div>
      </div>

      <ul className="legend" aria-label="Legend">
        {SERIES.map((x) => (
          <li key={x.key}><span className={`swatch seg-${x.key}`} />{x.label}</li>
        ))}
      </ul>

      <div className="plot">
        <div className="y-axis" aria-hidden="true">
          <span style={{ bottom: "100%" }}>{top}</span>
          <span style={{ bottom: "50%" }}>{top / 2}</span>
          <span style={{ bottom: "0%" }}>0</span>
        </div>
        <div className="plot-area">
          <div className="gridline" style={{ bottom: "100%" }} />
          <div className="gridline" style={{ bottom: "50%" }} />
          <div className="bars">
            {data.map((d, i) => (
              <div key={d.day} className="col" tabIndex={0} aria-label={describe(d)}>
                <div className="stack">
                  {SERIES.filter((x) => d[x.key] > 0).map((x) => (
                    <div key={x.key} className={`seg seg-${x.key}`}
                         style={{ height: `${(d[x.key] / top) * 100}%` }} />
                  ))}
                </div>
                <span className="tick" aria-hidden="true">
                  {i === data.length - 1 ? "Today" : d.day.slice(8)}
                </span>
                <div className="tip" role="tooltip">
                  <b>{dayLabel(d.day)}</b>
                  {SERIES.map((x) => <span key={x.key}>{x.label}: {d[x.key]}</span>)}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <details>
        <summary>Show as a table</summary>
        <table>
          <thead>
            <tr><th>Day</th>{SERIES.map((x) => <th key={x.key}>{x.label}</th>)}</tr>
          </thead>
          <tbody>
            {data.map((d) => (
              <tr key={d.day}>
                <td>{dayLabel(d.day)}</td>
                {SERIES.map((x) => <td key={x.key}>{d[x.key]}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}
