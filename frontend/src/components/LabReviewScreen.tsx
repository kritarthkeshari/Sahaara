import { FlaskConical, Plus } from "lucide-react";
import { useEffect, useState } from "react";
import { api, ApiError } from "../api";
import type { ExtractedLabResult, LabReport, LabTest } from "../types";
import { Button, Card, ErrorNote, Field, Loading, Notice } from "../ui";
import { canReview, NothingToReview, ReviewPhoto, ReviewRow } from "./ReviewParts";

// The human approval step for lab reports (guardrail, SCOPE S14): the earner
// checks the values the AI read against the photo, fixes them, sets the sample
// date and approves. Only then are the values saved and charted. Rejecting
// saves nothing.

// One editable value. Numbers are kept as text while typing and sent as typed,
// so the API's checks (a positive number, at most 3 decimals) see exactly that.
export type LabRow = {
  test: string; // a tracked test's key, or "" until chosen
  nameOnReport: string; // as printed, to help find it on the photo
  value: string;
  unit: string;
  low: string;
  high: string;
  flagged: boolean; // highlight for a closer look
};

export function toLabRow(r: ExtractedLabResult): LabRow {
  return {
    test: r.test,
    nameOnReport: r.name_on_report,
    value: r.value?.toString() ?? "",
    unit: r.unit ?? "",
    low: r.ref_low?.toString() ?? "",
    high: r.ref_high?.toString() ?? "",
    // The API's flag (unsure, impossible for the test, or read twice), or no number read.
    flagged: r.needs_review || r.value === null,
  };
}

const EMPTY_ROW: LabRow = {
  test: "", nameOnReport: "", value: "", unit: "", low: "", high: "", flagged: false,
};

// What the approve endpoint expects. The API re-checks everything and refuses
// a test listed twice or a date after today.
export function toLabPayload(row: LabRow) {
  return {
    test: row.test,
    value: row.value.trim(),
    unit: row.unit.trim(),
    ref_low: row.low.trim() || null,
    ref_high: row.high.trim() || null,
  };
}

const isComplete = (row: LabRow) => row.test !== "" && row.value.trim() !== "" && row.unit.trim() !== "";

type Props = {
  reportId: string;
  parentId: string; // the parent whose page this is
  onDone: () => void;
};

