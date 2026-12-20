import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "../api";
import type { Stock } from "../types";

// Medicine stock for one parent (SCOPE S11): tablets left and about how many
// days that lasts. The API works it out from the refills and counts recorded
// and the doses marked taken (backend/app/services/stock.py); nothing is
// estimated by AI. At 3 days or less it shows a warning, the same rule as the
// low-stock alert. The earner and caregivers record refills and counts here.

export const LOW_DAYS = 3;

// 12 -> "12", 12.5 -> "12.5" (half tablets happen)
export const units = (n: number) => (Number.isInteger(n) ? String(n) : n.toFixed(1));

export function daysText(s: Stock): string {
  if (s.days_left === null) return "no daily dose to count from";
  if (s.days_left === 0) return "runs out today";
  return `about ${s.days_left} day${s.days_left === 1 ? "" : "s"} left`;
}

type Props = { parentId: string; canEdit: boolean };

export default function StockPanel({ parentId, canEdit }: Props) {
  const [rows, setRows] = useState<Stock[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api<Stock[]>(`/parents/${parentId}/stock`)
      .then(setRows)
      .catch((e: ApiError) => setError(e.detail));
  }, [parentId]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <section className="card">
      <h3>Medicine stock</h3>
      {error && <p role="alert">{error}</p>}
      {rows && rows.length === 0 && <p className="muted">No medicines to track yet.</p>}
      {rows && (
        <ul className="stock-list">
          {rows.map((s) => <StockRow key={s.medicine_id} stock={s} canEdit={canEdit} onSaved={load} />)}
        </ul>
      )}
    </section>
  );
}

function StockRow({ stock, canEdit, onSaved }: { stock: Stock; canEdit: boolean; onSaved: () => void }) {
  const [amount, setAmount] = useState("");
  const [error, setError] = useState<string | null>(null);

  const left = stock.units_left ?? 0;
  const sinceRefill = left + (stock.units_used ?? 0);
  const low = stock.tracked && stock.days_left !== null && stock.days_left <= LOW_DAYS;
  const name = `${stock.name} ${stock.strength ?? ""}`.trim();

  // kind: "refills" adds tablets; "stock-count" sets what's in the strip now.
  async function save(kind: "refills" | "stock-count") {
    setError(null);
    try {
      await api(`/medicines/${stock.medicine_id}/${kind}`, { json: { units: Number(amount) } });
      setAmount("");
      onSaved();
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Couldn't save");
    }
  }

  return (
    <li className="stock-row">
      <div className="card-head">
        <b>{name}</b>
        {low && <span className="badge warn">⚠ Low</span>}
      </div>
      {stock.tracked ? (
        <>
          <div className="meter" role="meter" aria-label={`${name}: ${units(left)} left`}
               aria-valuemin={0} aria-valuemax={sinceRefill} aria-valuenow={left}>
            <div className={`meter-fill${low ? " low" : ""}`}
                 style={{ width: `${sinceRefill > 0 ? (left / sinceRefill) * 100 : 0}%` }} />
          </div>
          <p className="small">
            {units(left)} left · {daysText(stock)}
            {stock.runs_out_on && (stock.days_left ?? 0) > 0 && (
              <span className="muted"> (runs out about {new Date(`${stock.runs_out_on}T00:00:00Z`)
                .toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" })})</span>
            )}
          </p>
        </>
      ) : (
        <p className="muted small">Not tracked yet: record how many are left, or a refill.</p>
      )}
      {stock.units_per_dose_assumed && (
        <p className="muted small">1 per dose assumed: the prescription didn't say.</p>
      )}
      {canEdit && (
        <div className="stock-actions">
          <label>
            Tablets{" "}
            <input type="number" min="0" max="1000" step="any" value={amount}
                   onChange={(e) => setAmount(e.target.value)} />
          </label>
          <button disabled={amount === "" || Number(amount) <= 0} onClick={() => save("refills")}>
            Add refill
          </button>
          <button disabled={amount === ""} onClick={() => save("stock-count")}>Set count</button>
        </div>
      )}
      {error && <p role="alert">{error}</p>}
    </li>
  );
}
