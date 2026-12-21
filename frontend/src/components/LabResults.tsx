import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { formatDate, formatValue, POSITION_TEXT, rangeText } from "../lab";
import type { LabResult, LabTest } from "../types";
import LabTrendChart from "./LabTrendChart";

// The parent's approved lab values (SCOPE S14): one small chart per test, in
// the app's test order, and every value in a table. Only values the earner
// approved come from the API; the AI's unapproved reading never shows here.

export default function LabResults({ parentId }: { parentId: string }) {
  const [results, setResults] = useState<LabResult[] | null>(null);
  const [tests, setTests] = useState<LabTest[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api<LabResult[]>(`/parents/${parentId}/lab-results`), api<LabTest[]>("/lab-tests")])
      .then(([r, t]) => {
        setResults(r);
        setTests(t);
      })
      .catch((e: ApiError) => setError(e.detail));
  }, [parentId]);

  let body;
  if (error) body = <p role="alert">{error}</p>;
  else if (!results) body = <p>Loading…</p>;
  else if (results.length === 0) {
    body = (
      <p className="muted">
        No lab values yet. Upload a lab report: the values appear here once the earner approves them.
      </p>
    );
  } else {
    const shown = tests.filter((t) => results.some((r) => r.test === t.key));
    // Newest first in the table; the sort keeps the test order within a day.
    const newestFirst = [...results].sort((a, b) => b.collected_on.localeCompare(a.collected_on));
    body = (
      <>
        <p className="muted small">
          Values the earner approved, each compared with the range its lab printed. The app gives
          no advice about them: the doctor can explain what they mean.
        </p>
        <div className="trend-grid">
          {shown.map((t) => (
            <LabTrendChart key={t.key} test={t} results={results.filter((r) => r.test === t.key)} />
          ))}
        </div>
        <details>
          <summary>Show as a table</summary>
          <table>
            <thead>
              <tr><th>Sample date</th><th>Test</th><th>Value</th><th>Lab&apos;s range</th><th>Compared with the range</th></tr>
            </thead>
            <tbody>
              {newestFirst.map((r) => (
                <tr key={r.id}>
                  <td>{formatDate(r.collected_on)}</td>
                  <td>{r.name}</td>
                  <td>
                    {formatValue(r.value)} {r.unit}
                    {!r.charted && <span className="muted small"> (another unit: not charted)</span>}
                  </td>
                  <td>{rangeText(r.ref_low, r.ref_high)}</td>
                  <td>{POSITION_TEXT[r.position]}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      </>
    );
  }

  return (
    <div className="card">
      <h3>Lab results</h3>
      {body}
    </div>
  );
}