export default function LabReviewScreen({ reportId, parentId, onDone }: Props) {
  const [report, setReport] = useState<LabReport | null>(null);
  const [tests, setTests] = useState<LabTest[]>([]);
  const [rows, setRows] = useState<LabRow[]>([]);
  const [date, setDate] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    Promise.all([api<LabReport>(`/lab-reports/${reportId}`), api<LabTest[]>("/lab-tests")])
      .then(([r, t]) => {
        // Refused for the same reason as in ReviewScreen: the wrong parent's page.
        if (r.parent_id !== parentId) throw new ApiError(404, "This lab report isn't theirs");
        setReport(r);
        setTests(t);
        const read = r.extracted;
        setDate(read?.collected_on ?? "");
        const found = read?.results ?? [];
        // Not a lab report: start with no rows, so rejecting is the easy path.
        setRows(found.length ? found.map(toLabRow) : read?.is_lab_report === false ? [] : [{ ...EMPTY_ROW }]);
      })
      .catch((e: ApiError) => setError(e.detail));
  }, [reportId, parentId]);

  function update(i: number, change: Partial<LabRow>) {
    setRows((current) => current.map((r, k) => (k === i ? { ...r, ...change } : r)));
  }

  // Choosing a test fills in its chart unit if the unit is still empty.
  function chooseTest(i: number, key: string) {
    const unit = rows[i].unit || (tests.find((t) => t.key === key)?.unit ?? "");
    update(i, { test: key, unit });
  }

  async function approve() {
    setSaving(true);
    setError(null);
    try {
      await api(`/lab-reports/${reportId}/approve`, {
        json: { collected_on: date, results: rows.map(toLabPayload) },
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
      await api(`/lab-reports/${reportId}/reject`, { method: "POST" });
      onDone();
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Couldn't reject");
    }
  }

  if (!report) return error ? <ErrorNote>{error}</ErrorNote> : <Loading />;
  if (!canReview(report.status)) return <NothingToReview status={report.status} onDone={onDone} />;
  const read = report.extracted;
  const today = new Date().toLocaleDateString("en-CA"); // YYYY-MM-DD, this computer's date
  const ready = date !== "" && rows.length > 0 && rows.every(isComplete);

  return (
    <div className="stack">
      <header className="section-title">
        <h2>Check the lab report</h2>
        <p>
          Nothing is saved or charted until you approve. Values in yellow are ones the AI wasn&apos;t
          sure about, that can&apos;t be right for the test, or a test it read twice: compare them
          with the photo first.
        </p>
      </header>
      {report.status === "failed" && (
        <Notice tone="bad" role="alert">
          The AI couldn&apos;t read this report. Type the values in from the photo, or reject it.
        </Notice>
      )}
      {read?.is_lab_report === false && (
        <Notice tone="bad" role="alert">
          The AI thinks this isn&apos;t a lab report, so it read no values. Reject it, or add the
          values yourself if it is one.
        </Notice>
      )}
      {read?.unreadable_parts.map((note) => <Notice key={note} tone="warn">{note}</Notice>)}

      <div className="review">
        <ReviewPhoto path={`/lab-reports/${reportId}/file`} alt="Lab report photo" />
        <div className="stack">
          <Card title="Values" icon={FlaskConical}
                hint="A value in another unit is saved and listed but not charted: the app doesn't convert units.">
            <Field label="Date the sample was taken" hint={!read?.collected_on
              && "The AI didn't find the sample date. Type it from the photo; if the report shows only a report date, use that."}>
              <input type="date" value={date} max={today} onChange={(e) => setDate(e.target.value)} />
            </Field>
            <ul className="review-rows">
              {rows.map((row, i) => (
                <ReviewRow key={i} title={`Value ${i + 1}`} flagged={row.flagged} pairs
                           note={row.nameOnReport && `On the report: ${row.nameOnReport}`}
                           onRemove={() => setRows(rows.filter((_, k) => k !== i))}>
                  <Field label="Test" wide>
                    <select aria-label={`Test ${i + 1}`} value={row.test}
                            onChange={(e) => chooseTest(i, e.target.value)}>
                      <option value="">Choose…</option>
                      {tests.map((t) => <option key={t.key} value={t.key}>{t.name}</option>)}
                    </select>
                  </Field>
                  <Field label="Value">
                    <input aria-label={`Value ${i + 1}`} value={row.value} inputMode="decimal"
                           placeholder={row.nameOnReport ? "Not a plain number" : ""}
                           onChange={(e) => update(i, { value: e.target.value })} />
                  </Field>
                  <Field label="Unit">
                    <input aria-label={`Unit ${i + 1}`} value={row.unit}
                           onChange={(e) => update(i, { unit: e.target.value })} />
                  </Field>
                  <Field label="Range low">
                    <input aria-label={`Range low ${i + 1}`} value={row.low} inputMode="decimal"
                           onChange={(e) => update(i, { low: e.target.value })} />
                  </Field>
                  <Field label="Range high">
                    <input aria-label={`Range high ${i + 1}`} value={row.high} inputMode="decimal"
                           onChange={(e) => update(i, { high: e.target.value })} />
                  </Field>
                </ReviewRow>
              ))}
            </ul>
            <Button icon={Plus} onClick={() => setRows([...rows, { ...EMPTY_ROW }])}>Add a test</Button>
            {read && read.other_tests.length > 0 && (
              <p className="muted small">
                Also on the report, not tracked by the app (not saved): {read.other_tests.join(", ")}
              </p>
            )}
          </Card>

          {!ready && (
            <p className="muted small">
              To approve: set the sample date, and for every value choose the test and fill in the
              value and unit (or remove it).
            </p>
          )}
          <ErrorNote>{error}</ErrorNote>
          <div className="actions">
            <Button variant="primary" onClick={approve} disabled={saving || !ready}>
              Approve and save values
            </Button>
            <Button onClick={reject}>Reject</Button>
            <Button variant="ghost" onClick={onDone}>Back</Button>
          </div>
        </div>
      </div>
    </div>
  );
}
