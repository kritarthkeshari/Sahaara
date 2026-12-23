import { useState, type CSSProperties, type MouseEvent } from "react";
import { describeResult, formatDate, formatValue, POSITION_TEXT, rangeText } from "../lab";
import type { LabResult, LabTest } from "../types";
import { Badge } from "../ui";

// One tracked test over time (SCOPE S14): a line through the approved values,
// with the lab's printed range as dashed reference lines. Like the adherence
// chart it is plain HTML and CSS plus one SVG line, so the points, labels and
// tooltip stay sharp at any width. No chart library.
//
// Only values in the test's chart unit are drawn. A value in another unit (for
// example sugar in mmol/L) is in the table, never converted.
//
// Accessibility: each point can be focused and has its date, value and range
// as its label; hovering anywhere over the plot snaps to the nearest date;
// every value is also in the table under "Show as a table" (LabResults).

export const PLOT_HEIGHT = 120; // px; the CSS uses this height through the inline style

export type Axis = { low: number; high: number; ticks: number[] };

// The y-axis: about three steps of 1, 2 or 5 times a power of ten (for example
// 4, 6, 8 or 60, 80 ... 140), covering every value and the range's ends.
export function niceAxis(numbers: number[]): Axis {
  let min = Math.min(...numbers);
  let max = Math.max(...numbers);
  if (min === max) {
    // one distinct number: give it some room
    min -= Math.abs(min) * 0.1 || 1;
    max += Math.abs(max) * 0.1 || 1;
  }
  const raw = (max - min) / 3;
  const power = 10 ** Math.floor(Math.log10(raw));
  // The tiny allowance stops float noise (0.6 / 3 = 0.20000000000000004) skipping a step.
  const step = ([1, 2, 5, 10].find((m) => m * power >= raw * (1 - 1e-9)) ?? 10) * power;
  const decimals = Math.max(0, -Math.floor(Math.log10(step)));
  const round = (n: number) => Number(n.toFixed(decimals)); // 0.6000000001 -> 0.6
  const low = round(Math.max(0, Math.floor(min / step) * step));
  const high = round(Math.ceil(max / step) * step);
  const ticks: number[] = [];
  for (let i = 0; low + i * step <= high + step / 1000; i++) ticks.push(round(low + i * step));
  return { low, high, ticks };
}

// Percent from the top of the plot for a value.
export function yPercent(value: number, axis: Axis): number {
  return ((axis.high - value) / (axis.high - axis.low)) * 100;
}

// Where each point sits, in percent. x follows the calendar (a gap of six
// months looks longer than a gap of one), with a small inset so the first and
// last points aren't cut by the edges.
export function plotPoints(results: LabResult[], axis: Axis): { x: number; y: number }[] {
  const times = results.map((r) => Date.parse(`${r.collected_on}T00:00:00Z`));
  const first = Math.min(...times);
  const last = Math.max(...times);
  return results.map((r, i) => ({
    x: last === first ? 50 : 4 + ((times[i] - first) / (last - first)) * 92,
    y: yPercent(r.value, axis),
  }));
}

// The tooltip sits above a point (below it near the top), and turns inwards near the edges.
function tipStyle(p: { x: number; y: number }): CSSProperties {
  const tx = p.x < 25 ? "-12px" : p.x > 75 ? "calc(-100% + 12px)" : "-50%";
  const ty = p.y < 45 ? "14px" : "calc(-100% - 14px)";
  return { left: `${p.x}%`, top: `${p.y}%`, transform: `translate(${tx}, ${ty})` };
}

type Props = { test: LabTest; results: LabResult[] }; // this test only, oldest first

export default function LabTrendChart({ test, results }: Props) {
  const [active, setActive] = useState<number | null>(null);
  const charted = results.filter((r) => r.charted);
  const latest = results[results.length - 1];
  const otherUnit = results.length - charted.length;

  return (
    <figure className="tile trend-cell">
      <h3>{test.name}</h3>
      <p className="trend-latest">
        <b>{formatValue(latest.value)}</b>
        <span>{latest.unit} · {formatDate(latest.collected_on)}</span>
        <Badge>{POSITION_TEXT[latest.position]}</Badge>
      </p>

      {charted.length >= 2 ? (
        <Plot results={charted} unit={test.unit} active={active} setActive={setActive} />
      ) : (
        <p className="muted small">
          {charted.length === 1
            ? "One value so far: the line starts with the second report."
            : `Not charted: the values are not in ${test.unit}, and the app doesn't convert units.`}
        </p>
      )}

      {otherUnit > 0 && charted.length > 0 && (
        <p className="muted small">
          {otherUnit === 1 ? "1 value is" : `${otherUnit} values are`} in another unit: in the
          table, not on the chart.
        </p>
      )}
    </figure>
  );
}

