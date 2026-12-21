import type { LabResult, RangePosition } from "./types";

// Small display helpers shared by the lab report screens (SCOPE S14).
// Nothing here converts a unit or judges a value: the API labels each value
// against the lab's own printed range, and the app gives no advice about it.

// 7.2 -> "7.2", 126 -> "126", 0.1234 -> "0.123". Values are stored to 3 decimals.
export function formatValue(value: number): string {
  return String(Number(value.toFixed(3)));
}

// "2026-11-05" -> "05 Nov 2026". Parsed as UTC so the date never shifts.
export function formatDate(day: string): string {
  return new Date(`${day}T00:00:00Z`).toLocaleDateString("en-GB", {
    day: "2-digit", month: "short", year: "numeric", timeZone: "UTC",
  });
}

// The lab's printed range. A report may print only one end ("< 100").
export function rangeText(low: number | null, high: number | null): string {
  if (low !== null && high !== null) return `${formatValue(low)}–${formatValue(high)}`;
  if (high !== null) return `up to ${formatValue(high)}`;
  if (low !== null) return `${formatValue(low)} or more`;
  return "none printed";
}

export const POSITION_TEXT: Record<RangePosition, string> = {
  below: "below the lab's range",
  within: "within the lab's range",
  above: "above the lab's range",
  no_range: "no range printed",
};

// One line for a screen reader: "05 Nov 2026: 7.2 %, above the lab's range (4–5.6)".
export function describeResult(r: LabResult): string {
  const range = r.position === "no_range" ? "" : ` (${rangeText(r.ref_low, r.ref_high)})`;
  return `${formatDate(r.collected_on)}: ${formatValue(r.value)} ${r.unit}, ${POSITION_TEXT[r.position]}${range}`;
}
