import { FlaskConical } from "lucide-react";
import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import { formatDate, formatValue, POSITION_TEXT, rangeText } from "../lab";
import type { LabResult, LabTest } from "../types";
import { Card, ErrorNote, Loading, Table } from "../ui";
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

  return (
    <Card title="Lab results" icon={FlaskConical}
          hint="Values the earner approved, each next to the range its lab printed. The app gives no advice about them: ask the doctor.">
      <ErrorNote>{error}</ErrorNote>
      {!results && !error && <Loading />}
      {results?.length === 0 && (
        <p className="muted">
          No lab values yet. Upload a lab report: the values appear here once the earner approves them.
        </p>
      )}
      {results && results.length > 0 && <Values results={results} tests={tests} />}
    </Card>
  );
}

function Values({ results, tests }: { results: LabResult[]; tests: LabTest[] }) {
  const shown = tests.filter((t) => results.some((r) => r.test === t.key));
  // Newest first in the table; the sort keeps the test order within a day.
  const newestFirst = [...results].sort((a, b) => b.collected_on.localeCompare(a.collected_on));
  return (
    <>
      <div className="trend-grid">
        {shown.map((t) => (
          <LabTrendChart key={t.key} test={t} results={results.filter((r) => r.test === t.key)} />
        ))}
      </div>
      <details>
        <summary>Show as a table</summary>
        <Table heads={["Sample date", "Test", "Value", "Lab's range", "Compared with the range"]}
               rows={newestFirst.map((r) => ({
                 key: r.id,
                 cells: [
                   formatDate(r.collected_on),
                   r.name,
                   <>
                     {formatValue(r.value)} {r.unit}
                     {!r.charted && <span className="muted small"> (another unit: not charted)</span>}
                   </>,
                   rangeText(r.ref_low, r.ref_high),
                   POSITION_TEXT[r.position],
                 ],
               }))} />
      </details>
    </>
  );
}