type PlotProps = {
  results: LabResult[]; // at least two, all in the chart unit
  unit: string;
  active: number | null;
  setActive: (i: number | null) => void;
};

function Plot({ results, unit, active, setActive }: PlotProps) {
  // The range drawn is the one printed with the latest value on the chart.
  const last = results[results.length - 1];
  const limits = [last.ref_low, last.ref_high].filter((v): v is number => v !== null);
  const axis = niceAxis([...results.map((r) => r.value), ...limits]);
  const points = plotPoints(results, axis);
  const y = (v: number) => yPercent(v, axis);

  // Both ends get a label, unless they sit too close together to read: then one label.
  const both = last.ref_low !== null && last.ref_high !== null;
  const apart = both && ((y(last.ref_low!) - y(last.ref_high!)) / 100) * PLOT_HEIGHT >= 16;

  // The crosshair: the pointer only has to be nearest a date, not on the 2px line.
  function pointerMove(e: MouseEvent<HTMLDivElement>) {
    const box = e.currentTarget.getBoundingClientRect();
    if (!box.width) return;
    const x = ((e.clientX - box.left) / box.width) * 100;
    let nearest = 0;
    points.forEach((p, i) => {
      if (Math.abs(p.x - x) < Math.abs(points[nearest].x - x)) nearest = i;
    });
    setActive(nearest);
  }

  const shown = active === null ? null : results[active];
  return (
    <>
      <div className="trend" style={{ height: PLOT_HEIGHT }}>
        <div className="trend-y" aria-hidden="true">
          {axis.ticks.map((t) => <span key={t} style={{ top: `${y(t)}%` }}>{formatValue(t)}</span>)}
        </div>
        <div className="trend-plot" onMouseMove={pointerMove} onMouseLeave={() => setActive(null)}>
          {axis.ticks.map((t) => <div key={t} className="gridline" style={{ top: `${y(t)}%` }} />)}

          {last.ref_high !== null && (
            <div className="ref-line" style={{ top: `${y(last.ref_high)}%` }}>
              {(apart || !both) && <span>high {formatValue(last.ref_high)}</span>}
            </div>
          )}
          {last.ref_low !== null && (
            <div className="ref-line" style={{ top: `${y(last.ref_low)}%` }}>
              {(apart || !both) && <span>low {formatValue(last.ref_low)}</span>}
            </div>
          )}
          {both && !apart && (
            <div className="ref-label" style={{ top: `${(y(last.ref_low!) + y(last.ref_high!)) / 2}%` }}>
              {rangeText(last.ref_low, last.ref_high)}
            </div>
          )}

          <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
            <polyline points={points.map((p) => `${p.x},${p.y}`).join(" ")} />
          </svg>

          {active !== null && <div className="crosshair" style={{ left: `${points[active].x}%` }} />}

          {results.map((r, i) => (
            <div key={r.id} className={`point${active === i ? " active" : ""}`} tabIndex={0}
                 aria-label={describeResult(r)}
                 style={{ left: `${points[i].x}%`, top: `${points[i].y}%` }}
                 onFocus={() => setActive(i)} onBlur={() => setActive(null)} />
          ))}

          {shown && active !== null && (
            <div className="trend-tip" role="tooltip" style={tipStyle(points[active])}>
              <b><i className="key" />{formatValue(shown.value)} {shown.unit}</b>
              <span>{formatDate(shown.collected_on)}</span>
              <span>
                {POSITION_TEXT[shown.position]}
                {shown.position !== "no_range" && ` (${rangeText(shown.ref_low, shown.ref_high)})`}
              </span>
            </div>
          )}
        </div>
      </div>
      <div className="x-ticks" aria-hidden="true">
        <span>{formatDate(results[0].collected_on)}</span>
        <span>{formatDate(last.collected_on)}</span>
      </div>
      <p className="muted small">
        In {unit}.
        {limits.length > 0 &&
          ` Dashed lines: the lab's range printed on ${formatDate(last.collected_on)} (${rangeText(last.ref_low, last.ref_high)}).`}
      </p>
    </>
  );
}
